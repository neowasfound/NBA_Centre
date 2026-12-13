
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from app import db
from app.models import NBATeam, NBAGame
from app.nba_api import get_teams, get_games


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


def sync_recent_games(season=2026):

    today = datetime.now(
        ZoneInfo("Africa/Johannesburg")
    ).date()

    start_date = (
        today - timedelta(days=7)
    ).isoformat()

    end_date = (
        today + timedelta(days=7)
    ).isoformat()

    games = get_games(
        start_date=start_date,
        end_date=end_date
    )

    saved_count = 0

    for game in games:

        # Keep completed regular-season games only.
        if game.get("postseason"):
            continue

        if game.get("status_state") != "final":
            continue

        if game.get("period", 0) == 0:
            continue

        saved_game = NBAGame.query.filter_by(
            api_id=game["id"]
        ).first()

        if saved_game:
            saved_game.data = game
            saved_game.season = season
            saved_game.game_date = game.get(
                "date", ""
            )[:10]

        else:
            saved_game = NBAGame(
                api_id=game["id"],
                season=season,
                game_date=game.get("date", "")[:10],
                data=game
            )

            db.session.add(saved_game)

        saved_count += 1

    db.session.commit()

    return saved_count


def sync_nba_data(season=2026):

    team_count = sync_teams()

    game_count = sync_recent_games(season)

    return {
        "teams_saved": team_count,
        "games_saved": game_count,
        "synced_at": datetime.now(
            ZoneInfo("Africa/Johannesburg")
        ).isoformat()
    }
