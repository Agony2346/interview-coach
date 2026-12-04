import os
import tempfile
import unittest
from pathlib import Path

from src.interview_coach.config import AIConfig, _read_dotenv

AI_KEYS = ("INTERVIEW_AI_MODE", "INTERVIEW_AI_BASE_URL", "INTERVIEW_AI_API_KEY", "INTERVIEW_AI_MODEL")


class DotenvTests(unittest.TestCase):
    def setUp(self):
        self.saved = {key: os.environ.pop(key, None) for key in AI_KEYS}

    def tearDown(self):
        for key, value in self.saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

    def test_reads_env_file_without_touching_process_env(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / ".env").write_text(
                "# comment\n"
                "INTERVIEW_AI_MODE=openai-compatible\n"
                'INTERVIEW_AI_BASE_URL="https://api.example.com/v1"\n'
                "INTERVIEW_AI_API_KEY='sk-test'\n"
                "INTERVIEW_AI_MODEL=demo-model\n",
                encoding="utf-8",
            )
            before = dict(os.environ)
            config = AIConfig.from_env(root)
            self.assertEqual(dict(os.environ), before)
            self.assertEqual(config.mode, "openai-compatible")
            self.assertEqual(config.base_url, "https://api.example.com/v1")
            self.assertEqual(config.api_key, "sk-test")
            self.assertEqual(config.model, "demo-model")

    def test_real_environment_wins_over_env_file(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / ".env").write_text("INTERVIEW_AI_MODEL=from-file\n", encoding="utf-8")
            os.environ["INTERVIEW_AI_MODEL"] = "from-env"
            config = AIConfig.from_env(root)
            self.assertEqual(config.model, "from-env")

    def test_missing_env_file_is_fine(self):
        with tempfile.TemporaryDirectory() as temp:
            self.assertEqual(_read_dotenv(Path(temp)), {})
            self.assertEqual(AIConfig.from_env(Path(temp)).mode, "offline")


if __name__ == "__main__":
    unittest.main()
