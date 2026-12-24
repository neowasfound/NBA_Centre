import unittest
from unittest.mock import patch

from config import Config
from app import create_app


class ChatTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        Config.SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
        Config.SECRET_KEY = "test-only"
        cls.app = create_app()
        cls.app.config["TESTING"] = True

    def setUp(self):
        self.client = self.app.test_client()
        for target, value in (
            ("app.chat.public_team_directory", []),
            ("app.chat.public_standings", {}),
            ("app.chat.interpret", None),
        ):
            mocked = patch(target, return_value=value)
            mocked.start()
            self.addCleanup(mocked.stop)

    def test_help_and_invalid_input(self):
        with patch("app.chat.get_saved_teams", return_value=[]):
            response = self.client.post("/chat", json={"message": "Hello"})
        self.assertIn("standings", response.json["text"])
        for payload in ({}, {"message": ""}, {"message": "x" * 301}, []):
            self.assertEqual(self.client.post("/chat", json=payload).status_code, 400)

    def test_glossary_answers_general_basketball_question(self):
        response = self.client.post("/chat", json={"message": "What is a triple-double?"})
        self.assertEqual(response.status_code, 200)
        self.assertIn("three statistical categories", response.json["text"])

    def test_live_scores(self):
        games = [
            {"status_state": "in_progress", "visitor_team": {"abbreviation": "BOS"},
             "home_team": {"abbreviation": "NYK"}, "visitor_team_score": 78, "home_team_score": 82},
            {"status_state": "scheduled"},
        ]
        with patch("app.chat.get_games", return_value=games):
            response = self.client.post("/chat", json={"message": "Live games"})
        self.assertIn("BOS 78 – 82 NYK", response.json["text"])
        self.assertEqual(response.json["link"]["url"], "/games")

    def test_team_and_player_links(self):
        teams = [{"id": 1, "full_name": "Boston Celtics", "abbreviation": "BOS",
                  "conference": "East", "division": "Atlantic"}]
        with (
            patch("app.chat.get_saved_teams", return_value=teams),
            patch("app.chat.get_players", return_value={"data": [
                {"id": 23, "first_name": "LeBron", "last_name": "James", "position": "Forward",
                 "team": {"full_name": "Los Angeles Lakers"}}
            ]}),
        ):
            response = self.client.post("/chat", json={"message": "Tell me about the Celtics"})
            self.assertEqual(response.json["link"]["url"], "/teams/1")
            response = self.client.post("/chat", json={"message": "Find LeBron James"})
            self.assertEqual(response.json["link"]["url"], "/players/23")
            self.assertIn("Los Angeles Lakers", response.json["text"])

    def test_standings_and_upcoming(self):
        with (
            patch("app.chat.get_saved_teams", return_value=[{}]),
            patch("app.chat.get_saved_season_games", return_value=[{}]),
            patch("app.chat.calculate_team_records", return_value={}),
            patch("app.chat.calculate_postseason_records", return_value={}),
            patch("app.chat.get_postseason_eligible_teams", return_value=set()),
            patch("app.chat.mark_division_leaders", return_value={}),
            patch("app.chat.get_conference_standings", return_value={
                "West": [{"name": "Denver Nuggets", "wins": 30, "losses": 12}]
            }),
        ):
            response = self.client.post("/chat", json={"message": "West standings"})
            self.assertIn("Denver Nuggets — 30-12", response.json["text"])
        with patch("app.chat.get_games", return_value=[{
            "status_state": "scheduled", "visitor_team": {"abbreviation": "BOS"},
            "home_team": {"abbreviation": "NYK"}, "local_time": "19:00",
        }]) as games:
            response = self.client.post("/chat", json={"message": "Upcoming games"})
            self.assertIn("BOS at NYK", response.json["text"])
            self.assertIn("start_date", games.call_args.kwargs)

    def test_data_failure(self):
        with (
            patch("app.chat.get_games", side_effect=RuntimeError),
            patch("app.chat.public_games", side_effect=RuntimeError),
        ):
            response = self.client.post("/chat", json={"message": "Today's games"})
        self.assertEqual(response.status_code, 503)
        self.assertIn("temporarily unavailable", response.json["text"])

    def test_team_followup_and_comparison(self):
        teams = [
            {"id": 1, "full_name": "Boston Celtics", "abbreviation": "BOS"},
            {"id": 2, "full_name": "Los Angeles Lakers", "abbreviation": "LAL"},
        ]
        records = {"East": [{"id": 1, "name": "Boston Celtics", "wins": 30, "losses": 12, "point_diff": 8}],
                   "West": [{"id": 2, "name": "Los Angeles Lakers", "wins": 25, "losses": 17, "point_diff": 3}]}
        with (
            patch("app.chat.get_saved_teams", return_value=teams),
            patch("app.chat.get_saved_season_games", return_value=[{}]),
            patch("app.chat.calculate_team_records", return_value={}),
            patch("app.chat.calculate_postseason_records", return_value={}),
            patch("app.chat.get_postseason_eligible_teams", return_value=set()),
            patch("app.chat.mark_division_leaders", return_value={}),
            patch("app.chat.get_conference_standings", return_value=records),
        ):
            result = self.client.post("/chat", json={"message": "Compare Lakers and Celtics"}).json
            self.assertIn("25-17", result["text"])
            self.assertEqual(result["context"]["team_ids"], [2, 1])
            followup = self.client.post("/chat", json={
                "message": "What is their record?", "context": result["context"]
            }).json
            self.assertIn("Los Angeles Lakers", followup["text"])

    def test_player_followup(self):
        player = {"id": 23, "first_name": "LeBron", "last_name": "James",
                  "height": "6 ft 9 in", "team": {"full_name": "Los Angeles Lakers"}}
        with (
            patch("app.chat.get_players", return_value={"data": [player]}),
            patch("app.chat.get_player", return_value=player),
        ):
            result = self.client.post("/chat", json={"message": "Find LeBron James"}).json
            followup = self.client.post("/chat", json={
                "message": "How tall is he?", "context": result["context"]
            }).json
            self.assertIn("6 ft 9 in", followup["text"])


if __name__ == "__main__":
    unittest.main()
