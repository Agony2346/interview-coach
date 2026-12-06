import threading
import time
import unittest

from src.interview_coach.web.operations import OperationRunner
from src.interview_coach.web.router import ApiError


def wait_done(runner, timeout=5.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        snap = runner.snapshot()
        if snap["current"] is None:
            return snap
        time.sleep(0.01)
    raise AssertionError("operation did not finish in time")


class OperationRunnerTests(unittest.TestCase):
    def test_success_snapshot(self):
        runner = OperationRunner()
        op = runner.start("demo", lambda cancel: {"answer": 42}, summary={"task_id": "t1"})
        self.assertEqual(op["status"], "running")
        snap = wait_done(runner)
        self.assertEqual(snap["last"]["status"], "succeeded")
        self.assertEqual(snap["last"]["result"], {"answer": 42})
        self.assertEqual(snap["last"]["summary"], {"task_id": "t1"})

    def test_second_start_conflicts(self):
        runner = OperationRunner()
        release = threading.Event()

        def slow(cancel):
            release.wait(5)
            return {}

        runner.start("slow", slow)
        with self.assertRaises(ApiError) as ctx:
            runner.start("other", lambda cancel: {})
        self.assertEqual(ctx.exception.error_type, "op_conflict")
        release.set()
        wait_done(runner)

    def test_failure_carries_structured_error(self):
        runner = OperationRunner()
        runner.start("boom", lambda cancel: (_ for _ in ()).throw(ValueError("bad input")))
        snap = wait_done(runner)
        self.assertEqual(snap["last"]["status"], "failed")
        self.assertEqual(snap["last"]["error_type"], "invalid_params")
        self.assertEqual(snap["last"]["error"], "bad input")

    def test_cancel_sets_event(self):
        runner = OperationRunner()
        started = threading.Event()
        observed = {}

        def cancellable(cancel):
            started.set()
            for _ in range(500):
                if cancel.is_set():
                    observed["cancelled"] = True
                    raise RuntimeError("采集已取消")
                time.sleep(0.01)
            return {}

        runner.start("collect", cancellable)
        started.wait(5)
        result = runner.cancel()
        self.assertTrue(result["cancelled"].startswith("op_"))
        snap = wait_done(runner)
        self.assertTrue(observed.get("cancelled"))
        self.assertEqual(snap["last"]["status"], "cancelled")

    def test_cancel_without_running_op_conflicts(self):
        runner = OperationRunner()
        with self.assertRaises(ApiError) as ctx:
            runner.cancel()
        self.assertEqual(ctx.exception.error_type, "op_conflict")


if __name__ == "__main__":
    unittest.main()
