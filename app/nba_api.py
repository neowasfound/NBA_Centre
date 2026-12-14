
import os
import requests
import time

from datetime import datetime
from email.utils import parsedate_to_datetime
from zoneinfo import ZoneInfo
from functools import lru_cache
from cachetools import TTLCache, cached


BASE_URL = "https://api.balldontlie.io/v1"


def get_api_headers():

    api_key = os.getenv("BALLDONTLIE_API_KEY")

    if not api_key:
        raise ValueError("BALLDONTLIE API key is missing.")

    return {
        "Authorization": api_key
    }


def get_retry_delay(response, default=12):

    retry_after = response.headers.get("Retry-After")

    if not retry_after:
        return default

    try:
        return max(float(retry_after), default)

    except ValueError:
        try:
            retry_date = parsedate_to_datetime(retry_after)

            seconds = (
                retry_date - datetime.now(retry_date.tzinfo)
            ).total_seconds()

            return max(seconds, default)

        except (TypeError, ValueError):
            return default


# GAMES
# Cache game schedules and scores for 60 seconds.


@cached(cache=TTLCache(maxsize=20, ttl=60))
def get_games(date=None, start_date=None, end_date=None):

    headers = get_api_headers()

    games = []
    cursor = None

    while True:

        params = {
            "per_page": 100
        }

        if date:
            params["dates[]"] = date

        if start_date:
            params["start_date"] = start_date

        if end_date:
            params["end_date"] = end_date

        if cursor:
            params["cursor"] = cursor

        response = requests.get(
            f"{BASE_URL}/games",
            headers=headers,
            params=params,
            timeout=30
        )

        response.raise_for_status()

        data = response.json()

        games.extend(data.get("data", []))

        cursor = data.get("meta", {}).get("next_cursor")

        if not cursor:
            break

    for game in games:

        game_datetime = game.get("datetime")

        try:
            parsed_datetime = datetime.fromisoformat(
                game_datetime.replace("Z", "+00:00")
            )

            if parsed_datetime.tzinfo is None:
                parsed_datetime = parsed_datetime.replace(
                    tzinfo=ZoneInfo("UTC")
                )

            local_time = parsed_datetime.astimezone(
                ZoneInfo("Africa/Johannesburg")
            )

            game["local_date"] = local_time.strftime("%d %B %Y")
            game["local_time"] = local_time.strftime("%H:%M")

        except (ValueError, AttributeError, TypeError):
            game["local_date"] = None
            game["local_time"] = None

    return games



# TEAMS
# Cache the team directory for 24 hours.

@cached(cache=TTLCache(maxsize=20, ttl=60))
def get_games(date=None, start_date=None, end_date=None):

    headers = get_api_headers()

    games = []
    cursor = None
    first_request = True

    while True:

        params = {
            "per_page": 100
        }

        if date:
            params["dates[]"] = date

        if start_date:
            params["start_date"] = start_date

        if end_date:
            params["end_date"] = end_date

        if cursor:
            params["cursor"] = cursor

        # Respect the free API request limit between pages.
        if not first_request:
            time.sleep(12)

        first_request = False

        for attempt in range(3):

            try:
                response = requests.get(
                    f"{BASE_URL}/games",
                    headers=headers,
                    params=params,
                    timeout=30
                )

                if response.status_code == 429:

                    if attempt == 2:
                        response.raise_for_status()

                    delay = get_retry_delay(response)
                    time.sleep(delay)
                    continue

                response.raise_for_status()
                break

            except requests.exceptions.RequestException:

                if attempt == 2:
                    raise

                time.sleep(5 * (attempt + 1))

        data = response.json()

        games.extend(data.get("data", []))

        cursor = data.get("meta", {}).get("next_cursor")

        if not cursor:
            break

    # Convert game times to South African time.
    for game in games:

        game_datetime = game.get("datetime")

        try:
            parsed_datetime = datetime.fromisoformat(
                game_datetime.replace("Z", "+00:00")
            )

            if parsed_datetime.tzinfo is None:
                parsed_datetime = parsed_datetime.replace(
                    tzinfo=ZoneInfo("UTC")
                )

            local_time = parsed_datetime.astimezone(
                ZoneInfo("Africa/Johannesburg")
            )

            game["local_date"] = local_time.strftime("%d %B %Y")
            game["local_time"] = local_time.strftime("%H:%M")

        except (ValueError, AttributeError, TypeError):
            game["local_date"] = None
            game["local_time"] = None

    return games

@cached(cache=TTLCache(maxsize=1, ttl=21600))
def get_season_games(season=2026):

    headers = get_api_headers()

    today = datetime.now(
        ZoneInfo("Africa/Johannesburg")
    ).date().isoformat()

    games = []
    cursor = None
    first_request = True

    while True:

        params = {
            "seasons[]": season,
            "season_type": "regular",
            "per_page": 100,
            "end_date": today
        }

        if cursor:
            params["cursor"] = cursor

        # Stay within the free API request limit.
        if not first_request:
            time.sleep(12)

        first_request = False

        for attempt in range(3):

            try:
                response = requests.get(
                    f"{BASE_URL}/games",
                    headers=headers,
                    params=params,
                    timeout=20
                )

                if response.status_code == 429:

                    if attempt == 2:
                        response.raise_for_status()

                    delay = get_retry_delay(response)

                    time.sleep(delay)
                    continue

                response.raise_for_status()
                break

            except requests.exceptions.RequestException:

                if attempt == 2:
                    raise

                time.sleep(5 * (attempt + 1))

        data = response.json()

        games.extend(data.get("data", []))

        cursor = data.get("meta", {}).get("next_cursor")

        if not cursor:
            break

    completed_games = [
        game for game in games
        if game.get("status_state") == "final"
        and not game.get("postseason", False)
        and not game.get("postponed", False)
        and game.get("date", "") <= today
    ]

    return completed_games


# PLAYERS
# Cache player searches for one hour.

@cached(cache=TTLCache(maxsize=100, ttl=3600))
def get_players(search=None, cursor=None):

    headers = get_api_headers()

    params = {
        "per_page": 100
    }

    if search:
        params["search"] = search

    if cursor:
        params["cursor"] = cursor

    response = requests.get(
        f"{BASE_URL}/players",
        headers=headers,
        params=params,
        timeout=30
    )

    response.raise_for_status()

    return response.json()


# ESPN PLAYER HEADSHOTS
# Keep the existing memory cache.

@lru_cache(maxsize=500)
def get_espn_headshot(first_name, last_name):

    player_name = f"{first_name} {last_name}"

    try:
        response = requests.get(
            "https://site.web.api.espn.com/apis/search/v2",
            params={
                "query": player_name,
                "limit": 5
            },
            timeout=10
        )

        response.raise_for_status()

        results = response.json().get("results", [])

        for result in results:

            if result.get("type") != "player":
                continue

            for player in result.get("contents", []):

                if player.get("displayName", "").lower() == player_name.lower():

                    return player.get("image", {}).get("default")

    except requests.RequestException:
        return None

    return None


# INDIVIDUAL PLAYER
# Cache individual player profiles for one hour.

@cached(cache=TTLCache(maxsize=500, ttl=3600))
def get_player(player_id):

    headers = get_api_headers()

    response = requests.get(
        f"{BASE_URL}/players/{player_id}",
        headers=headers,
        timeout=30
    )

    response.raise_for_status()

    return response.json()["data"]


# INDIVIDUAL TEAM
# Cache individual team profiles for 24 hours.

@cached(cache=TTLCache(maxsize=30, ttl=86400))
def get_team(team_id):

    headers = get_api_headers()

    response = requests.get(
        f"{BASE_URL}/teams/{team_id}",
        headers=headers,
        timeout=30
    )

    response.raise_for_status()

    return response.json()["data"]
