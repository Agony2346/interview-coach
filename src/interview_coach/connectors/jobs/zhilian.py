"""智联招聘 (zhaopin.com) job-detail parsing. Selectors per BossHunter zhilian.py:266-303."""

from __future__ import annotations

import re
from urllib.parse import urlsplit, urlunsplit

from .base import JobParseError

PLATFORM = "zhilian"

DETAIL_PATH_PATTERN = re.compile(r"^/(?:jobdetail|job|position|detail)/[^/?]+")
ALLOWED_HOSTS = {"zhaopin.com", "www.zhaopin.com"}


def validate(url: str) -> tuple[str, list[str]]:
    parsed = urlsplit(url)
    host = (parsed.hostname or "").lower()
    if host not in ALLOWED_HOSTS and not host.endswith(".zhaopin.com"):
        raise JobParseError("invalid_url", "not a zhaopin.com URL")
    if not DETAIL_PATH_PATTERN.match(parsed.path):
        raise JobParseError("invalid_url", "not a Zhaopin job detail URL")
    canonical = urlunsplit(("https", host, parsed.path, parsed.query, ""))
    return canonical, []


ZHILIAN_EXTRACT_JS = r"""
(() => {
  const clean = (s) => (s || '').replace(/\s+/g, ' ').trim();
  const bodyText = (document.body && document.body.innerText) || '';
  let jd = '';
  for (const card of document.querySelectorAll('.job-detail-card')) {
    const head = clean((card.querySelector('.job-detail-card__title') || {}).innerText);
    if (head.includes('职位描述')) {
      jd = clean((card.querySelector('.job-detail-card__body') || {}).innerText);
      break;
    }
  }
  for (const sel of ['.describtion-card__detail-content', '.describtion__detail-content', '.job-detail', '.jobdetail', '.job-intro', '.job-description']) {
    if (jd.length < 40) jd = clean((document.querySelector(sel) || {}).innerText);
  }
  const title = clean((document.querySelector('.job-detail-summary__title-text, .summary-planes__title, h1.jobinfo__name, .job-name, .job-title, h1') || {}).innerText);
  const salary = clean((document.querySelector('.job-detail-summary__salary, .summary-planes__salary, p.jobinfo__salary, .job-salary, .salary') || {}).innerText);
  const company = clean((document.querySelector('.job-card--active .job-card__company-name, .job-detail-summary__company-name, .company-info__name, div.companyinfo__name, .company-name, .company') || {}).innerText);
  const city = clean((document.querySelector('.job-detail-summary__tag, .address-info__content, .summary-planes__info, .jobinfo__city, .job-city, .city') || {}).innerText);
  const tags = clean((document.querySelector('.job-detail-summary__tag, .summary-planes__info') || {}).innerText);
  const loginWall = /请先登录|登录失效|扫码登录|登录查看更多|立即登录/.test(bodyText) && jd.length < 40;
  const blocked = /验证码|滑块/.test(bodyText) && jd.length < 40;
  if (loginWall) return { status: 'login_required' };
  if (blocked) return { status: 'captcha' };
  if (/访问频繁|频率限制/.test(bodyText) && jd.length < 40) return { status: 'rate_limited' };
  return {
    status: title && jd.length >= 40 ? 'ready' : 'selector_changed',
    title, company, city, salary,
    experience: '', education: '',
    tagsRaw: tags,
    jd: jd.slice(0, 20000),
  };
})()
"""

EXTRACT_JS = ZHILIAN_EXTRACT_JS
