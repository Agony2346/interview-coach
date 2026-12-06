"""BOSS直聘 (zhipin.com) job-detail parsing. Selectors adapted from BossHunter boss.py:201-259."""

from __future__ import annotations

from urllib.parse import urlsplit, urlunsplit

from .base import JobParseError

PLATFORM = "boss"

ALLOWED_HOSTS = {"zhipin.com", "www.zhipin.com", "m.zhipin.com"}


def validate(url: str) -> tuple[str, list[str]]:
    """Canonical BOSS job URL; query string is kept verbatim (securityId is required)."""

    parsed = urlsplit(url)
    host = (parsed.hostname or "").lower()
    if host not in ALLOWED_HOSTS:
        raise JobParseError("invalid_url", "not a zhipin.com URL")
    if "/job_detail/" not in parsed.path:
        raise JobParseError("invalid_url", "not a BOSS job detail URL")
    warnings = []
    if "securityId" not in parsed.query:
        warnings.append("security_id_missing")
    canonical = urlunsplit(("https", host, parsed.path, parsed.query, ""))
    return canonical, warnings


BOSS_EXTRACT_JS = r"""
(() => {
  const pick = (sel, root) => {
    const el = (root || document).querySelector(sel);
    return el ? (el.innerText || '').replace(/\s+/g, ' ').trim() : '';
  };
  const tagTexts = [...document.querySelectorAll('.info-primary .tag-list span')]
    .map((s) => (s.innerText || '').trim()).filter(Boolean);
  const title = pick('.info-primary .name h1') || pick('.name h1') || (document.title.split('-')[0] || '').trim();
  const salary = pick('.info-primary .salary') || pick('.salary');
  const city = pick('.text-city') || pick('.job-address .location-address')
    || (tagTexts.find((t) => /北京|上海|广州|深圳|杭州|成都|武汉|南京|西安|苏州|天津|重庆|长沙|青岛|合肥|郑州|厦门|东莞|宁波|济南|大连|福州|无锡|佛山|南昌|昆明/.test(t)) || '');
  const experience = pick('.text-experiece') || (tagTexts.find((t) => /年|经验|应届/.test(t)) || '');
  const education = pick('.text-degree') || (tagTexts.find((t) => /本科|硕士|博士|大专|不限/.test(t)) || '');
  const jd = pick('.job-sec-text') || pick('.job-sec-text-inner');
  let company = '';
  for (const el of document.querySelectorAll('.sider-company .company-info a, .company-info a')) {
    const t = (el.innerText || '').trim();
    if (t && !/^https?/.test(t)) { company = t; break; }
  }
  if (!company) {
    const m = document.title.match(/_(.+?)招聘/);
    if (m) company = m[1].trim();
  }
  const bodyText = (document.body && document.body.innerText) || '';
  const offline = /职位不存在|职位已下线|该职位已关闭/.test(bodyText) && jd.length < 60;
  return {
    status: offline ? 'job_not_found' : (title && jd.length >= 40 ? 'ready' : 'selector_changed'),
    title, company, city, salary, experience, education,
    tagsRaw: tagTexts.join(' | '),
    jd: jd.slice(0, 20000),
  };
})()
"""

EXTRACT_JS = BOSS_EXTRACT_JS
