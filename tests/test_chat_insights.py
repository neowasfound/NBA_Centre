import unittest
from unittest.mock import patch

from sqlalchemy.exc import OperationalError

from app import create_app
from app.chat_insights import requested_form_count, form_summary
from config import Config


TEAMS = [
    {"id": 1, "full_name": "Boston Celtics", "abbreviation": "BOS"},
    {"id": 2, "full_name": "Los Angeles Lakers", "abbreviation": "LAL"},
    {"id": 3, "full_name": "Cleveland Cavaliers", "abbreviation": "CLE"},
]


def game(date, home, away, home_score, away_score, status="final"):
    return {"date": date, "home_team": TEAMS[home], "visitor_team": TEAMS[away],
            "home_team_score": home_score, "visitor_team_score": away_score,
            "status_state": status}


GAMES = [game("2026-12-01", 0, 1, 100, 90), game("2026-12-03", 1, 2, 110, 100),
         game("2026-12-05", 1, 0, 105, 100), game("2026-12-06", 1, 0, 20, 15, "in_progress")]


class InsightTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.object(Config, "SQLALCHEMY_DATABASE_URI", "sqlite:///:memory:"), \
             patch.object(Config, "SECRET_KEY", "test-only"):
            cls.app = create_app()
        cls.app.config["TESTING"] = True

    def setUp(self):
        self.client = self.app.test_client()
        for target, value in (("app.chat.get_saved_teams", TEAMS),
                              ("app.chat.get_saved_season_games", GAMES),
                              ("app.chat.interpret", None)):
            mock = patch(target, return_value=value)
            mock.start()
            self.addCleanup(mock.stop)

    def test_window_is_bounded_and_ignores_single_game(self):
        self.assertEqual(requested_form_count("last five games"), 5)
        self.assertEqual(requested_form_count("past 500 games"), 10)
        self.assertIsNone(requested_form_count("next game"))

    def test_recent_form_and_followup_use_completed_games(self):
        first = self.client.post("/chat", json={"message": "How have the Lakers done lately?"}).json
        self.assertIn("2-1", first["text"])
        self.assertIn("W2", first["text"])
        self.assertNotIn("20-15", first["text"])
        second = self.client.post("/chat", json={"message": "Their last two games", "context": first["context"]}).json
        self.assertIn("2-0", second["text"])

    def test_head_to_head_and_last_meeting(self):
        result = self.client.post("/chat", json={"message": "Lakers vs Celtics last 2 games"}).json
        self.assertIn("1-1", result["text"])
        self.assertNotIn("Cleveland", result["text"])
        last = self.client.post("/chat", json={"message": "Who won last time Lakers and Celtics played?"}).json
        self.assertIn("1-0", last["text"])
        self.assertIn("105-100", last["text"])

    def test_nickname_and_missing_results(self):
        result = self.client.post("/chat", json={"message": "Cavs last 5 games"}).json
        self.assertIn("Cleveland Cavaliers", result["text"])
        self.assertIn("0-1", result["text"])
        self.assertIsNone(form_summary([], TEAMS[0], 5))

    def test_database_failure_uses_public_directory(self):
        with patch("app.chat.get_saved_teams", side_effect=OperationalError("query", {}, Exception())), \
             patch("app.chat.public_team_directory", return_value=TEAMS):
            result = self.client.post("/chat", json={"message": "Tell me about the Celtics"})
        self.assertEqual(result.status_code, 200)
        self.assertIn("Boston Celtics", result.json["text"])

    def test_attribute_question_uses_data_not_freeform_ai(self):
        player = {"id": 23, "first_name": "LeBron", "last_name": "James", "height": "6 ft 9 in"}
        with patch("app.chat.get_players", return_value={"data": [player]}), \
             patch("app.chat.explain") as explain:
            result = self.client.post("/chat", json={"message": "What is LeBron's height?"})
        self.assertIn("6 ft 9 in", result.json["text"])
        explain.assert_not_called()

    def test_comparison_followup_uses_win_percentage(self):
        records = {"East": [{"id": 1, "name": "Boston Celtics", "wins": 30, "losses": 10, "point_diff": 5}],
                   "West": [{"id": 2, "name": "Los Angeles Lakers", "wins": 32, "losses": 18, "point_diff": 3}]}
        with patch("app.chat.calculate_team_records", return_value={}), \
             patch("app.chat.calculate_postseason_records", return_value={}), \
             patch("app.chat.get_postseason_eligible_teams", return_value=set()), \
             patch("app.chat.mark_division_leaders", return_value={}), \
             patch("app.chat.get_conference_standings", return_value=records):
            first = self.client.post("/chat", json={"message": "Compare Lakers and Celtics"}).json
            followup = self.client.post("/chat", json={"message": "Which has more wins?", "context": first["context"]}).json
        self.assertIn("Higher win percentage: Boston Celtics", followup["text"])
        self.assertIn("Most wins: Los Angeles Lakers", followup["text"])
        self.assertIn("32-18", followup["text"])
