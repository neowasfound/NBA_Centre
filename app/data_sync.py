
from datetime import datetime
from zoneinfo import ZoneInfo

from app import db
from app.models import NBATeam, NBAGame
from app.nba_api import get_teams, get_season_games


def sync_teams():

    teams = get_teams()

    for team in teams:

        saved_team = NBATeam.query.filter_by(
            api_id=team["id"]
        ).first()

        if saved_team:

            saved_team.data = team

        else:

            saved_team = NBATeam(
                api_id=team["id"],
                data=team
            )

            db.session.add(saved_team)

    db.session.commit()

    return len(teams)


def sync_season_games(season=2026):

    games = get_season_games(season)

    for game in games:

        saved_game = NBAGame.query.filter_by(
            api_id=game["id"]
        ).first()

        if saved_game:

            saved_game.data = game
            saved_game.season = season
            saved_game.game_date = game.get("date", "")[:10]

        else:

            saved_game = NBAGame(
                api_id=game["id"],
                season=season,
                game_date=game.get("date", "")[:10],
                data=game
            )

            db.session.add(saved_game)

    db.session.commit()

    return len(games)


def sync_nba_data(season=2026):

    team_count = sync_teams()

    game_count = sync_season_games(season)

    return {
        "teams_saved": team_count,
        "games_saved": game_count,
        "synced_at": datetime.now(
            ZoneInfo("Africa/Johannesburg")
        ).isoformat()
    }
