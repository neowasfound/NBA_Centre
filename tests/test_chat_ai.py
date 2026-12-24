import os
import unittest
from unittest.mock import patch

import requests
from app.chat_ai import explain, interpret


class AITests(unittest.TestCase):
    @patch.dict(os.environ, {"GROQ_API_KEY": "test", "LOCAL_AI_URL": ""})
    @patch("app.chat_ai.requests.post")
    def test_groq_interpretation(self, post):
        post.return_value.json.return_value = {
            "choices": [{"message": {"content": '{"query":"Lakers record","explanation":""}'}}]
        }
        self.assertEqual(interpret("How are LA doing?", {})["query"], "Lakers record")
        self.assertEqual(post.call_args.kwargs["json"]["model"],
                         os.getenv("GROQ_MODEL", "openai/gpt-oss-20b"))

    @patch.dict(os.environ, {"GROQ_API_KEY": "", "LOCAL_AI_URL": "http://localhost:8087/v1/chat/completions"})
    @patch("app.chat_ai.requests.post", side_effect=requests.ConnectionError)
    def test_local_failure_falls_back(self, _):
        self.assertIsNone(interpret("Live games", {}))

    @patch.dict(os.environ, {"GROQ_API_KEY": "test", "LOCAL_AI_URL": ""})
    @patch("app.chat_ai.requests.post")
    def test_explanation_uses_model(self, post):
        post.return_value.json.return_value = {
            "choices": [{"message": {"content": "A salary cap limits team payrolls."}}]
        }
        self.assertIn("salary cap", explain("Explain the salary cap").lower())
