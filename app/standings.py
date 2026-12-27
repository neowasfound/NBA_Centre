from itertools import groupby


def calculate_team_records(games, teams):

    records = {}

    for team in teams:

        records[team["id"]] = {
            "id": team["id"],
            "name": team["full_name"],
            "abbreviation": team["abbreviation"],
            "conference": team["conference"],
            "division": team["division"],
            "wins": 0,
            "losses": 0,
            "games_played": 0,
            "points_for": 0,
            "points_against": 0,
            "point_diff": 0,
            "conference_wins": 0,
            "conference_losses": 0,
            "division_wins": 0,
            "division_losses": 0,
            "conference_playoff_wins": 0,
            "conference_playoff_losses": 0,
            "opposite_conference_playoff_wins": 0,
            "opposite_conference_playoff_losses": 0,
            "head_to_head": {}
        }

    for game in games:

        home = game["home_team"]
        visitor = game["visitor_team"]

        home_id = home["id"]
        visitor_id = visitor["id"]

        home_score = game["home_team_score"]
        visitor_score = game["visitor_team_score"]

        if home_id not in records or visitor_id not in records:
            continue

        if home_score is None or visitor_score is None:
            continue

        if home_score == visitor_score:
            continue

        home_record = records[home_id]
        visitor_record = records[visitor_id]

        home_record["games_played"] += 1
        visitor_record["games_played"] += 1

        home_record["points_for"] += home_score
        home_record["points_against"] += visitor_score

        visitor_record["points_for"] += visitor_score
        visitor_record["points_against"] += home_score

        # Head-to-head records
        home_record["head_to_head"].setdefault(
            visitor_id,
            {"wins": 0, "losses": 0}
        )

        visitor_record["head_to_head"].setdefault(
            home_id,
            {"wins": 0, "losses": 0}
        )

        if home_score > visitor_score:

            home_record["wins"] += 1
            visitor_record["losses"] += 1

            home_record["head_to_head"][visitor_id]["wins"] += 1
            visitor_record["head_to_head"][home_id]["losses"] += 1

            winner_id = home_id
            loser_id = visitor_id

        else:

            visitor_record["wins"] += 1
            home_record["losses"] += 1

            visitor_record["head_to_head"][home_id]["wins"] += 1
            home_record["head_to_head"][visitor_id]["losses"] += 1

            winner_id = visitor_id
            loser_id = home_id

        # Conference record
        if home["conference"] == visitor["conference"]:

            records[winner_id]["conference_wins"] += 1
            records[loser_id]["conference_losses"] += 1

        # Division record
        if home["division"] == visitor["division"]:

            records[winner_id]["division_wins"] += 1
            records[loser_id]["division_losses"] += 1

    # Calculate record statistics
    for record in records.values():

        games_played = record["games_played"]

        if games_played > 0:
            record["win_pct"] = (
                record["wins"] / games_played
            )
        else:
            record["win_pct"] = 0

        record["point_diff"] = (
            record["points_for"] - record["points_against"]
        )

        conference_games = (
            record["conference_wins"]
            + record["conference_losses"]
        )

        if conference_games > 0:
            record["conference_win_pct"] = (
                record["conference_wins"] / conference_games
            )
        else:
            record["conference_win_pct"] = 0

        division_games = (
            record["division_wins"]
            + record["division_losses"]
        )

        if division_games > 0:
            record["division_win_pct"] = (
                record["division_wins"] / division_games
            )
        else:
            record["division_win_pct"] = 0

    return records


def get_conference_standings(records):
    # Apply the existing tie-break rules to teams with equal win percentages.
    # Stable ID ordering makes fully unresolved ties reproducible.
    mark_division_leaders(records)
    standings = {}
    for conference in ("East", "West"):
        teams = sorted(
            (team for team in records.values() if team["conference"] == conference),
            key=lambda team: (-team["win_pct"], team["id"]),
        )
        standings[conference] = [
            team
            for _, tied in groupby(teams, key=lambda team: team["win_pct"])
            for team in compare_multiple_teams(list(tied))
        ]
    return standings


def get_division_leaders(records):
    divisions = {}
    for record in records.values():
        divisions.setdefault(record["division"], []).append(record)
    leaders = {}
    for division, teams in divisions.items():
        best_pct = max(team["win_pct"] for team in teams)
        tied = [team for team in teams if team["win_pct"] == best_pct]
        ids = [team["id"] for team in tied]
        leaders[division] = max(tied, key=lambda team: (
            get_head_to_head_pct(team, ids), team["division_win_pct"],
            team["conference_win_pct"], team["point_diff"], -team["id"],
        ))
    return leaders


def mark_division_leaders(records):

    leaders = get_division_leaders(records)

    for record in records.values():

        division = record["division"]
        leader = leaders[division]

        record["is_division_leader"] = (
            record["id"] == leader["id"]
        )

    return records


def get_head_to_head_pct(team, opponent_ids):

    wins = 0
    losses = 0

    for opponent_id in opponent_ids:

        if opponent_id == team["id"]:
            continue

        matchup = team["head_to_head"].get(opponent_id)

        if matchup:
            wins += matchup["wins"]
            losses += matchup["losses"]

    games_played = wins + losses

    if games_played == 0:
        return 0

    return wins / games_played


def compare_two_teams(team_a, team_b):

    # 1. Head-to-head winning percentage
    pct_a = get_head_to_head_pct(
        team_a,
        [team_a["id"], team_b["id"]]
    )

    pct_b = get_head_to_head_pct(
        team_b,
        [team_a["id"], team_b["id"]]
    )

    if pct_a != pct_b:
        return team_a if pct_a > pct_b else team_b

    # 2. Division winner
    if team_a["is_division_leader"] != team_b["is_division_leader"]:
        return team_a if team_a["is_division_leader"] else team_b

    # 3. Division winning percentage
    if team_a["division"] == team_b["division"]:

        if team_a["division_win_pct"] != team_b["division_win_pct"]:
            return team_a if team_a["division_win_pct"] > team_b["division_win_pct"] else team_b

    # 4. Conference winning percentage
    if team_a["conference_win_pct"] != team_b["conference_win_pct"]:
        return team_a if team_a["conference_win_pct"] > team_b["conference_win_pct"] else team_b

    # 5. Own-conference postseason-eligible team record
    games_a = (
        team_a["conference_playoff_wins"]
        + team_a["conference_playoff_losses"]
    )

    games_b = (
        team_b["conference_playoff_wins"]
        + team_b["conference_playoff_losses"]
    )

    if games_a > 0 and games_b > 0:

        pct_a = team_a["conference_playoff_wins"] / games_a
        pct_b = team_b["conference_playoff_wins"] / games_b

        if pct_a != pct_b:
            return team_a if pct_a > pct_b else team_b

    # 6. Opposite-conference postseason-eligible team record
    games_a = (
        team_a["opposite_conference_playoff_wins"]
        + team_a["opposite_conference_playoff_losses"]
    )

    games_b = (
        team_b["opposite_conference_playoff_wins"]
        + team_b["opposite_conference_playoff_losses"]
    )

    if games_a > 0 and games_b > 0:

        pct_a = team_a["opposite_conference_playoff_wins"] / games_a
        pct_b = team_b["opposite_conference_playoff_wins"] / games_b

        if pct_a != pct_b:
            return team_a if pct_a > pct_b else team_b

    # 7. Point differential
    if team_a["point_diff"] != team_b["point_diff"]:
        return team_a if team_a["point_diff"] > team_b["point_diff"] else team_b

    return None


def compare_multiple_teams(tied_teams):

    def rank_group(teams):

        if len(teams) <= 1:
            return teams

        # If only two teams remain, use two-team rules.
        if len(teams) == 2:

            winner = compare_two_teams(
                teams[0],
                teams[1]
            )

            if winner is not None:
                loser = teams[1] if winner is teams[0] else teams[0]
                return [winner, loser]

            return teams

        # Check whether all remaining teams share a division.
        same_division = len({
            team["division"] for team in teams
        }) == 1

        # Head-to-head records among remaining teams.
        opponent_ids = [
            team["id"] for team in teams
        ]

        criteria = [
            lambda team: int(team["is_division_leader"]),

            lambda team: get_head_to_head_pct(
                team, opponent_ids
            ),

            lambda team: (
                team["division_win_pct"]
                if same_division else 0
            ),

            lambda team: team["conference_win_pct"],

            lambda team: (
                team["conference_playoff_wins"] /
                (
                    team["conference_playoff_wins"]
                    + team["conference_playoff_losses"]
                )
                if (
                    team["conference_playoff_wins"]
                    + team["conference_playoff_losses"]
                ) > 0 else 0
            ),

            lambda team: team["point_diff"]
        ]

        # Apply criteria in order.
        for criterion in criteria:

            groups = {}

            for team in teams:
                score = criterion(team)
                groups.setdefault(score, []).append(team)

            if len(groups) > 1:

                ranked = []

                for score in sorted(groups, reverse=True):
                    ranked.extend(
                        rank_group(groups[score])
                    )

                return ranked

        # No criterion separated the remaining teams.
        return teams

    return rank_group(tied_teams)


def calculate_postseason_records(games, records, eligible_team_ids):

    for record in records.values():

        record["conference_playoff_wins"] = 0
        record["conference_playoff_losses"] = 0
        record["opposite_conference_playoff_wins"] = 0
        record["opposite_conference_playoff_losses"] = 0

    for game in games:

        home = game["home_team"]
        visitor = game["visitor_team"]

        home_id = home["id"]
        visitor_id = visitor["id"]

        home_score = game["home_team_score"]
        visitor_score = game["visitor_team_score"]

        if home_id not in records or visitor_id not in records:
            continue

        if home_score is None or visitor_score is None:
            continue

        if home_score == visitor_score:
            continue

        # Home team against eligible visitor
        if visitor_id in eligible_team_ids:

            home_record = records[home_id]

            same_conference = (
                home["conference"] == visitor["conference"]
            )

            result = (
                "wins" if home_score > visitor_score
                else "losses"
            )

            if same_conference:
                home_record[f"conference_playoff_{result}"] += 1
            else:
                home_record[f"opposite_conference_playoff_{result}"] += 1

        # Visitor against eligible home team
        if home_id in eligible_team_ids:

            visitor_record = records[visitor_id]

            same_conference = (
                visitor["conference"] == home["conference"]
            )

            result = (
                "wins" if visitor_score > home_score
                else "losses"
            )

            if same_conference:
                visitor_record[f"conference_playoff_{result}"] += 1
            else:
                visitor_record[f"opposite_conference_playoff_{result}"] += 1

    return records


def get_postseason_eligible_teams(records):

    eligible_ids = set()

    conferences = {}

    for record in records.values():

        conference = record["conference"]

        if conference not in conferences:
            conferences[conference] = []

        conferences[conference].append(record)

    for conference_teams in conferences.values():

        conference_teams.sort(
            key=lambda team: team["win_pct"],
            reverse=True
        )

        if len(conference_teams) <= 10:

            eligible_ids.update(
                team["id"] for team in conference_teams
            )

            continue

        cutoff = conference_teams[9]["win_pct"]

        for team in conference_teams:

            if team["win_pct"] >= cutoff:
                eligible_ids.add(team["id"])

    return eligible_ids
