import unittest
from datetime import datetime
from zoneinfo import ZoneInfo
from unittest.mock import patch

from app import create_app
from config import Config


class RouteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.object(Config, "SQLALCHEMY_DATABASE_URI", "sqlite:///:memory:"), \
             patch.object(Config, "SECRET_KEY", "test-only"):
            cls.app = create_app()
        cls.app.config["TESTING"] = True

    def test_saved_results_remain_when_live_api_fails(self):
        today = datetime.now(ZoneInfo("Africa/Johannesburg")).date().isoformat()
        game = {"id": 1, "date": today, "status_state": "final", "status": "Final",
                "home_team": {"abbreviation": "BOS", "full_name": "Boston Celtics"},
                "visitor_team": {"abbreviation": "NYK", "full_name": "New York Knicks"},
                "home_team_score": 100, "visitor_team_score": 90}
        with patch("app.routes.get_saved_season_games", return_value=[game]), \
             patch("app.routes.get_games", side_effect=RuntimeError("private error")):
            response = self.app.test_client().get("/games")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"temporarily unavailable", response.data)
        self.assertIn(b"BOS", response.data)
        self.assertNotIn(b"private error", response.data)

    def test_player_page_does_not_mutate_cached_response(self):
        player = {"id": 1, "first_name": "Test", "last_name": "Player", "team": None}
        with patch("app.routes.get_player", return_value=player), \
             patch("app.routes.get_espn_headshot", return_value="https://example.com/photo.png"):
            self.assertEqual(self.app.test_client().get("/players/1").status_code, 200)
        self.assertNotIn("headshot", player)
