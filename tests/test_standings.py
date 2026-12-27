import unittest

from app.standings import (
    calculate_team_records, calculate_postseason_records,
    get_conference_standings, get_postseason_eligible_teams,
)


class StandingsTests(unittest.TestCase):
    def test_tied_teams_use_head_to_head_instead_of_input_order(self):
        teams = [
            {"id": 1, "full_name": "First", "abbreviation": "F", "conference": "East", "division": "Atlantic"},
            {"id": 2, "full_name": "Second", "abbreviation": "S", "conference": "East", "division": "Atlantic"},
            {"id": 3, "full_name": "Third", "abbreviation": "T", "conference": "West", "division": "Pacific"},
        ]
        def game(home, away, home_score, away_score):
            return {"home_team": teams[home], "visitor_team": teams[away],
                    "home_team_score": home_score, "visitor_team_score": away_score}

        # Both East teams finish 1–1, with Second winning the head-to-head.
        games = [game(1, 0, 100, 90), game(0, 2, 100, 90), game(2, 1, 100, 90)]
        records = calculate_team_records(games, teams)
        calculate_postseason_records(games, records, get_postseason_eligible_teams(records))
        standings = get_conference_standings(records)
        self.assertEqual([team["id"] for team in standings["East"]], [2, 1])
        self.assertTrue(standings["East"][0]["is_division_leader"])
        self.assertEqual(standings["West"][0]["games_played"], 2)

    def test_empty_standings(self):
        self.assertEqual(get_conference_standings({}), {"East": [], "West": []})
