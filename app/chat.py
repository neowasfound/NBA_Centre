"""Rule-based NBA assistant with short-lived, browser-held conversation context."""
from datetime import datetime, timedelta
import re
from zoneinfo import ZoneInfo

from flask import Blueprint, jsonify, request, url_for
from sqlalchemy.exc import SQLAlchemyError
from requests import RequestException

from app import db
from app.data_store import get_saved_teams, get_saved_season_games
from app.chat_insights import requested_form_count, form_summary
from app.nba_api import get_games, get_players, get_player
from app.chat_data import (
    public_standings, public_team_directory, public_games, public_players, public_player_details, same_team,
)
from app.chat_ai import ai_enabled, interpret, explain
from app.standings import (
    calculate_team_records, get_postseason_eligible_teams,
    calculate_postseason_records, mark_division_leaders, get_conference_standings,
)

chat = Blueprint("chat", __name__)

CONCEPTS = {
    "triple double": "A triple-double means reaching double digits in three statistical categories in one game, commonly points, rebounds and assists. For example, 20 points, 11 rebounds and 10 assists qualifies.",
    "double double": "A double-double means reaching double digits in two statistical categories in one game, such as 18 points and 12 rebounds.",
    "pick and roll": "A pick-and-roll starts when a teammate screens the ball handler's defender, then moves toward the basket to receive a pass.",
    "zone defense": "In a zone defense, defenders guard areas of the court and adjust as the ball moves.",
    "net rating": "Net rating is offensive rating minus defensive rating, usually expressed as the point differential per 100 possessions.",
}

TEAM_NICKNAMES = {
    "cavs": "CLE", "mavs": "DAL", "sixers": "PHI", "dubs": "GSW",
    "wolves": "MIN", "blazers": "POR", "pels": "NOP", "clips": "LAC",
}


@chat.app_context_processor
def chat_settings():
    return {"chat_ai_enabled": ai_enabled()}


def games_for(start_date, end_date=None):
    try:
        if end_date:
            return get_games(start_date=start_date, end_date=end_date)
        return get_games(date=start_date)
    except Exception:
        return public_games(start_date, end_date)


def saved_or_empty(loader):
    try:
        return loader()
    except SQLAlchemyError:
        db.session.rollback()
        return []


def team_directory():
    teams = saved_or_empty(get_saved_teams)
    if teams:
        return teams
    try:
        return public_team_directory()
    except RequestException:
        return []


def reply_to(message, context=None):
    text = " ".join(message.lower().strip().split())
    words = set(re.findall(r"[a-z0-9]+", text))
    context = context if isinstance(context, dict) else {}

    def answer(body, label=None, endpoint=None, memory=None, **values):
        link = {"label": label, "url": url_for(endpoint, **values)} if endpoint else None
        return {"text": body, "link": link, "context": memory or {}}

    if words & {"help", "commands", "hello", "hi", "hey"}:
        return answer(
            "Ask me to compare teams, find a player, show a team's last result or next game, "
            "or list East/West standings. Try “Compare Lakers and Celtics”."
        )

    normalized = " ".join(re.findall(r"[a-z0-9]+", text))
    for term, definition in CONCEPTS.items():
        if term in normalized:
            return answer(definition)

    teams = team_directory()
    found = []
    for team in teams:
        name = team.get("full_name", "")
        abbr = team.get("abbreviation", "").lower()
        aliases = [name.lower(), name.lower().split()[-1] if name else ""]
        if abbr and abbr not in {"was", "no"}:
            aliases.append(abbr)
        aliases.extend(nickname for nickname, code in TEAM_NICKNAMES.items() if code.lower() == abbr)
        city = team.get("city", "").lower()
        if city and sum(t.get("city", "").lower() == city for t in teams) == 1:
            aliases.append(city)
        positions = [m.start() for alias in aliases if alias
                     for m in re.finditer(r"(?<!\w)" + re.escape(alias) + r"(?!\w)", text)]
        if positions:
            found.append((min(positions), team))
    found = [team for _, team in sorted(found, key=lambda item: item[0])]
    if not found and (words & {"their", "they", "them", "that", "its", "next", "last", "lately", "form", "streak",
                               "better", "both", "compare"} or ("which" in words and words & {"wins", "higher", "more"})):
        ids = context.get("team_ids", [])
        if isinstance(ids, list):
            found = [team for id_ in ids[:2] for team in teams if team["id"] == id_]

    memory = {"team_ids": [t["id"] for t in found[:2]],
              "team_names": [t["full_name"] for t in found[:2]]} if found else {}

    public_source = False

    def standings():
        nonlocal public_source
        games = saved_or_empty(get_saved_season_games)
        if not teams or not games:
            public_source = True
            live = public_standings()
            ids = {t["abbreviation"].upper(): t["id"] for t in teams}
            return {conf: [{**t, "id": ids.get(t["abbreviation"].upper(), t["id"])} for t in entries]
                    for conf, entries in live.items()}
        records = calculate_team_records(games, teams)
        records = calculate_postseason_records(games, records, get_postseason_eligible_teams(records))
        return get_conference_standings(mark_division_leaders(records))

    def standings_answer(body, memory=None):
        result = answer(body, "View standings", "main.teams_page", memory)
        if public_source:
            result["text"] += "\nSource: ESPN"
            result["link"] = {"label": "ESPN standings", "url": "https://www.espn.com/nba/standings"}
        return result

    form_count = requested_form_count(normalized)
    matchup = len(found) >= 2 and (
        bool(re.search(r"\b(?:head to head|h2h|last time|who won|last game|last meeting)\b", normalized))
        or (form_count is not None and bool(words & {"vs", "versus", "against"}))
    )
    if found and (form_count is not None or matchup):
        games = saved_or_empty(get_saved_season_games)
        source = ""
        if not games:
            today = datetime.now(ZoneInfo("Africa/Johannesburg")).date()
            games = public_games((today - timedelta(days=7)).isoformat(), today.isoformat())
            source = "\nSource: ESPN, last 8 calendar days."
        last_meeting = bool(re.search(r"\b(?:last time|who won|last game|last meeting)\b", normalized))
        count = form_count or (1 if last_meeting else 10)
        selected = found[:1] if matchup else found[:2]
        summaries = [form_summary(games, team, count, found[1] if matchup else None)
                     for team in selected]
        body = "\n\n".join(summary or f"No completed results available for {team['full_name']}."
                          for team, summary in zip(selected, summaries))
        return answer(body + source, "View games", "main.games_page", memory)

    if len(found) >= 2 and (words & {"compare", "comparison", "versus", "vs", "against", "better", "ahead", "behind"}
                            or ("which" in words and words & {"wins", "higher", "more", "record"})):
        ranked = standings()
        by_id = {t["id"]: t for conference in ranked.values() for t in conference}
        if not all(t["id"] in by_id for t in found[:2]):
            return answer("Team records are unavailable right now.", "Teams", "main.teams_page", memory)
        lines = []
        for team in found[:2]:
            record = by_id[team["id"]]
            lines.append(f"{record['name']}: {record['wins']}-{record['losses']}, point diff {record['point_diff']:+}")
        first, second = (by_id[team["id"]] for team in found[:2])
        if "wins" in words and "more" in words:
            leader = first if first["wins"] > second["wins"] else second if second["wins"] > first["wins"] else None
            lines.append(f"Most wins: {leader['name']}." if leader else "Equal wins.")
        totals = [record["wins"] + record["losses"] for record in (first, second)]
        if all(totals):
            a, b = first["wins"] / totals[0], second["wins"] / totals[1]
            leader = first if a > b else second if b > a else None
            lines.append(f"Higher win percentage: {leader['name']}." if leader else "Equal win percentages.")
        return standings_answer("Team comparison:\n" + "\n".join(lines), memory)

    if found and words & {"record", "rank", "ranking", "position", "standings", "standing", "wins", "losses"}:
        ranked = standings()
        for conference, entries in ranked.items():
            for position, entry in enumerate(entries, 1):
                if entry["id"] == found[0]["id"]:
                    return standings_answer(
                        f"{entry['name']} are #{position} in the {conference} with a "
                        f"{entry['wins']}-{entry['losses']} record and {entry['point_diff']:+} point differential.",
                        memory
                    )
        return answer("That team's record is unavailable right now.", "Teams", "main.teams_page", memory)

    if found and words & {"game", "games", "score", "scores", "fixture", "fixtures", "play", "playing", "result", "results", "next", "last"}:
        today = datetime.now(ZoneInfo("Africa/Johannesburg")).date()
        if words & {"last", "previous", "result", "results"}:
            games = saved_or_empty(get_saved_season_games)
            if not games:
                games = public_games((today - timedelta(days=7)).isoformat(), today.isoformat())
            heading = "Last result"
        else:
            games = games_for(today.isoformat(), (today + timedelta(days=7)).isoformat())
            heading = "Upcoming games"
        games = [g for g in games if any(same_team(g.get(side) or {}, found[0])
                 for side in ("home_team", "visitor_team"))]
        if heading == "Last result":
            games = sorted((g for g in games if g.get("status_state") == "final"),
                           key=lambda g: g.get("date", ""), reverse=True)[:1]
        elif "live" in words:
            games = [g for g in games if g.get("status_state") == "in_progress"]
            heading = "Live games"
        else:
            games = sorted((g for g in games if g.get("status_state") in {"scheduled", "in_progress"}),
                           key=lambda g: g.get("datetime") or g.get("date", ""))[:3]
        if not games:
            return answer(f"No matching games found for {found[0]['full_name']}.", "View games", "main.games_page", memory)
        return answer(heading + ":\n" + "\n".join(format_game(g) for g in games),
                      "View games", "main.games_page", memory)

    conference = "West" if words & {"west", "western"} else "East" if words & {"east", "eastern"} else None
    if words & {"standings", "standing", "conference", "leader", "leaders", "leads"} or (
        conference and context.get("conference") in {"East", "West"}
    ):
        conference = conference or context.get("conference") or "East"
        entries = standings().get(conference, [])
        if not entries:
            return answer("Standings aren't available yet.", "Teams", "main.teams_page")
        limit_match = re.search(r"\btop\s+(\d+)\b", text)
        limit = max(1, min(10, int(limit_match.group(1)))) if limit_match else 3
        lines = [f"{i}. {t['name']} — {t['wins']}-{t['losses']}" for i, t in enumerate(entries[:limit], 1)]
        return standings_answer(f"{conference} standings:\n" + "\n".join(lines), {"conference": conference})

    if found:
        team = found[0]
        if isinstance(team["id"], str):
            return answer(f"{team['full_name']} are in the {team.get('conference', '')}ern Conference.",
                          "View teams", "main.teams_page", memory)
        return answer(f"{team['full_name']} are in the {team.get('conference', '')}ern Conference, "
                      f"{team.get('division', '')} Division. Ask for their record or next game.",
                      "View team", "main.team_profile", memory, team_id=team["id"])

    if words & {"game", "games", "scores", "score", "live", "today", "fixtures", "upcoming", "tomorrow", "yesterday"}:
        today = datetime.now(ZoneInfo("Africa/Johannesburg")).date()
        if words & {"upcoming", "fixtures"} and "live" not in words:
            games = games_for(today.isoformat(), (today + timedelta(days=7)).isoformat())
            games = [g for g in games if g.get("status_state") == "scheduled"]
            heading = "Upcoming games"
        else:
            day = today + timedelta(days=1 if "tomorrow" in words else -1 if "yesterday" in words else 0)
            games = games_for(day.isoformat())
            heading = f"Games for {day.strftime('%d %b')} (SAST)"
        if "live" in words:
            games = [g for g in games if g.get("status_state") == "in_progress"]
            heading = "Live games"
        if not games:
            return answer("No live games right now." if "live" in words else "No games found for that period.",
                          "View games", "main.games_page")
        return answer(heading + ":\n" + "\n".join(format_game(g) for g in games[:8]), "View games", "main.games_page")

    if context.get("espn_player_id") and words & {"he", "his", "him", "their", "height", "position", "team", "tall"}:
        details = public_player_details(context["espn_player_id"])
        lines = [details.get("displayName") or context.get("player_name", "Player")]
        for label, key in (("Height", "displayHeight"), ("Weight", "displayWeight"), ("Age", "age")):
            if details.get(key):
                lines.append(f"{label}: {details[key]}")
        position = details.get("position") or {}
        if position.get("displayName"):
            lines.append(f"Position: {position['displayName']}")
        return answer("\n".join(lines), memory=context)

    if context.get("player_id") and words & {"he", "his", "him", "their", "height", "position", "team", "weight", "age"}:
        player = get_player(context["player_id"])
        return player_answer(player, answer)

    attribute_match = re.match(
        r"^(?:what is|what's)\s+(.+?)(?:'s|’s)\s+(?:height|weight|position|age|team)[?.!]*$", text
    )
    match = attribute_match or re.match(
        r"^(?:find|search(?: for)?|look up|player|who is|tell me about|stats for|"
        r"how tall is|what position is|what team is)\s+(.+?)[?.!]*$", text
    )
    if match:
        name = match.group(1).strip(" ?.!:")
        if text.startswith("what team is "):
            name = re.sub(r"\s+on$", "", name)
        if name:
            try:
                players = get_players(search=name).get("data", [])[:3]
            except Exception:
                public = public_players(name)
                if not public:
                    return answer(f"No NBA players found for {name}.", "Search players", "main.players_page", search=name)
                result = answer("\n".join(f"{p['name']} · {p['team']}" for p in public))
                result["link"] = {"label": "ESPN player profile", "url": public[0]["url"]}
                result["context"] = {"player_name": public[0]["name"],
                                     "espn_player_id": public[0]["id"]} if len(public) == 1 else {}
                return result
            if not players:
                return answer(f"No players found for {name}.", "Search players", "main.players_page", search=name)
            if len(players) == 1:
                return player_answer(players[0], answer)
            names = [f"{p.get('first_name', '')} {p.get('last_name', '')}" for p in players]
            return answer("Matching players:\n" + "\n".join(names), "Search players", "main.players_page", search=name)

    return answer("I can compare teams, check records, show games and standings, or find players. "
                  "Try “Lakers next game” or “Find LeBron James”.")


def format_game(game):
    away = (game.get("visitor_team") or {}).get("abbreviation", "?")
    home = (game.get("home_team") or {}).get("abbreviation", "?")
    if game.get("status_state") in {"in_progress", "final"}:
        return f"{away} {game.get('visitor_team_score', 0)} – {game.get('home_team_score', 0)} {home}"
    return f"{away} at {home} · {game.get('local_date') or game.get('date', '')} {game.get('local_time') or 'Time TBD'}"


def player_answer(player, answer):
    name = f"{player.get('first_name', '')} {player.get('last_name', '')}".strip()
    team = (player.get("team") or {}).get("full_name") or "Team unavailable"
    details = [name, team]
    for label, key in (("Position", "position"), ("Height", "height"),
                       ("Weight", "weight"), ("Age", "age"), ("College", "college"), ("Country", "country")):
        if player.get(key):
            details.append(f"{label}: {player[key]}")
    return answer("\n".join(details), "View player", "main.player_profile",
                  {"player_id": player["id"], "player_name": name}, player_id=player["id"])


@chat.post("/chat")
def chat_message():
    payload = request.get_json(silent=True)
    message = payload.get("message") if isinstance(payload, dict) else None
    if not isinstance(message, str) or not message.strip() or len(message) > 300:
        return jsonify({"text": "Enter a message up to 300 characters.", "link": None}), 400
    try:
        context = payload.get("context")
        context = context if isinstance(context, dict) else {}
        ai_context = {key: context[key] for key in ("team_names", "player_name", "conference") if key in context}
        direct = reply_to(message, context)
        if not direct["text"].startswith("I can compare"):
            if re.search(r"\b(analyze|analyse|analysis|explain|why)\b", message, re.I) and (
                "Team comparison:" in direct["text"] or "point differential" in direct["text"]
            ):
                commentary = explain(message, direct["text"])
                if commentary:
                    direct["text"] += "\n\nAI analysis: " + commentary
                    direct["mode"] = "ai"
                    return jsonify(direct)
            direct["mode"] = "data"
            return jsonify(direct)
        data_words = set(re.findall(r"[a-z]+", message.lower())) & {
            "score", "scores", "live", "today", "tomorrow", "standings", "record",
            "rank", "game", "games", "next", "last", "compare", "stats", "find",
            "points", "rebounds", "assists", "average", "averages", "height", "weight",
            "age", "roster", "wins", "losses", "position",
        }
        if not data_words and re.match(r"^(explain|what is|what are|what does|how does)\b", message.strip(), re.I):
            explanation = explain(message)
            if explanation:
                return jsonify({"text": explanation, "link": None, "context": context, "mode": "ai"})
        interpreted = interpret(message, ai_context)
        followup = bool(context and set(re.findall(r"[a-z]+", message.lower())) &
                        {"he", "his", "him", "their", "they", "them"})
        if followup:
            result = direct
            result["mode"] = "data"
        elif interpreted and interpreted["query"]:
            result = reply_to(interpreted["query"], context)
            if result["text"].startswith("I can compare"):
                result = reply_to(message, context)
            result["mode"] = "ai"
        elif interpreted and interpreted["explanation"] and not data_words:
            result = {"text": interpreted["explanation"], "link": None, "context": context, "mode": "ai"}
        else:
            result = reply_to(message, context)
            result["mode"] = "data"
        return jsonify(result)
    except Exception:
        return jsonify({"text": "NBA data is temporarily unavailable. Please try again later.", "link": None}), 503
