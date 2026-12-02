import tempfile
import unittest
from pathlib import Path

from src.interview_coach.sources import content_hash, heuristic_extract_experiences, source_from_text


class SourceTests(unittest.TestCase):
    def test_duplicate_content_has_same_hash(self):
        self.assertEqual(content_hash("Q1. 测试问题？"), content_hash("Q1. 测试问题？\n"))

    def test_only_explicit_questions_are_extracted(self):
        items = heuristic_extract_experiences("前言\nQ1. 如何设计缓存？\nQ2. 为什么使用 Kafka？", "src_1")
        self.assertEqual([item["question"] for item in items], ["如何设计缓存？", "为什么使用 Kafka？"])

    def test_empty_source_rejected(self):
        with self.assertRaises(ValueError):
            source_from_text("task", "", title="empty")


if __name__ == "__main__":
    unittest.main()

