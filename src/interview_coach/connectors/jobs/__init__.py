"""Job-detail URL parsing for BOSS直聘 / 智联 / 猎聘 / 前程无忧.

Facade: validate before navigate, extract in the user's own browser session,
risk-check only when extraction fails, never bypass login walls or captchas.
"""

from .base import (
    JobParseError,
    JobPosting,
    JobUrlParser,
    job_error_payload,
    parse_job_url,
)
from . import boss, job51, liepin, zhilian

PLATFORMS = {
    "boss": boss,
    "zhilian": zhilian,
    "liepin": liepin,
    "job51": job51,
}

__all__ = [
    "JobParseError",
    "JobPosting",
    "JobUrlParser",
    "PLATFORMS",
    "job_error_payload",
    "parse_job_url",
]
