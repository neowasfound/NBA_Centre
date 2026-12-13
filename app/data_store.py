from app.models import NBATeam, NBAGame


def get_saved_teams():

    saved_teams = NBATeam.query.all()

    return [
        team.data
        for team in saved_teams
    ]


def get_saved_season_games(season=2026):

    saved_games = NBAGame.query.filter_by(
        season=season
    ).all()

    return [
        game.data
        for game in saved_games
    ]
