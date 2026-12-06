"""前程无忧 (51job.com) job-detail parsing via the generic DOM extractor."""

from __future__ import annotations

import re
from urllib.parse import urlsplit, urlunsplit

from .base import JobParseError

PLATFORM = "job51"

JOB_ID_PATTERN = re.compile(r"/\d{5,}\.html")
ALLOWED_HOSTS = {"51job.com", "jobs.51job.com", "we.51job.com", "www.51job.com", "m.51job.com"}


def validate(url: str) -> tuple[str, list[str]]:
    parsed = urlsplit(url)
    host = (parsed.hostname or "").lower()
    if host not in ALLOWED_HOSTS and not host.endswith(".51job.com"):
        raise JobParseError("invalid_url", "not a 51job.com URL")
    if not JOB_ID_PATTERN.search(parsed.path):
        raise JobParseError("invalid_url", "not a 51job job detail URL")
    canonical = urlunsplit(("https", host, parsed.path, parsed.query, ""))
    return canonical, []


# No platform-specific DOM art exists (BossHunter uses its search API for 51job);
# the shared GENERIC_EXTRACTOR covers these pages and any selector drift elsewhere.
EXTRACT_JS = None
