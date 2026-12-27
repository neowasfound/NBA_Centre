"""Manual live API check. Run explicitly with python test_api.py."""
import argparse

from dotenv import load_dotenv

from app.nba_api import get_games


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("date", help="Game date in YYYY-MM-DD format")
    args = parser.parse_args()
    load_dotenv()
    games = get_games(date=args.date)
    print(f"Games for {args.date}: {len(games)}")
    for game in games:
        print(
            f"{game['visitor_team']['abbreviation']} {game['visitor_team_score']} - "
            f"{game['home_team_score']} {game['home_team']['abbreviation']} | "
            f"{game.get('status_state', 'unknown')}"
        )


if __name__ == "__main__":
    main()
