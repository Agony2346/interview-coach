"""猎聘 (liepin.com) job-detail parsing. Selectors per BossHunter liepin.py:164-200."""

from __future__ import annotations

import re
from urllib.parse import urlsplit, urlunsplit

from .base import JobParseError

PLATFORM = "liepin"

JOB_ID_PATTERN = re.compile(r"/job/(\d+)\.shtml")
ALLOWED_HOSTS = {"liepin.com", "www.liepin.com", "wow.liepin.com", "m.liepin.com"}


def validate(url: str) -> tuple[str, list[str]]:
    """Liepin job URL; query string is stripped (per BossHunter liepin.py:502-503)."""

    parsed = urlsplit(url)
    host = (parsed.hostname or "").lower()
    if host not in ALLOWED_HOSTS:
        raise JobParseError("invalid_url", "not a liepin.com URL")
    if not JOB_ID_PATTERN.search(parsed.path):
        raise JobParseError("invalid_url", "not a Liepin job detail URL")
    canonical = urlunsplit(("https", host, parsed.path, "", ""))
    return canonical, []


LIEPIN_EXTRACT_JS = r"""
(() => {
  const clean = (s) => (s || '').replace(/\s+/g, ' ').trim();
  const bodyText = (document.body && document.body.innerText) || '';
  if (location.hostname.includes('wow.liepin.com')) return { status: 'login_required' };
  if (document.title === '猎聘' && bodyText.length < 400) return { status: 'login_required' };
  if (/职位不存在|职位已下线|该职位已关闭|页面不存在/.test(bodyText)) return { status: 'job_not_found' };
  if (/滑动验证|安全验证|访问过于频繁|请完成安全验证|人机验证/.test(bodyText)) return { status: 'rate_limited' };
  let jd = clean((document.querySelector('section.job-intro-container') || {}).innerText);
  jd = jd.replace(/^职位介绍\s*/, '');
  const title = clean((document.querySelector('.job-title-box .ellipsis-1') || document.querySelector('h1') || {}).innerText);
  const salary = clean((document.querySelector('.job-salary') || {}).innerText).replace(/\s+/g, '');
  const city = clean((document.querySelector('.job-dq-box .ellipsis-1') || {}).innerText);
  const company = clean((document.querySelector('.company-info-container .ellipsis-1') || document.querySelector('[data-nick="job-detail-company-info"] .ellipsis-1') || {}).innerText);
  return {
    status: title && jd.length >= 40 ? 'ready' : 'selector_changed',
    title, company, city, salary,
    experience: '', education: '',
    tagsRaw: '',
    jd: jd.slice(0, 20000),
  };
})()
"""

EXTRACT_JS = LIEPIN_EXTRACT_JS
