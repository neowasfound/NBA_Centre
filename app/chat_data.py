"""Public ESPN data fallback for the assistant when stored NBA data is absent."""
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor
import re
from zoneinfo import ZoneInfo

import requests
from cachetools import TTLCache, cached

BASE = "https://site.api.espn.com/apis"
LOCAL_ZONE = ZoneInfo("Africa/Johannesburg")


@cached(TTLCache(maxsize=1, ttl=300))
def public_standings():
    response = requests.get(
        f"{BASE}/v2/sports/basketball/nba/standings", timeout=10
    )
    response.raise_for_status()
    conferences = {}
    for group in response.json().get("children", []):
        name = group.get("name", "")
        conference = "East" if "Eastern" in name else "West" if "Western" in name else None
        if not conference:
            continue
        entries = []
        for entry in group.get("standings", {}).get("entries", []):
            team = entry.get("team", {})
            stats = {stat["name"]: stat.get("value") for stat in entry.get("stats", [])}
            if not team.get("abbreviation") or "wins" not in stats or "losses" not in stats:
                continue
            entries.append({
                "id": "espn:" + team["abbreviation"],
                "name": team.get("displayName", ""),
                "full_name": team.get("displayName", ""),
                "city": team.get("location", ""),
                "abbreviation": team["abbreviation"],
                "conference": conference,
                "division": team.get("division", ""),
                "wins": int(stats["wins"]),
                "losses": int(stats["losses"]),
                "point_diff": int(stats.get("pointDifferential") or 0),
                "position": int(stats.get("playoffSeed") or 0),
            })
        conferences[conference] = sorted(entries, key=lambda t: t["position"] or 99)
    return conferences


@cached(TTLCache(maxsize=32, ttl=60))
def public_games(start_date, end_date=None):
    if end_date:
        start = datetime.fromisoformat(start_date).date()
        end = datetime.fromisoformat(end_date).date()
        days = [min(start, end) + timedelta(days=i) for i in range(min(abs((end - start).days) + 1, 8))]
        with ThreadPoolExecutor(max_workers=4) as pool:
            return [game for batch in pool.map(public_games, (day.isoformat() for day in days)) for game in batch]
    dates = start_date.replace("-", "")
    response = requests.get(
        f"{BASE}/site/v2/sports/basketball/nba/scoreboard",
        params={"dates": dates, "limit": 300}, timeout=10,
    )
    response.raise_for_status()
    games = []
    for event in response.json().get("events", []):
        competition = (event.get("competitions") or [{}])[0]
        competitors = {c.get("homeAway"): c for c in competition.get("competitors", [])}
        if not all(side in competitors for side in ("home", "away")):
            continue
        status = event.get("status", {}).get("type", {}).get("state")
        state = {"pre": "scheduled", "in": "in_progress", "post": "final"}.get(status)
        try:
            local = datetime.fromisoformat(event["date"].replace("Z", "+00:00")).astimezone(LOCAL_ZONE)
        except (KeyError, ValueError):
            local = None

        def team(side):
            data = competitors[side].get("team", {})
            abbr = data.get("abbreviation", "")
            return {"id": "espn:" + abbr, "abbreviation": abbr, "full_name": data.get("displayName", "")}

        def score(side):
            try:
                return int(competitors[side].get("score", 0))
            except (TypeError, ValueError):
                return None

        games.append({
            "id": event.get("id"), "date": event.get("date", ""), "status_state": state,
            "home_team": team("home"), "visitor_team": team("away"),
            "home_team_score": score("home"), "visitor_team_score": score("away"),
            "local_date": local.strftime("%d %B %Y") if local else None,
            "local_time": local.strftime("%H:%M") if local else None,
        })
    return games


def public_team_directory():
    return [team for teams in public_standings().values() for team in teams]


@cached(TTLCache(maxsize=128, ttl=3600))
def public_players(name):
    response = requests.get(
        "https://site.web.api.espn.com/apis/search/v2",
        params={"query": name, "limit": 5}, timeout=10,
    )
    response.raise_for_status()
    players = []
    for group in response.json().get("results", []):
        if group.get("type") != "player":
            continue
        for player in group.get("contents", []):
            if player.get("defaultLeagueSlug") != "nba":
                continue
            link = (player.get("link") or {}).get("web", "")
            if link.startswith("https://www.espn.com/nba/player/"):
                match = re.search(r"/id/(\d+)", link)
                players.append({"name": player.get("displayName", ""),
                                "team": player.get("subtitle", ""), "url": link,
                                "id": match.group(1) if match else None})
    return players[:3]


@cached(TTLCache(maxsize=128, ttl=3600))
def public_player_details(player_id):
    if not str(player_id).isdigit():
        return {}
    response = requests.get(
        f"https://sports.core.api.espn.com/v2/sports/basketball/leagues/nba/athletes/{player_id}",
        params={"lang": "en", "region": "us"}, timeout=10,
    )
    response.raise_for_status()
    return response.json()


def same_team(game_team, team):
    return bool(game_team) and (
        game_team.get("id") == team.get("id")
        or bool(game_team.get("abbreviation")) and
        game_team["abbreviation"].upper() == team.get("abbreviation", "").upper()
    )
