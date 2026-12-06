import unittest

from src.interview_coach.browser.client import BrowserRuntimeError
from src.interview_coach.connectors.jobs import (
    JobParseError,
    job_error_payload,
    parse_job_url,
)
from src.interview_coach.connectors.jobs import base, boss, job51, liepin, zhilian


class JobFakeBrowserRuntimeClient:
    """Script-identity dispatch fake for the job parsers."""

    def __init__(self, *, boss_data=None, zhilian_data=None, liepin_data=None,
                 generic=None, risk=None, identity=None, fail_first_navigate=False):
        self.boss = boss_data
        self.zhilian = zhilian_data
        self.liepin = liepin_data
        self.generic = generic
        self.risk = list(risk or [])
        self.identity = identity
        self.fail_first_navigate = fail_first_navigate
        self.calls = []
        self._tab_seq = 0
        self._last_url = ""
        self._navigated_once = False

    def health(self):
        return {"status": "ok", "connected": True}

    def new_tab(self, url, background=False):
        self.calls.append(("new_tab", url))
        self._tab_seq += 1
        return f"tab-{self._tab_seq}"

    def navigate(self, target_id, url):
        self.calls.append(("navigate", target_id, url))
        if self.fail_first_navigate and not self._navigated_once:
            self._navigated_once = True
            raise BrowserRuntimeError("stale target")
        self._last_url = url

    def evaluate(self, target_id, expression):
        self.calls.append(("evaluate", target_id))
        if expression == base.RISK_CHECK:
            return self.risk.pop(0) if self.risk else {"risk": None}
        if expression == base.GENERIC_EXTRACTOR:
            return self.generic
        if expression == base.JobUrlParser._IDENTITY_JS:
            return self.identity
        if expression == boss.BOSS_EXTRACT_JS:
            return self.boss
        if expression == zhilian.ZHILIAN_EXTRACT_JS:
            return self.zhilian
        if expression == liepin.LIEPIN_EXTRACT_JS:
            return self.liepin
        raise AssertionError(f"unexpected script: {expression[:60]}")

    def close(self, target_id):
        self.calls.append(("close", target_id))


def ready_payload(**overrides):
    payload = {
        "status": "ready",
        "title": "后端工程师",
        "company": "示例科技",
        "city": "北京",
        "salary": "15-25K",
        "experience": "3年",
        "education": "本科",
        "tagsRaw": "3年 本科",
        "jd": "岗位职责：\n1. 负责高并发交易系统设计。\n任职要求：\n1. 熟悉 Java 与 MySQL。",
    }
    payload.update(overrides)
    return payload


class ValidatorTests(unittest.TestCase):
    def test_boss_url_keeps_query_verbatim(self):
        canonical, warnings = boss.validate("https://www.zhipin.com/job_detail/abc123.html?securityId=xyz&lid=1")
        self.assertEqual(canonical, "https://www.zhipin.com/job_detail/abc123.html?securityId=xyz&lid=1")
        self.assertEqual(warnings, [])

    def test_boss_missing_security_id_warns_not_blocks(self):
        canonical, warnings = boss.validate("https://www.zhipin.com/job_detail/abc123.html")
        self.assertIn("security_id_missing", warnings)
        self.assertTrue(canonical.endswith("abc123.html"))

    def test_liepin_strips_query_and_accepts_wow_host(self):
        canonical, _ = liepin.validate("https://wow.liepin.com/job/123456.shtml?from=share")
        self.assertEqual(canonical, "https://wow.liepin.com/job/123456.shtml")

    def test_zhilian_accepts_jobdetail_paths(self):
        canonical, _ = zhilian.validate("https://www.zhaopin.com/jobdetail/CC123.htm?refcode=x")
        self.assertTrue(canonical.startswith("https://www.zhaopin.com/jobdetail/CC123"))

    def test_job51_requires_numeric_html_path(self):
        job51.validate("https://jobs.51job.com/beijing/12345678.html")
        with self.assertRaises(JobParseError):
            job51.validate("https://jobs.51job.com/beijing/list.html")

    def test_rejects_hostile_urls(self):
        for url in (
            "http://www.zhipin.com/job_detail/1.html",
            "https://evil.com/job_detail/1.html",
            "https://zhipin.com.evil.com/job_detail/1.html",
            "https://www.zhipin.com/gongsi/1.html",
            "https://www.liepin.com/jobs/123.shtml",
            "https://example.com/job/1.html",
            "",
        ):
            with self.assertRaises(JobParseError, msg=url) as ctx:
                parse_job_url(url)
            self.assertEqual(ctx.exception.kind, "invalid_url", url)


class NormalizationTests(unittest.TestCase):
    PUA_SALARY = "-K"  # 1,5,-,2,5 with E031->0

    def test_pua_digits_are_decoded(self):
        self.assertEqual(base.decode_pua(self.PUA_SALARY), "15-25K")

    def test_obfuscated_salary_becomes_empty_with_warning(self):
        #  is a glyph outside the static map
        fields, warnings = base.normalize_fields(ready_payload(salary=self.PUA_SALARY + ""))
        self.assertEqual(fields["salary"], "")
        self.assertIn("salary_obfuscated", warnings)

    def test_exp_and_education_gaps_filled_from_tags(self):
        fields, _ = base.normalize_fields(ready_payload(experience="", education="", tagsRaw="经验3年 本科及以上"))
        self.assertEqual(fields["experience"], "3年")
        self.assertEqual(fields["education"], "本科")

    def test_clean_jd_removes_platform_boilerplate(self):
        cleaned = base.clean_jd("来自 BOSS直聘\n职责\n[岗位职责]\n做事")
        self.assertNotIn("BOSS直聘", cleaned)
        self.assertNotIn("[岗位职责]", cleaned)
        self.assertIn("职责", cleaned)


class ExtractionTests(unittest.TestCase):
    def test_boss_parse_happy_path(self):
        fake = JobFakeBrowserRuntimeClient(boss_data=ready_payload())
        posting = parse_job_url("https://www.zhipin.com/job_detail/abc.html?securityId=x", client=fake)
        self.assertEqual(posting.platform, "boss")
        self.assertEqual(posting.title, "后端工程师")
        self.assertEqual(posting.salary, "15-25K")
        self.assertIn("高并发", posting.jd)
        self.assertTrue(any(call[0] == "close" for call in fake.calls))

    def test_boss_stale_target_retries(self):
        fake = JobFakeBrowserRuntimeClient(boss_data=ready_payload(), fail_first_navigate=True)
        posting = parse_job_url("https://www.zhipin.com/job_detail/abc.html", client=fake)
        self.assertEqual(posting.title, "后端工程师")

    def test_zhilian_parse(self):
        fake = JobFakeBrowserRuntimeClient(zhilian_data=ready_payload(city="上海"))
        posting = parse_job_url("https://www.zhaopin.com/jobdetail/CC1.htm", client=fake)
        self.assertEqual(posting.platform, "zhilian")
        self.assertEqual(posting.city, "上海")

    def test_job51_uses_generic_extractor(self):
        fake = JobFakeBrowserRuntimeClient(generic=ready_payload(title="Java 开发"))
        posting = parse_job_url("https://jobs.51job.com/beijing/12345678.html", client=fake)
        self.assertEqual(posting.platform, "job51")
        self.assertEqual(posting.title, "Java 开发")
        self.assertNotIn("generic_fallback", posting.warnings)

    def test_selector_changed_falls_back_to_generic(self):
        fake = JobFakeBrowserRuntimeClient(
            boss_data={"status": "selector_changed"},
            generic=ready_payload(title="兜底标题"),
        )
        posting = parse_job_url("https://www.zhipin.com/job_detail/abc.html", client=fake)
        self.assertEqual(posting.title, "兜底标题")
        self.assertIn("generic_fallback", posting.warnings)

    def test_job_not_found(self):
        fake = JobFakeBrowserRuntimeClient(liepin_data={"status": "job_not_found"})
        with self.assertRaises(JobParseError) as ctx:
            parse_job_url("https://www.liepin.com/job/1.shtml", client=fake)
        self.assertEqual(ctx.exception.kind, "job_not_found")

    def test_liepin_rotation_clears_disagreeing_fields(self):
        fake = JobFakeBrowserRuntimeClient(
            liepin_data=ready_payload(title="真实职位", company="真实公司"),
            identity={"title": "别的职位", "company": "真实公司", "salary": "15-25K"},
        )
        posting = parse_job_url("https://www.liepin.com/job/1.shtml", client=fake)
        self.assertEqual(posting.title, "")
        self.assertEqual(posting.company, "真实公司")
        self.assertIn("job_cluster_rotation", posting.warnings)

    def test_wow_login_wall(self):
        fake = JobFakeBrowserRuntimeClient(liepin_data={"status": "login_required"}, risk=[{"risk": "login_required", "evidence": "wow"}])
        with self.assertRaises(JobParseError) as ctx:
            parse_job_url("https://wow.liepin.com/job/1.shtml", client=fake)
        self.assertEqual(ctx.exception.kind, "login_required")


class RiskTests(unittest.TestCase):
    def setUp(self):
        base.RISK_RECHECK_DELAY = 0

    def tearDown(self):
        base.RISK_RECHECK_DELAY = 1.5

    def test_confirmed_risk_raises_structured_kind(self):
        fake = JobFakeBrowserRuntimeClient(
            boss_data={"status": "selector_changed"},
            generic={"status": "selector_changed"},
            risk=[{"risk": "captcha", "evidence": "geetest"}, {"risk": "captcha", "evidence": "geetest"}],
        )
        with self.assertRaises(JobParseError) as ctx:
            parse_job_url("https://www.zhipin.com/job_detail/abc.html", client=fake)
        self.assertEqual(ctx.exception.kind, "captcha")

    def test_transient_risk_self_heals_to_selector_changed(self):
        fake = JobFakeBrowserRuntimeClient(
            boss_data={"status": "selector_changed"},
            generic={"status": "selector_changed"},
            risk=[{"risk": "rate_limited", "evidence": "text"}, {"risk": None}],
        )
        with self.assertRaises(JobParseError) as ctx:
            parse_job_url("https://www.zhipin.com/job_detail/abc.html", client=fake)
        self.assertEqual(ctx.exception.kind, "selector_changed")


class ErrorPayloadTests(unittest.TestCase):
    def test_payload_mapping(self):
        payload = job_error_payload(JobParseError("login_required", "需要登录", hint="请登录"))
        self.assertEqual(payload["error_type"], "login_required")
        self.assertEqual(payload["hint"], "请登录")
        payload = job_error_payload(BrowserRuntimeError("down"))
        self.assertEqual(payload["error_type"], "runtime_unavailable")
        self.assertIn("start_nowcoder_browser", payload["hint"])


if __name__ == "__main__":
    unittest.main()
