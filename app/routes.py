
from flask import Blueprint, render_template, request, redirect, url_for, flash
from datetime import date, timedelta

from app import db
from app.models import Favorite

from app.nba_api import (
    get_games,
    get_teams,
    get_players,
    get_espn_headshot,
    get_player,
    get_team
)


main = Blueprint("main", __name__)


@main.route("/")
def home():

    today = date.today()
    next_week = today + timedelta(days=7)

    try:
        games = get_games(
            start_date=today.isoformat(),
            end_date=next_week.isoformat()
        )

        live_games = [
            game for game in games
            if game.get("status_state") == "in_progress"
        ]

        completed_games = [
            game for game in games
            if game.get("status_state") == "final"
        ]

        upcoming_games = [
            game for game in games
            if game.get("status_state") not in ["in_progress", "final"]
        ]

        error = None

    except Exception as e:
        games = []
        live_games = []
        completed_games = []
        upcoming_games = []
        error = str(e)

    return render_template(
        "index.html",
        games=games,
        live_games=live_games,
        completed_games=completed_games,
        upcoming_games=upcoming_games,
        today=today,
        error=error
    )


@main.route("/games")
def games_page():

    today = date.today()
    next_week = today + timedelta(days=7)

    try:
        games = get_games(
            start_date=today.isoformat(),
            end_date=next_week.isoformat()
        )

        error = None

    except Exception as e:
        games = []
        error = str(e)

    return render_template(
        "games.html",
        games=games,
        today=today,
        error=error
    )


@main.route("/teams")
def teams_page():

    try:
        teams = get_teams()

        eastern_teams = [
            team for team in teams
            if team["conference"] == "East"
        ]

        western_teams = [
            team for team in teams
            if team["conference"] == "West"
        ]

        error = None

    except Exception as e:
        teams = []
        eastern_teams = []
        western_teams = []
        error = str(e)

    return render_template(
        "teams.html",
        teams=teams,
        eastern_teams=eastern_teams,
        western_teams=western_teams,
        error=error
    )


@main.route("/players")
def players_page():

    search = request.args.get("search", "").strip()
    cursor = request.args.get("cursor", "").strip()
    history = request.args.getlist("history")

    try:
        result = get_players(
            search=search,
            cursor=cursor if cursor else None
        )

        players = result["data"]
        next_cursor = result["meta"].get("next_cursor")

        if search:
            for player in players:
                player["headshot"] = get_espn_headshot(
                    player["first_name"],
                    player["last_name"]
                )
        else:
            for player in players:
                player["headshot"] = None

        error = None

    except Exception as e:
        players = []
        next_cursor = None
        error = str(e)

    previous_cursor = history[-1] if history else None
    previous_history = history[:-1] if history else []

    next_history = history + [cursor]

    return render_template(
        "players.html",
        players=players,
        search=search,
        cursor=cursor,
        next_cursor=next_cursor,
        previous_cursor=previous_cursor,
        previous_history=previous_history,
        next_history=next_history,
        error=error
    )


@main.route("/players/<int:player_id>")
def player_profile(player_id):

    try:
        player = get_player(player_id)

        player["headshot"] = get_espn_headshot(
            player["first_name"],
            player["last_name"]
        )

        error = None

    except Exception as e:
        player = None
        error = str(e)

    return render_template(
        "player_profile.html",
        player=player,
        error=error
    )


@main.route("/teams/<int:team_id>")
def team_profile(team_id):

    try:
        team = get_team(team_id)
        error = None

    except Exception as e:
        team = None
        error = str(e)

    return render_template(
        "team_profile.html",
        team=team,
        error=error
    )


# FAVORITES

@main.route("/favorites")
def favorites_page():

    favorites = Favorite.query.order_by(
        Favorite.item_name.asc()
    ).all()

    favorite_items = []

    for favorite in favorites:

        image_url = None

        if favorite.item_type == "team":

            try:
                team = get_team(favorite.item_id)

                image_url = (
                    "https://a.espncdn.com/i/teamlogos/nba/500/"
                    f"{team['abbreviation'].lower()}.png"
                )

            except Exception:
                image_url = None

        elif favorite.item_type == "player":

            try:
                player = get_player(favorite.item_id)

                image_url = get_espn_headshot(
                    player["first_name"],
                    player["last_name"]
                )

            except Exception:
                image_url = None

        favorite_items.append({
            "favorite": favorite,
            "image_url": image_url
        })

    return render_template(
        "favorites.html",
        favorite_items=favorite_items
    )


@main.route("/favorites/add", methods=["POST"])
def add_favorite():

    item_type = request.form.get("item_type")
    item_id = request.form.get("item_id", type=int)
    item_name = request.form.get("item_name", "").strip()
    next_page = request.form.get("next_page", "favorites_page")

    if item_type not in ["team", "player"] or not item_id or not item_name:
        flash("Invalid favorite details.", "error")
        return redirect(url_for("main.favorites_page"))

    existing = Favorite.query.filter_by(
        item_type=item_type,
        item_id=item_id
    ).first()

    if existing:
        flash("This item is already in your favorites.", "info")

    else:
        favorite = Favorite(
            item_type=item_type,
            item_id=item_id,
            item_name=item_name
        )

        db.session.add(favorite)
        db.session.commit()

        flash(f"{item_name} added to favorites!", "success")

    if next_page == "teams_page":
        return redirect(url_for("main.teams_page"))

    if next_page == "players_page":
        return redirect(url_for("main.players_page"))

    return redirect(url_for("main.favorites_page"))


@main.route("/favorites/remove/<int:favorite_id>", methods=["POST"])
def remove_favorite(favorite_id):

    favorite = db.session.get(Favorite, favorite_id)

    if favorite:
        db.session.delete(favorite)
        db.session.commit()

        flash(
            f"{favorite.item_name} removed from favorites.",
            "success"
        )

    return redirect(url_for("main.favorites_page"))
