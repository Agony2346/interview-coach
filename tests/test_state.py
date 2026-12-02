import unittest

from src.interview_coach.state import InvalidTransition, require_question_transition, require_task_transition


class StateTests(unittest.TestCase):
    def test_valid_task_transition(self):
        result = require_task_transition("blueprint_ready", "interviewing")
        self.assertEqual(result.to_status, "interviewing")

    def test_invalid_task_transition_fails_closed(self):
        with self.assertRaises(InvalidTransition):
            require_task_transition("draft", "interviewing")

    def test_answer_cannot_move_back_to_pending(self):
        with self.assertRaises(InvalidTransition):
            require_question_transition("evaluated", "pending")


if __name__ == "__main__":
    unittest.main()

