"""Nowcoder connector using the user's own dedicated Chrome login session."""

from __future__ import annotations

import random
import time
from dataclasses import dataclass
from typing import Any, Iterable
from urllib.parse import quote_plus, urlsplit, urlunsplit

from ..browser.client import BrowserRuntimeClient, BrowserRuntimeError
from ..browser.ownership import browser_execution


HOME_URL = "https://www.nowcoder.com/"
LOGIN_URL = "https://www.nowcoder.com/login"
ALLOWED_HOSTS = {"nowcoder.com", "www.nowcoder.com"}


class NowcoderError(RuntimeError):
    pass


class LoginRequired(NowcoderError):
    def __init__(self) -> None:
        super().__init__("Nowcoder login is required. Log in manually in the dedicated Chrome window.")
        self.login_url = LOGIN_URL


@dataclass(frozen=True)
class SourceCandidate:
    title: str
    url: str


def validate_nowcoder_url(url: str) -> str:
    """Return a canonical Nowcoder discussion URL or reject all other URLs."""

    parsed = urlsplit(str(url or "").strip())
    host = (parsed.hostname or "").lower()
    if parsed.scheme != "https" or host not in ALLOWED_HOSTS:
        raise NowcoderError("Only HTTPS Nowcoder URLs are allowed")
    if not parsed.path.startswith("/discuss/"):
        raise NowcoderError("Only Nowcoder discussion URLs are allowed")
    normalized_path = parsed.path.rstrip("/") or "/discuss"
    return urlunsplit(("https", "www.nowcoder.com", normalized_path, "", ""))


def build_search_url(query: str, page: int = 1) -> str:
    clean = str(query or "").strip()
    if not clean:
        raise ValueError("query is required")
    if len(clean) > 120:
        raise ValueError("query exceeds 120 characters")
    page_number = max(1, min(int(page), 10))
    return f"https://www.nowcoder.com/search?type=post&query={quote_plus(clean)}&page={page_number}"


LOGIN_CHECK = r"""
(() => {
  const links = [...document.querySelectorAll('a')];
  const login = links.find((a) => /(^|\/)(login|auth)(\/|$)|登录/i.test(`${a.href || ''} ${a.innerText || ''}`));
  const profile = links.find((a) => /(\/users?\/|\/profile\/|个人中心|个人主页|我的|退出登录)/i.test(`${a.href || ''} ${a.innerText || ''}`));
  const avatar = document.querySelector('[class*="avatar"], [class*="user-info"], [class*="user-info"] img');
  return {
    loggedIn: Boolean(profile || avatar) && !Boolean(login),
    hasLoginLink: Boolean(login),
    hasProfileMarker: Boolean(profile || avatar),
    pageUrl: location.href,
    title: document.title
  };
})()
"""


SEARCH_EXTRACTOR = r"""
(async () => {
  const junkTitle = /^(匿名牛油|匿名|评论|分享|收藏|关注|点赞)$/;
  const extract = () => {
    const byUrl = new Map();
    const consider = (rawUrl, rawTitle) => {
      const absolute = rawUrl || '';
      if (!/^https:\/\/(www\.)?nowcoder\.com\/discuss\//i.test(absolute)) return;
      const url = absolute.split('#')[0].split('?')[0].replace(/\/$/, '');
      const title = (rawTitle || '').replace(/\s+/g, ' ').trim();
      if (title.length < 4 || title.length > 300) return;
      const score = (t) => (junkTitle.test(t) ? 0 : t.length <= 80 ? 2 : 1);
      const current = byUrl.get(url);
      if (!current || score(title) > score(current)) byUrl.set(url, title);
    };
    for (const anchor of document.querySelectorAll('a[href]')) {
      consider(anchor.href, anchor.innerText || anchor.textContent);
    }
    return [...byUrl.entries()].slice(0, 50).map(([url, title]) => ({ title, url }));
  };
  const deadline = Date.now() + 8000;
  let items = extract();
  while (items.length === 0 && Date.now() < deadline) {
    await new Promise((resolve) => setTimeout(resolve, 300));
    items = extract();
  }
  return { pageUrl: location.href, title: document.title, items };
})()
"""


ARTICLE_EXTRACTOR = r"""
(async () => {
  const extract = () => {
    const selectors = ['article', '.article', '.discuss-detail', '.post-content', '.content', '[class*="content"]', 'main'];
    let root = document.body;
    for (const selector of selectors) {
      const candidate = document.querySelector(selector);
      if (candidate && (candidate.innerText || '').trim().length >= 80) {
        root = candidate;
        break;
      }
    }
    const clone = root.cloneNode(true);
    clone.querySelectorAll('script,style,noscript,nav,header,footer,button,textarea').forEach((node) => node.remove());
    const rawText = (clone.innerText || clone.textContent || '').replace(/\n\s*\n/g, '\n\n').trim().slice(0, 200000);
    const heading = document.querySelector('h1');
    const timeNode = document.querySelector('time');
    const meta = document.querySelector('meta[property="article:published_time"], meta[name="publish-date"]');
    return {
      title: ((heading && heading.innerText) || document.title || '').replace(/\s+/g, ' ').trim().slice(0, 300),
      url: location.href,
      publishedAt: ((timeNode && (timeNode.getAttribute('datetime') || timeNode.innerText)) || (meta && meta.content) || '').trim().slice(0, 80),
      rawText
    };
  };
  const deadline = Date.now() + 10000;
  let result = extract();
  while ((result.rawText || '').trim().length < 80 && Date.now() < deadline) {
    await new Promise((resolve) => setTimeout(resolve, 400));
    result = extract();
  }
  return result;
})()
"""


class NowcoderConnector:
    def __init__(
        self,
        client: BrowserRuntimeClient | None = None,
        *,
        request_delay: tuple[float, float] = (1.5, 3.0),
    ) -> None:
        self.client = client or BrowserRuntimeClient()
        self.request_delay = request_delay
        self.target_id: str | None = None
        self.login_target_id: str | None = None

    def runtime_status(self) -> dict[str, Any]:
        """Return runtime health; BrowserRuntimeError propagates when the runtime is down."""

        return self.client.health()

    def close(self) -> None:
        """Best-effort tab cleanup; safe to call multiple times."""

        for attr in ("target_id", "login_target_id"):
            target_id = getattr(self, attr)
            setattr(self, attr, None)
            if target_id:
                try:
                    self.client.close(target_id)
                except Exception:
                    pass

    def _ensure_target(self) -> str:
        if self.target_id:
            return self.target_id
        self.target_id = self.client.new_tab(HOME_URL, background=False)
        return self.target_id

    def _open_and_eval(self, url: str, script: str) -> Any:
        """Navigate the automation tab and evaluate; retry once with a fresh tab on stale targets."""

        try:
            target_id = self._ensure_target()
            self.client.navigate(target_id, url)
            return self.client.evaluate(target_id, script)
        except BrowserRuntimeError:
            # The user may have closed the automation tab mid-run.
            stale, self.target_id = self.target_id, None
            if stale:
                try:
                    self.client.close(stale)
                except Exception:
                    pass
            target_id = self._ensure_target()
            self.client.navigate(target_id, url)
            return self.client.evaluate(target_id, script)

    def open_login(self) -> dict[str, Any]:
        """Open the login tab for manual sign-in; never holds the lock while the user logs in."""

        try:
            with browser_execution():
                self.login_target_id = self.client.new_tab(LOGIN_URL, background=False)
            return {
                "ok": True,
                "login_url": LOGIN_URL,
                "target_id": self.login_target_id,
                "instruction": "Log in manually in the dedicated Chrome window. The Agent never reads your credentials or cookies.",
            }
        except BrowserRuntimeError as exc:
            raise NowcoderError(str(exc)) from exc

    def login_status(self) -> dict[str, Any]:
        """Probe login state; retries briefly because the SPA header hydrates after load."""

        result: dict[str, Any] = {}
        try:
            with browser_execution():
                for attempt in range(3):
                    if attempt == 0:
                        value = self._open_and_eval(HOME_URL, LOGIN_CHECK)
                    else:
                        time.sleep(1.0)
                        value = self.client.evaluate(self._ensure_target(), LOGIN_CHECK)
                    data = value if isinstance(value, dict) else {}
                    result = {
                        "ok": True,
                        "logged_in": bool(data.get("loggedIn")),
                        "has_login_link": bool(data.get("hasLoginLink")),
                        "has_profile_marker": bool(data.get("hasProfileMarker")),
                        "page_url": data.get("pageUrl", ""),
                        "title": data.get("title", ""),
                    }
                    # Either verdict is conclusive; both markers missing means "not rendered yet".
                    if result["logged_in"] or result["has_login_link"]:
                        break
        except BrowserRuntimeError as exc:
            raise NowcoderError(str(exc)) from exc
        return result

    def require_login(self) -> None:
        status = self.login_status()
        if not status["logged_in"]:
            raise LoginRequired()

    def search(self, query: str, limit: int = 5, page: int = 1) -> list[SourceCandidate]:
        self.require_login()
        clean_limit = max(1, min(int(limit), 10))
        try:
            with browser_execution():
                value = self._open_and_eval(build_search_url(query, page), SEARCH_EXTRACTOR)
        except BrowserRuntimeError as exc:
            raise NowcoderError(str(exc)) from exc
        raw_items = value.get("items", []) if isinstance(value, dict) else []
        results: list[SourceCandidate] = []
        seen: set[str] = set()
        for item in raw_items if isinstance(raw_items, list) else []:
            if not isinstance(item, dict):
                continue
            try:
                url = validate_nowcoder_url(item.get("url", ""))
            except NowcoderError:
                continue
            if url in seen:
                continue
            seen.add(url)
            title = str(item.get("title") or "Nowcoder interview experience").strip()[:300]
            results.append(SourceCandidate(title=title, url=url))
            if len(results) >= clean_limit:
                break
        return results

    def read(self, candidate: SourceCandidate | str) -> dict[str, Any]:
        url = validate_nowcoder_url(candidate if isinstance(candidate, str) else candidate.url)
        self.require_login()
        try:
            with browser_execution():
                value = self._open_and_eval(url, ARTICLE_EXTRACTOR)
        except BrowserRuntimeError as exc:
            raise NowcoderError(str(exc)) from exc
        data = value if isinstance(value, dict) else {}
        raw_text = str(data.get("rawText") or "").strip()
        if len(raw_text) < 40:
            raise NowcoderError(f"Nowcoder article content is unavailable or too short: {url}")
        return {
            "kind": "nowcoder_user_session",
            "canonical_url": url,
            "title": str(data.get("title") or (candidate.title if isinstance(candidate, SourceCandidate) else "Nowcoder interview experience")),
            "published_at": str(data.get("publishedAt") or ""),
            "text": raw_text,
            "rights_note": "Public Nowcoder discussion read through the user's own dedicated browser session; retained locally.",
        }

    def collect(
        self,
        query: str,
        limit: int = 5,
        *,
        pages: Iterable[int] = (1,),
    ) -> list[dict[str, Any]]:
        clean_limit = max(1, min(int(limit), 10))
        with browser_execution():
            self.require_login()
            candidates: list[SourceCandidate] = []
            seen: set[str] = set()
            for page in pages:
                for candidate in self.search(query, clean_limit, page=int(page)):
                    if candidate.url not in seen:
                        seen.add(candidate.url)
                        candidates.append(candidate)
                if len(candidates) >= clean_limit:
                    break
            sources: list[dict[str, Any]] = []
            for index, candidate in enumerate(candidates[:clean_limit]):
                if index:
                    time.sleep(random.uniform(*self.request_delay))
                sources.append(self.read(candidate))
            return sources

