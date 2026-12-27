from run import app
from app import db

from app.data_sync import sync_nba_data


if __name__ == "__main__":

    with app.app_context():

        print("Starting NBA database sync...")

        try:

            # The sync job initializes missing tables before writing data.
            db.create_all()

            result = sync_nba_data(season=2026)

            print("\nDatabase sync completed!")
            print(f"Teams saved: {result['teams_saved']}")
            print(f"Games saved: {result['games_saved']}")
            print(f"Synced at: {result['synced_at']}")

        except Exception as e:

            print("\nDatabase sync failed.")
            print(str(e))

            raise
