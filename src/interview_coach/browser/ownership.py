"""One InterviewCoach workflow at a time may control the dedicated browser."""

from __future__ import annotations

import contextlib
import os
import tempfile
import threading
from pathlib import Path
from typing import Iterator


class BrowserBusyError(RuntimeError):
    pass


_thread_lock = threading.RLock()
_local = threading.local()


@contextlib.contextmanager
def browser_execution() -> Iterator[None]:
    if getattr(_local, "depth", 0):
        _local.depth += 1
        try:
            yield
        finally:
            _local.depth -= 1
        return

    if not _thread_lock.acquire(blocking=False):
        raise BrowserBusyError("Browser is already in use by another InterviewCoach operation")

    stream = None
    acquired = False
    try:
        # The guarded resource is the machine-wide browser session behind the
        # runtime port, so the lock key must not depend on the working directory.
        key = os.getenv("INTERVIEW_BROWSER_PROXY_PORT", "3457")
        path = Path(tempfile.gettempdir()) / f"interview-coach-browser-{key}.lock"
        stream = path.open("a+b")
        stream.seek(0)
        if os.name == "nt":
            import msvcrt

            if path.stat().st_size == 0:
                stream.write(b"0")
                stream.flush()
                stream.seek(0)
            try:
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as exc:
                raise BrowserBusyError("Another InterviewCoach process is using the browser") from exc
        else:
            import fcntl

            try:
                fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError as exc:
                raise BrowserBusyError("Another InterviewCoach process is using the browser") from exc
        acquired = True
        _local.depth = 1
        yield
    finally:
        _local.depth = 0
        if stream is not None:
            if acquired:
                if os.name == "nt":
                    import msvcrt

                    stream.seek(0)
                    msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    import fcntl

                    fcntl.flock(stream.fileno(), fcntl.LOCK_UN)
            stream.close()
        _thread_lock.release()

