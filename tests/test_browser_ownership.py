import os
import tempfile
import threading
import unittest
from pathlib import Path

from src.interview_coach.browser.ownership import BrowserBusyError, browser_execution


class BrowserOwnershipTests(unittest.TestCase):
    def test_nested_execution_in_one_thread_is_reentrant(self):
        with browser_execution():
            with browser_execution():
                pass

    def test_second_thread_gets_busy_error(self):
        errors = []

        def other():
            try:
                with browser_execution():
                    pass
            except BrowserBusyError as exc:
                errors.append(exc)

        with browser_execution():
            worker = threading.Thread(target=other)
            worker.start()
            worker.join(5)
        self.assertEqual(len(errors), 1)

    def test_lock_file_key_follows_runtime_port(self):
        marker = "39877"
        old = os.environ.get("INTERVIEW_BROWSER_PROXY_PORT")
        os.environ["INTERVIEW_BROWSER_PROXY_PORT"] = marker
        try:
            with browser_execution():
                pass
            lock_path = Path(tempfile.gettempdir()) / f"interview-coach-browser-{marker}.lock"
            self.assertTrue(lock_path.exists())
            lock_path.unlink()
        finally:
            if old is None:
                os.environ.pop("INTERVIEW_BROWSER_PROXY_PORT", None)
            else:
                os.environ["INTERVIEW_BROWSER_PROXY_PORT"] = old


if __name__ == "__main__":
    unittest.main()
