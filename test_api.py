
from dotenv import load_dotenv
from app.nba_api import get_games

load_dotenv()

test_date = "2026-12-10"

try:
    games = get_games(date=test_date)

    print(f"NBA games for {test_date}")
    print(f"Games retrieved: {len(games)}")

    for game in games:
        print(
            f"{game['visitor_team']['abbreviation']} "
            f"{game['visitor_team_score']} - "
            f"{game['home_team_score']} "
            f"{game['home_team']['abbreviation']} "
            f"| {game['status']}"
        )

except Exception as error:
    print("API connection failed:")
    print(error)
