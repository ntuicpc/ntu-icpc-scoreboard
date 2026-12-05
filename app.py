from flask import Flask, abort, render_template_string, request
import argparse
import json
import re
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo


PROJECT_DIR = Path(__file__).resolve().parent
ARCHIVE_NAME_PATTERN = re.compile(r"^(\d{4})(\d{2})(\d{2})$")
YEAR_PATTERN = re.compile(r"^\d{4}$")
HOMEWORK_DIR = PROJECT_DIR / "homework"
HOMEWORK_TIMEZONE = ZoneInfo("Asia/Taipei")
HOMEWORK_DEADLINE_FORMAT = "%Y/%m/%d %H:%M:%S"

app = Flask(__name__)

with (PROJECT_DIR / "template" / "home.html").open("r", encoding="utf-8") as f:
    home_html = f.read()
with (PROJECT_DIR / "template" / "live-unavailable.html").open(
    "r", encoding="utf-8"
) as f:
    live_unavailable_html = f.read()
with (PROJECT_DIR / "template" / "scoreboard.html").open("r", encoding="utf-8") as f:
    scoreboard_html = f.read()
with (PROJECT_DIR / "template" / "upsolve-scoreboard.html").open("r", encoding="utf-8") as f:
    upsolve_scoreboard_html = f.read()
with (PROJECT_DIR / "template" / "year.html").open("r", encoding="utf-8") as f:
    year_html = f.read()


def format_contest_type(contest_type):
    normalized = str(contest_type or "").strip().lower()
    if normalized == "codeforces":
        return "Codeforces"
    if normalized == "domjudge":
        return "DOMjudge"
    if normalized == "qoj":
        return "QOJ"
    return "Unknown"


def get_dirt_attempts(team):
    solved_statuses = {"accepted", "first-solve"}
    solved_results = [
        result
        for result in team["problems"].values()
        if result.get("status") in solved_statuses
    ]
    correct_attempts = len(solved_results)
    wrong_attempts = sum(
        result.get("wrong_attempts", 0) for result in solved_results
    )
    return wrong_attempts, correct_attempts


def add_dirt_percent(teams):
    for team in teams:
        wrong_attempts, correct_attempts = get_dirt_attempts(team)
        total_attempts = correct_attempts + wrong_attempts
        team["dirt"] = (
            int(100 * wrong_attempts / total_attempts + 0.5)
            if total_attempts
            else None
        )


def render_scoreboard(
    html,
    scoreboard_path,
    include_dirt=False,
    show_unofficial=False,
    enable_replay=False,
):
    try:
        with scoreboard_path.open("r", encoding="utf-8") as f:
            data = json.load(f)
        with (scoreboard_path.parent / "problem.json").open(
            "r", encoding="utf-8"
        ) as f:
            problem_map = json.load(f)
    except FileNotFoundError:
        abort(404)

    if include_dirt:
        add_dirt_percent(data["teams"])

    contest_url = data["contest-url"]
    if not contest_url and data.get("contest-type") == "domjudge":
        qoj_url = data.get("qoj-url")
        if isinstance(qoj_url, str):
            contest_url = qoj_url.strip()

    return render_template_string(
        html,
        problems=data["problems"],
        teams=data["teams"],
        last_update=data["update-time"],
        contest_id=data["contest-id"],
        title=data["title"],
        contest_url=contest_url,
        problem_map=problem_map,
        show_unofficial=show_unofficial,
        enable_replay=enable_replay,
    )


def validate_archive_name(archive_name):
    if archive_name in {".", ".."} or Path(archive_name).name != archive_name:
        abort(404)


def is_live_enabled():
    try:
        with (PROJECT_DIR / "live" / "status.json").open(
            "r", encoding="utf-8"
        ) as f:
            return json.load(f).get("enabled") is True
    except (FileNotFoundError, json.JSONDecodeError):
        return False


def load_archives():
    archive_dir = PROJECT_DIR / "archive"
    archives = []

    if not archive_dir.is_dir():
        return archives

    for archive_path in sorted(archive_dir.iterdir(), reverse=True):
        scoreboard_path = archive_path / "scoreboard.json"
        if not archive_path.is_dir() or not scoreboard_path.is_file():
            continue

        try:
            with scoreboard_path.open("r", encoding="utf-8") as f:
                scoreboard = json.load(f)
        except (OSError, json.JSONDecodeError):
            continue

        name_match = ARCHIVE_NAME_PATTERN.fullmatch(archive_path.name)
        archives.append(
            {
                "name": archive_path.name,
                "title": scoreboard.get("title", archive_path.name),
                "has_upsolve": (archive_path / "upsolve.json").is_file(),
                "contest_type": format_contest_type(
                    scoreboard.get("contest-type")
                ),
                "year": name_match.group(1) if name_match else None,
                "date": (
                    f"{name_match.group(2)}/{name_match.group(3)}"
                    if name_match
                    else archive_path.name
                ),
                "scoreboard": scoreboard,
            }
        )

    return archives


def load_ongoing_homeworks():
    homeworks = []

    if not HOMEWORK_DIR.is_dir():
        return homeworks

    for homework_path in sorted(HOMEWORK_DIR.glob("*.json")):
        try:
            with homework_path.open("r", encoding="utf-8") as f:
                homework = json.load(f)
        except (OSError, json.JSONDecodeError):
            continue

        if not isinstance(homework, dict) or homework.get("ended") is not False:
            continue

        scoreboards = homework.get("scoreboards", [])
        if not isinstance(scoreboards, list):
            scoreboards = []

        deadline = homework.get("deadline", "-")

        note = homework.get("note", "")
        if not isinstance(note, str):
            note = ""

        homeworks.append(
            {
                "id": homework_path.stem,
                "title": homework.get("title", homework_path.stem),
                "note": note.strip(),
                "deadline": deadline,
                "remaining": format_remaining_time(deadline),
                "scoreboards": [
                    scoreboard
                    for scoreboard in scoreboards
                    if isinstance(scoreboard, dict)
                    and scoreboard.get("title")
                    and scoreboard.get("url")
                ],
            }
        )

    homeworks.sort(key=homework_deadline_sort_key)
    return homeworks


def homework_deadline_sort_key(homework):
    try:
        deadline = datetime.strptime(
            homework["deadline"], HOMEWORK_DEADLINE_FORMAT
        )
        invalid_deadline = False
    except (KeyError, TypeError, ValueError):
        deadline = datetime.max
        invalid_deadline = True

    return invalid_deadline, deadline, homework["id"].casefold()


def format_remaining_time(deadline):
    try:
        deadline_time = datetime.strptime(
            deadline, HOMEWORK_DEADLINE_FORMAT
        ).replace(tzinfo=HOMEWORK_TIMEZONE)
    except (TypeError, ValueError):
        return "Unknown"

    remaining_seconds = int(
        (deadline_time - datetime.now(HOMEWORK_TIMEZONE)).total_seconds()
    )
    if remaining_seconds <= 0:
        return "Expired"

    days, remaining_seconds = divmod(remaining_seconds, 24 * 60 * 60)
    hours, remaining_seconds = divmod(remaining_seconds, 60 * 60)
    minutes = remaining_seconds // 60

    parts = []
    if days:
        parts.append(f"{days} day{'s' if days != 1 else ''}")
    if hours or days:
        parts.append(f"{hours} hour{'s' if hours != 1 else ''}")
    parts.append(f"{minutes} minute{'s' if minutes != 1 else ''}")
    return " ".join(parts)


@app.route("/")
def home():
    archives = load_archives()
    ongoing_homeworks = load_ongoing_homeworks()
    years = sorted(
        {archive["year"] for archive in archives if archive["year"]},
        reverse=True,
    )

    return render_template_string(
        home_html,
        archives=archives,
        years=years,
        ongoing_homeworks=ongoing_homeworks,
    )


@app.route("/year/<year>")
def year_scoreboard(year):
    if not YEAR_PATTERN.fullmatch(year):
        abort(404)

    mode = request.args.get("mode", "rank")
    if mode not in {"rank", "rating"}:
        abort(404)

    archives = [
        archive for archive in load_archives() if archive["year"] == year
    ]
    if not archives:
        abort(404)

    archives.reverse()
    teams = {}
    for archive in archives:
        for archived_team in archive["scoreboard"].get("teams", []):
            team_name = archived_team["name"]
            team = teams.setdefault(
                team_name,
                {
                    "name": team_name,
                    "ranks": {},
                    "ratings": {},
                    "first": 0,
                    "second": 0,
                    "third": 0,
                    "contests": 0,
                    "solved_sum": 0,
                    "dirt_wrong_attempts": 0,
                    "dirt_correct_attempts": 0,
                    "rating_sum": 0.0,
                    "rating_contests": 0,
                },
            )
            rank = archived_team["rank"]
            team["ranks"][archive["name"]] = rank
            team["contests"] += 1
            team["solved_sum"] += archived_team["solved"]
            wrong_attempts, correct_attempts = get_dirt_attempts(
                archived_team
            )
            team["dirt_wrong_attempts"] += wrong_attempts
            team["dirt_correct_attempts"] += correct_attempts
            if rank == 1:
                team["first"] += 1
            elif rank == 2:
                team["second"] += 1
            elif rank == 3:
                team["third"] += 1

        rating_path = (
            PROJECT_DIR / "archive" / archive["name"] / "rating.json"
        )
        try:
            with rating_path.open("r", encoding="utf-8") as f:
                rating_data = json.load(f)
        except (OSError, json.JSONDecodeError):
            continue

        for rated_team in rating_data.get("teams", []):
            team_name = rated_team.get("name")
            if team_name not in teams:
                continue
            try:
                rating = float(rated_team["rating"])
            except (KeyError, TypeError, ValueError):
                continue
            team = teams[team_name]
            team["ratings"][archive["name"]] = rating
            team["rating_sum"] += rating
            team["rating_contests"] += 1

    yearly_teams = list(teams.values())
    for team in yearly_teams:
        team["average_solved"] = round(
            team["solved_sum"] / team["contests"], 2
        )
        dirt_attempts = (
            team["dirt_wrong_attempts"] + team["dirt_correct_attempts"]
        )
        team["average_dirt"] = (
            round(100 * team["dirt_wrong_attempts"] / dirt_attempts, 2)
            if dirt_attempts
            else None
        )
        if team["rating_contests"]:
            team["average_rating"] = round(
                team["rating_sum"] / team["rating_contests"],
                2,
            )
        else:
            team["average_rating"] = None
        del team["rating_sum"]
        del team["solved_sum"]
        del team["dirt_wrong_attempts"]
        del team["dirt_correct_attempts"]

    if mode == "rating":
        yearly_teams.sort(
            key=lambda team: (
                team["average_rating"] is None,
                -(team["average_rating"] or 0),
                team["name"].casefold(),
            )
        )
    else:
        yearly_teams.sort(
            key=lambda team: (
                -team["first"],
                -team["second"],
                -team["third"],
                team["name"].casefold(),
            )
        )

    return render_template_string(
        year_html,
        year=year,
        archives=archives,
        teams=yearly_teams,
        mode=mode,
    )


@app.route("/live")
def scoreboard():
    if not is_live_enabled():
        return render_template_string(live_unavailable_html)

    scoreboard_path = PROJECT_DIR / "live" / "scoreboard.json"
    return render_scoreboard(
        scoreboard_html,
        scoreboard_path,
        include_dirt=True,
        show_unofficial=True,
    )


@app.route("/archive/<archive_name>")
def archived_scoreboard(archive_name):
    validate_archive_name(archive_name)

    scoreboard_path = (
        PROJECT_DIR / "archive" / archive_name / "scoreboard.json"
    )
    return render_scoreboard(
        scoreboard_html,
        scoreboard_path,
        include_dirt=True,
        enable_replay=True,
    )


@app.route("/upsolve/<archive_name>")
def upsolve_scoreboard(archive_name):
    validate_archive_name(archive_name)

    scoreboard_path = (
        PROJECT_DIR / "archive" / archive_name / "upsolve.json"
    )
    return render_scoreboard(upsolve_scoreboard_html, scoreboard_path)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Run the QOJ scoreboard website."
    )
    parser.add_argument(
        "port",
        type=int,
        nargs="?",
        default=5000,
        help="port to listen on (default: 5000)",
    )
    args = parser.parse_args()

    app.run(
        host="0.0.0.0",
        port=args.port,
    )
