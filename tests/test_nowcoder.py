import unittest

from fake_browser import FakeBrowserRuntimeClient
from src.interview_coach.browser.client import BrowserRuntimeError
from src.interview_coach.connectors.nowcoder import (
    LOGIN_URL,
    LoginRequired,
    NowcoderConnector,
    NowcoderError,
    build_search_url,
    validate_nowcoder_url,
)


def make_connector(fake=None, **kwargs):
    fake = fake or FakeBrowserRuntimeClient()
    return NowcoderConnector(fake, request_delay=kwargs.pop("request_delay", (0, 0))), fake


class UrlValidationTests(unittest.TestCase):
    def test_accepts_and_normalizes_discussion_urls(self):
        url = validate_nowcoder_url("https://www.nowcoder.com/discuss/123?x=1#y/")
        self.assertEqual(url, "https://www.nowcoder.com/discuss/123")

    def test_rejects_non_discussion_urls(self):
        for bad in (
            "http://www.nowcoder.com/discuss/1",
            "https://evil.com/discuss/1",
            "https://nowcoder.com.evil.com/discuss/1",
            "https://nowcoder.com/user/1",
            "https://www.nowcoder.com/discuss",
            "",
        ):
            with self.assertRaises(NowcoderError, msg=bad):
                validate_nowcoder_url(bad)

    def test_build_search_url_encodes_and_clamps_page(self):
        url = build_search_url("java 面经", page=99)
        self.assertIn("query=java", url)
        self.assertIn("page=10", url)
        with self.assertRaises(ValueError):
            build_search_url("")
        with self.assertRaises(ValueError):
            build_search_url("x" * 121)


class LoginGateTests(unittest.TestCase):
    def test_search_requires_login(self):
        connector, fake = make_connector(FakeBrowserRuntimeClient(logged_in=False))
        with self.assertRaises(LoginRequired) as ctx:
            connector.search("java")
        self.assertEqual(ctx.exception.login_url, LOGIN_URL)

    def test_read_requires_login(self):
        connector, fake = make_connector(FakeBrowserRuntimeClient(logged_in=False))
        with self.assertRaises(LoginRequired):
            connector.read("https://www.nowcoder.com/discuss/1")

    def test_logged_in_flow_succeeds(self):
        connector, fake = make_connector()
        self.assertTrue(connector.login_status()["logged_in"])


class SearchTests(unittest.TestCase):
    def test_search_dedups_and_drops_invalid_urls(self):
        items = [
            {"title": "Java 面经分享", "url": "https://www.nowcoder.com/discuss/1"},
            {"title": "Java 面经分享（重复）", "url": "https://www.nowcoder.com/discuss/1/"},
            {"title": "bad", "url": "https://evil.com/discuss/2"},
            {"title": "Redis 面经", "url": "https://www.nowcoder.com/discuss/2"},
        ]
        connector, fake = make_connector(FakeBrowserRuntimeClient(search_items=items))
        results = connector.search("java", limit=10)
        self.assertEqual([item.url for item in results], ["https://www.nowcoder.com/discuss/1", "https://www.nowcoder.com/discuss/2"])
        self.assertFalse(any("evil.com" in url for url in fake.navigated_urls()))

    def test_search_clamps_to_limit(self):
        items = [{"title": f"面经 {i}", "url": f"https://www.nowcoder.com/discuss/{i}"} for i in range(1, 6)]
        connector, fake = make_connector(FakeBrowserRuntimeClient(search_items=items))
        self.assertEqual(len(connector.search("java", limit=2)), 2)


class ReadTests(unittest.TestCase):
    def test_read_returns_import_entry_shape(self):
        url = "https://www.nowcoder.com/discuss/9"
        article = {"title": "后端面经", "publishedAt": "2026-01-02", "rawText": "Q1. 如何设计缓存？\nA1. 分层缓存。" * 5}
        connector, fake = make_connector(FakeBrowserRuntimeClient(articles={url: article}))
        entry = connector.read(url)
        self.assertEqual(entry["kind"], "nowcoder_user_session")
        self.assertEqual(entry["canonical_url"], url)
        self.assertEqual(entry["title"], "后端面经")
        self.assertEqual(entry["published_at"], "2026-01-02")
        self.assertIn("如何设计缓存", entry["text"])
        self.assertIn("Nowcoder", entry["rights_note"])

    def test_read_rejects_too_short_content(self):
        url = "https://www.nowcoder.com/discuss/9"
        connector, fake = make_connector(FakeBrowserRuntimeClient(articles={url: {"rawText": "短"}}))
        with self.assertRaises(NowcoderError):
            connector.read(url)


class CollectTests(unittest.TestCase):
    def test_collect_merges_pages_and_dedups(self):
        url_a = "https://www.nowcoder.com/discuss/1"
        url_b = "https://www.nowcoder.com/discuss/2"
        items = {
            1: [
                {"title": "A", "url": url_a},
                {"title": "A dup", "url": url_a + "/"},
            ],
            2: [
                {"title": "A again", "url": url_a},
                {"title": "B", "url": url_b},
            ],
        }
        articles = {
            url_a: {"rawText": "Q1. 如何设计缓存？" * 10},
            url_b: {"rawText": "Q1. 如何设计订单号服务？" * 10},
        }
        connector, fake = make_connector(
            FakeBrowserRuntimeClient(search_items=items, articles=articles)
        )
        entries = connector.collect("java", limit=2, pages=(1, 2))
        self.assertEqual(len(entries), 2)
        searched_pages = [url for call in fake.calls if call[0] == "navigate" for url in [call[2]] if "search" in url]
        self.assertEqual(len(searched_pages), 2)

    def test_collect_requires_login(self):
        connector, fake = make_connector(FakeBrowserRuntimeClient(logged_in=False))
        with self.assertRaises(LoginRequired):
            connector.collect("java", limit=1)

    def test_nested_execution_does_not_deadlock(self):
        url_a = "https://www.nowcoder.com/discuss/1"
        connector, fake = make_connector(
            FakeBrowserRuntimeClient(
                search_items=[{"title": "A", "url": url_a}],
                articles={url_a: {"rawText": "Q1. 如何设计缓存？" * 10}},
            )
        )
        entries = connector.collect("java", limit=1)
        self.assertEqual(len(entries), 1)


class RuntimeAndRecoveryTests(unittest.TestCase):
    def test_runtime_status_propagates_browser_error(self):
        connector, fake = make_connector(FakeBrowserRuntimeClient(fail_health=True))
        with self.assertRaises(BrowserRuntimeError):
            connector.runtime_status()

    def test_stale_target_retries_with_fresh_tab(self):
        items = [{"title": "A", "url": "https://www.nowcoder.com/discuss/1"}]
        connector, fake = make_connector(
            FakeBrowserRuntimeClient(search_items=items, fail_first_navigate=True)
        )
        results = connector.search("java")
        self.assertEqual(len(results), 1)
        self.assertGreaterEqual(fake.calls.count(("new_tab", "https://www.nowcoder.com/", False)), 2)
        self.assertTrue(any(call[0] == "close" for call in fake.calls))

    def test_close_is_best_effort_and_idempotent(self):
        connector, fake = make_connector()
        connector.open_login()
        connector.login_status()
        connector.close()
        connector.close()
        self.assertTrue(any(call[0] == "close" for call in fake.calls))
        self.assertIsNone(connector.target_id)
        self.assertIsNone(connector.login_target_id)

    def test_open_login_keeps_login_tab_separate(self):
        connector, fake = make_connector()
        result = connector.open_login()
        login_tab = result["target_id"]
        connector.login_status()
        # The automation flow must never navigate the tab the user types credentials into.
        for call in fake.calls:
            if call[0] == "navigate":
                self.assertNotEqual(call[1], login_tab)


if __name__ == "__main__":
    unittest.main()
