"""Small, deterministic summaries based on completed game data."""
import re

from app.chat_data import same_team

_NUMBERS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
            "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}


def requested_form_count(text):
    """Return a bounded window for recent-form questions, or None for other intents."""
    match = re.search(r"\b(?:last|past|previous)\s+(\d+|" + "|".join(_NUMBERS) + r")\s+(?:games?|matches?)\b", text)
    if match:
        value = match.group(1)
        return max(1, min(10, int(value) if value.isdigit() else _NUMBERS[value]))
    if re.search(r"\b(?:recent form|lately|winning streak|losing streak|current streak)\b", text):
        return 5
    return None


def completed_games_for(games, team, opponent=None):
    results = []
    for game in games:
        if game.get("status_state") != "final":
            continue
        home, away = game.get("home_team") or {}, game.get("visitor_team") or {}
        home_score, away_score = game.get("home_team_score"), game.get("visitor_team_score")
        if not isinstance(home_score, (int, float)) or not isinstance(away_score, (int, float)) or home_score == away_score:
            continue
        if not (same_team(home, team) or same_team(away, team)):
            continue
        if opponent and not (same_team(home, opponent) or same_team(away, opponent)):
            continue
        results.append(game)
    return sorted(results, key=lambda game: game.get("datetime") or game.get("date") or "", reverse=True)


def game_result_for(game, team):
    home = game.get("home_team") or {}
    at_home = same_team(home, team)
    own = game["home_team_score"] if at_home else game["visitor_team_score"]
    other = game["visitor_team_score"] if at_home else game["home_team_score"]
    opponent = (game.get("visitor_team") if at_home else home) or {}
    return ("W" if own > other else "L", own, other,
            opponent.get("abbreviation") or opponent.get("full_name") or "?",
            (game.get("local_date") or game.get("date") or "Date unknown")[:20])


def form_summary(games, team, count, opponent=None):
    results = [game_result_for(game, team) for game in completed_games_for(games, team, opponent)[:count]]
    if not results:
        return None
    wins = sum(result[0] == "W" for result in results)
    streak = 0
    for result in results:
        if result[0] != results[0][0]:
            break
        streak += 1
    label = team['full_name'] + (f" vs {opponent['full_name']}" if opponent else "")
    lines = [f"{label}: {wins}-{len(results) - wins} in the latest {len(results)} available results.",
             f"Streak within these results: {results[0][0]}{streak}."]
    lines.extend(f"{date} · {outcome} {own}-{other} vs {opponent}" for outcome, own, other, opponent, date in results)
    return "\n".join(lines)
