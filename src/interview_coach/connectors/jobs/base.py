"""Shared machinery for one-shot job-detail parsing from user-pasted URLs."""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlsplit

from ...browser.client import BrowserRuntimeClient, BrowserRuntimeError
from ...browser.ownership import BrowserBusyError, browser_execution


RUNTIME_HINT = "Run scripts/windows/start_nowcoder_browser.ps1 (starts dedicated Chrome and the runtime)."
LOGIN_HINT = "Log in to the platform manually in the dedicated Chrome window, then retry."
RISK_RECHECK_DELAY = 1.5

# Private-use glyphs BOSS uses for salary digits (static fallback map; see BossHunter boss.py:71).
_PUA_MAP = {0xE031 + index: str(index) for index in range(10)}
_PUA_CHARS = re.compile("[-]")

EXPERIENCE_RE = re.compile(r"(\d+\s*[-~～]?\s*\d*\s*年|经验不限|应届生?|无需经验)")
EDUCATION_RE = re.compile(r"(博士|硕士|本科|大专|中专|高中|不限)")
SALARY_RE = re.compile(
    r"(\d+(?:\.\d+)?\s*[-~～]\s*\d+(?:\.\d+)?\s*[Kk千万元]\s*(?:·\s*\d+\s*薪)?"
    r"|\d+(?:\.\d+)?\s*[Kk千万]|面议|薪资面议)"
)

# City fields sometimes carry the whole tag row ("潍坊 寿光市 3-5年 大专"); cut at exp/edu.
_CITY_CUT_RE = re.compile(r"\s+(?=(?:\d+\s*[-~～]?\s*\d*\s*年|经验|应届|本科|硕士|博士|大专|中专|高中|不限))")

_BOILERPLATE_RE = re.compile(
    r"(\[岗位职责\]|来自\s*(BOSS直聘|智联招聘|前程无忧|51job|猎聘).*|本职位信息来源于.*)"
)


@dataclass(frozen=True)
class JobPosting:
    platform: str
    url: str
    title: str
    company: str
    city: str
    salary: str
    experience: str
    education: str
    jd: str
    tags_raw: str = ""
    warnings: tuple[str, ...] = field(default_factory=tuple)


class JobParseError(Exception):
    """Structured parse failure; `kind` doubles as the API error_type."""

    def __init__(self, kind: str, error: str, hint: str = ""):
        super().__init__(error)
        self.kind = kind
        self.error = error
        self.hint = hint


def job_error_payload(exc: Exception) -> dict[str, Any]:
    if isinstance(exc, JobParseError):
        payload: dict[str, Any] = {"ok": False, "error": exc.error, "error_type": exc.kind}
        if exc.hint:
            payload["hint"] = exc.hint
        return payload
    if isinstance(exc, BrowserBusyError):
        return {"ok": False, "error": str(exc), "error_type": "browser_busy"}
    if isinstance(exc, (BrowserRuntimeError,)) or isinstance(exc.__cause__, BrowserRuntimeError):
        return {"ok": False, "error": str(exc), "error_type": "runtime_unavailable", "hint": RUNTIME_HINT}
    return {"ok": False, "error": str(exc), "error_type": "unexpected_error"}


# --- text normalization ----------------------------------------------------


def decode_pua(text: str) -> str:
    return str(text or "").translate(_PUA_MAP)


def clean_jd(text: str) -> str:
    cleaned = str(text or "").replace(" ", " ")
    cleaned = _BOILERPLATE_RE.sub("", cleaned)
    cleaned = re.sub(r"[ \t]+", " ", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def split_tags(text: str) -> tuple[str, str]:
    text = str(text or "")
    experience = ""
    education = ""
    match = EXPERIENCE_RE.search(text)
    if match:
        experience = match.group(0).strip()
    match = EDUCATION_RE.search(text)
    if match:
        education = match.group(0).strip()
    return experience, education


def normalize_fields(raw: dict[str, Any]) -> tuple[dict[str, str], list[str]]:
    """Decode PUA glyphs, fill exp/edu gaps from tag text, guard obfuscated salary."""

    warnings: list[str] = []
    fields = {key: decode_pua(str(raw.get(key) or "").strip()) for key in
              ("title", "company", "city", "salary", "experience", "education", "jd")}
    fields["tags_raw"] = decode_pua(str(raw.get("tags_raw") or raw.get("tagsRaw") or "").strip())
    if fields["salary"] and _PUA_CHARS.search(fields["salary"]):
        fields["salary"] = ""
        warnings.append("salary_obfuscated")
    if fields["salary"] and not any(ch.isdigit() for ch in fields["salary"]) and "面议" not in fields["salary"]:
        # Residual unit words like "元" with the digits stripped by font obfuscation.
        fields["salary"] = ""
        warnings.append("salary_obfuscated")
    if not fields["experience"] or not fields["education"]:
        tag_experience, tag_education = split_tags(fields["tags_raw"] or fields["jd"][:400])
        fields["experience"] = fields["experience"] or tag_experience
        fields["education"] = fields["education"] or tag_education
    if not fields["salary"]:
        match = SALARY_RE.search(fields["tags_raw"] or fields["jd"][:400])
        if match:
            fields["salary"] = re.sub(r"\s+", "", match.group(0))
    fields["city"] = _CITY_CUT_RE.split(fields["city"], maxsplit=1)[0].strip()
    fields["jd"] = clean_jd(fields["jd"])
    return fields, warnings


# --- page scripts ----------------------------------------------------------


RISK_CHECK = r"""
(() => {
  const text = (document.body && document.body.innerText) || '';
  const contentGuard = Boolean(document.querySelector('h1')) && text.length > 400;
  const url = location.href;
  if (/captcha|security-check|\/verify/.test(url) || document.querySelector('.geetest_panel, .captcha, [class*="captcha"], [id*="captcha"], iframe[src*="captcha"], iframe[src*="verify"]')) {
    return { risk: 'captcha', evidence: 'captcha element or url' };
  }
  if (/login|passport|signin/.test(url) || document.querySelector('.login-dialog') || /请先登录|扫码登录|登录失效|登录查看更多|立即登录/.test(text)) {
    if (!contentGuard) return { risk: 'login_required', evidence: 'login wall' };
    return { risk: null };
  }
  if (/访问被拒绝|账号异常|账号受限|访问过于频繁|人机验证|安全验证|滑动验证|验证码/.test(text) && !contentGuard) {
    if (/访问过于频繁|操作频繁|访问频繁|频率限制|稍后再试/.test(text)) return { risk: 'rate_limited', evidence: 'rate text' };
    return { risk: 'captcha', evidence: 'verify text' };
  }
  if (/^403|forbidden|access-denied/i.test(url) || /访问被拒绝|账号异常|账号受限/.test(text)) {
    return { risk: 'blocked', evidence: 'blocked' };
  }
  return { risk: null };
})()
"""

GENERIC_EXTRACTOR = r"""
(() => {
  const bodyText = (document.body && document.body.innerText) || '';
  const offline = /职位不存在|职位已下线|该职位已关闭|页面不存在|404 Not Found/.test(bodyText);
  const title = ((document.querySelector('h1') || {}).innerText || document.title.split(/[-_|]/)[0] || '')
    .replace(/\s+/g, ' ').trim().slice(0, 120);
  const salaryMatch = bodyText.match(/(\d+(?:\.\d+)?\s*[-~～]\s*\d+(?:\.\d+)?\s*[Kk千万元]?\s*(?:·\s*\d+\s*薪)?|\d+(?:\.\d+)?\s*[Kk千万]|面议|薪资面议)/);
  const expMatch = bodyText.match(/(\d+\s*[-~～]?\s*\d*\s*年|经验不限|应届生?|无需经验)/);
  const eduMatch = bodyText.match(/(博士|硕士|本科|大专|中专|高中|不限)/);
  const cityMatch = bodyText.match(/(北京|上海|广州|深圳|杭州|成都|武汉|南京|西安|苏州|天津|重庆|长沙|青岛|合肥|郑州|厦门|东莞|宁波|济南|大连|福州|无锡|佛山|南昌|昆明)/);
  let company = '';
  for (const el of document.querySelectorAll('[class*="company"], [class*="Company"]')) {
    const t = (el.innerText || '').replace(/\s+/g, ' ').trim();
    if (t.length >= 2 && t.length <= 60 && !t.includes('\n')) { company = t; break; }
  }
  if (!company) {
    const m = document.title.match(/[_-]\s*(.+?)(?:招聘|人才网|_)/);
    if (m) company = m[1].trim();
  }
  let jd = '';
  for (const sel of ['article', 'main', '[class*="job"]', '[class*="detail"]', '[class*="desc"]', '[class*="content"]']) {
    for (const el of document.querySelectorAll(sel)) {
      const clone = el.cloneNode(true);
      clone.querySelectorAll('script,style,noscript,nav,header,footer,button,textarea').forEach((n) => n.remove());
      const t = (clone.innerText || '').trim();
      if (t.length > jd.length && t.length >= 120) jd = t;
    }
    if (jd.length >= 300) break;
  }
  if (!jd) {
    const clone = document.body.cloneNode(true);
    clone.querySelectorAll('script,style,noscript').forEach((n) => n.remove());
    jd = (clone.innerText || '').trim();
  }
  return {
    status: offline ? 'job_not_found' : (title && jd.length >= 80 ? 'ready' : 'selector_changed'),
    title, company,
    city: cityMatch ? cityMatch[0] : '',
    salary: salaryMatch ? salaryMatch[0].replace(/\s+/g, '') : '',
    experience: expMatch ? expMatch[0].replace(/\s+/g, '') : '',
    education: eduMatch ? eduMatch[0] : '',
    tagsRaw: '',
    jd: jd.slice(0, 20000),
  };
})()
"""


# --- parser ----------------------------------------------------------------


class JobUrlParser:
    """One-shot parser: validate → navigate → extract → risk-check only on failure."""

    def __init__(self, client: BrowserRuntimeClient | None = None):
        self.client = client or BrowserRuntimeClient()
        self.target_id: str | None = None

    def close(self) -> None:
        target_id, self.target_id = self.target_id, None
        if target_id:
            try:
                self.client.close(target_id)
            except Exception:
                pass

    def parse(self, url: str) -> JobPosting:
        from . import PLATFORMS

        platform_name, canonical, warnings = self._validate(url, PLATFORMS)
        platform = PLATFORMS[platform_name]
        try:
            with browser_execution():
                native = platform.EXTRACT_JS
                data = self._open_and_eval(canonical, native or GENERIC_EXTRACTOR)
                if not isinstance(data, dict):
                    raise JobParseError("selector_changed", "职位页结构无法识别，请手动填写 JD")
                status = str(data.get("status") or "")
                if status == "ready":
                    posting = self._to_posting(platform_name, canonical, data, warnings)
                    if platform_name == "liepin":
                        posting = self._check_liepin_rotation(posting)
                    return posting
                if status == "job_not_found":
                    raise JobParseError("job_not_found", "职位不存在或已下线", "换一个在招职位的链接")
                if status in ("login_required", "blocked", "captcha", "rate_limited"):
                    # The platform extractor's own gate detection is authoritative.
                    raise JobParseError(
                        status,
                        "页面需要登录或触发了平台验证，已停止解析",
                        LOGIN_HINT if status == "login_required" else "稍后重试；不要尝试绕过平台的验证或限制",
                    )
                if native:
                    # selector_changed: retry once with the generic extractor.
                    data = self._open_and_eval(canonical, GENERIC_EXTRACTOR)
                    if isinstance(data, dict) and data.get("status") == "ready":
                        return self._to_posting(platform_name, canonical, data, warnings + ["generic_fallback"])
                self._raise_risk_or_unknown(data if isinstance(data, dict) else {})
        except BrowserRuntimeError as exc:
            raise JobParseError("runtime_unavailable", str(exc), RUNTIME_HINT) from exc

    # -- helpers -----------------------------------------------------------

    @staticmethod
    def _validate(url: str, platforms: dict) -> tuple[str, str, list[str]]:
        parsed = urlsplit(str(url or "").strip())
        if parsed.scheme != "https":
            raise JobParseError("invalid_url", "只支持 HTTPS 的职位页链接", "请粘贴网页版职位详情链接")
        host = (parsed.hostname or "").lower()
        for name, platform in platforms.items():
            try:
                canonical, warnings = platform.validate(str(url).strip())
                return name, canonical, warnings
            except JobParseError:
                continue
        raise JobParseError(
            "invalid_url",
            f"不支持的职位链接域名：{host or url}",
            "支持 BOSS直聘 / 智联招聘 / 前程无忧 / 猎聘 的网页版职位详情链接",
        )

    def _open_and_eval(self, url: str, script: str) -> Any:
        try:
            target_id = self._ensure_target(url)
            self.client.navigate(target_id, url)
            return self.client.evaluate(target_id, script)
        except BrowserRuntimeError:
            stale, self.target_id = self.target_id, None
            if stale:
                try:
                    self.client.close(stale)
                except Exception:
                    pass
            target_id = self._ensure_target(url)
            self.client.navigate(target_id, url)
            return self.client.evaluate(target_id, script)

    def _ensure_target(self, url: str) -> str:
        if self.target_id:
            return self.target_id
        # The runtime only accepts http(s) URLs, so open the target page directly.
        self.target_id = self.client.new_tab(url, background=False)
        return self.target_id

    def _to_posting(self, platform: str, url: str, data: dict[str, Any], warnings: list[str]) -> JobPosting:
        fields, normalize_warnings = normalize_fields(data)
        if not fields["jd"] or not fields["title"]:
            raise JobParseError("selector_changed", "未能提取到职位名称或 JD，请手动填写")
        return JobPosting(
            platform=platform,
            url=url,
            title=fields["title"],
            company=fields["company"],
            city=fields["city"],
            salary=fields["salary"],
            experience=fields["experience"],
            education=fields["education"],
            jd=fields["jd"],
            tags_raw=fields["tags_raw"],
            warnings=tuple(dict.fromkeys(list(warnings) + normalize_warnings)),
        )

    def _check_liepin_rotation(self, posting: JobPosting) -> JobPosting:
        """Liepin may rotate identity fields per load; clear disagreeing fields and warn."""

        try:
            second = self.client.evaluate(self.target_id or "", self._IDENTITY_JS)
        except BrowserRuntimeError:
            return posting
        if not isinstance(second, dict):
            return posting
        import dataclasses

        updates: dict[str, Any] = {}
        for name in ("title", "company", "salary"):
            other = str(second.get(name) or "").strip()
            if other and other != getattr(posting, name):
                updates[name] = ""
        if not updates:
            return posting
        warnings = tuple(dict.fromkeys(list(posting.warnings) + ["job_cluster_rotation"]))
        return dataclasses.replace(posting, warnings=warnings, **updates)

    _IDENTITY_JS = r"""
(() => {
  const pick = (sel) => { const el = document.querySelector(sel); return el ? (el.innerText || '').replace(/\s+/g, ' ').trim() : ''; };
  return {
    title: pick('.job-title-box .ellipsis-1') || pick('h1'),
    company: pick('.company-info-container .ellipsis-1') || pick('[data-nick="job-detail-company-info"] .ellipsis-1'),
    salary: pick('.job-salary').replace(/\s+/g, ''),
  };
})()
"""

    def _raise_risk_or_unknown(self, data: dict[str, Any]) -> None:
        risk = self._detect_risk()
        if risk:
            kind, evidence = risk
            raise JobParseError(
                kind,
                f"页面触发了风控（{evidence}），已停止解析",
                LOGIN_HINT if kind == "login_required" else "稍后重试；不要尝试绕过平台的验证或限制",
            )
        if str(data.get("status") or "") == "job_not_found":
            raise JobParseError("job_not_found", "职位不存在或已下线", "换一个在招职位的链接")
        raise JobParseError("selector_changed", "未能从职位页提取到内容，请手动填写 JD")

    def _detect_risk(self) -> tuple[str, str] | None:
        result = self.client.evaluate(self.target_id or "", RISK_CHECK)
        risk = result.get("risk") if isinstance(result, dict) else None
        if not risk:
            return None
        time.sleep(RISK_RECHECK_DELAY)  # double-check to avoid transient false positives
        confirmed = self.client.evaluate(self.target_id or "", RISK_CHECK)
        if not (isinstance(confirmed, dict) and confirmed.get("risk")):
            return None
        return str(risk), str(result.get("evidence") or confirmed.get("evidence") or "")


def parse_job_url(url: str, client: BrowserRuntimeClient | None = None) -> JobPosting:
    parser = JobUrlParser(client)
    try:
        return parser.parse(url)
    finally:
        parser.close()
