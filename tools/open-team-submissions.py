#!/usr/bin/env python3

import argparse
import json
import time
import webbrowser
from pathlib import Path
from urllib.parse import urlencode


SUBMISSIONS_URL = "https://qoj.ac/submissions"
ARCHIVE_DIR = Path(__file__).resolve().parent.parent / "archive"


def submission_urls(username, problem_ids):
    urls = []
    for problem_id in problem_ids:
        query = urlencode({"problem_id": problem_id, "submitter": username})
        urls.append(f"{SUBMISSIONS_URL}?{query}")
    return urls


def load_json(path):
    try:
        with path.open(encoding="utf-8") as file:
            return json.load(file)
    except FileNotFoundError as error:
        raise RuntimeError(f"file not found: {path}") from error
    except json.JSONDecodeError as error:
        raise RuntimeError(f"invalid JSON in {path}: {error}") from error


def archive_problem_ids(archive_id):
    if not archive_id or Path(archive_id).name != archive_id or archive_id in {".", ".."}:
        raise RuntimeError("archive ID must be a single directory name")
    archive_path = ARCHIVE_DIR / archive_id
    if not archive_path.is_dir():
        raise RuntimeError(f"archive directory not found: {archive_path}")

    scoreboard = load_json(archive_path / "scoreboard.json")
    contest_type = scoreboard.get("contest-type")
    if contest_type == "domjudge":
        if not (scoreboard.get("qoj-url") or "").strip():
            raise RuntimeError(
                f"DOMjudge archive {archive_id} has no qoj-url, so it has no QOJ problems"
            )
    elif contest_type != "qoj":
        raise RuntimeError(
            f"archive {archive_id} is a {contest_type} contest; only QOJ archives "
            "and DOMjudge archives with qoj-url are supported"
        )

    problem_map = load_json(archive_path / "problem.json")
    problems = scoreboard.get("problems", [])
    missing = [problem for problem in problems if problem not in problem_map]
    if missing:
        raise RuntimeError(
            f"problem.json of archive {archive_id} is missing: " + ", ".join(missing)
        )
    return [int(problem_map[problem]["id"]) for problem in problems]


def main():
    parser = argparse.ArgumentParser(
        description=(
            "Open a QOJ user's submissions for a range of problem IDs, "
            "or for every problem of an archived contest."
        )
    )
    parser.add_argument("username", help="QOJ username (not the team's display name)")
    parser.add_argument("problem_id_l", type=int, nargs="?", help="first QOJ problem ID")
    parser.add_argument(
        "problem_id_r", type=int, nargs="?", help="last QOJ problem ID (inclusive)"
    )
    parser.add_argument(
        "--archive",
        metavar="ARCHIVE_ID",
        help="open the QOJ problems of this archive instead of a problem ID range",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=0.5,
        help="seconds to wait between opening tabs (default: 0.5)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="print submission URLs without opening the browser",
    )
    args = parser.parse_args()

    if not args.username.strip():
        parser.error("username cannot be empty")
    if args.delay < 0:
        parser.error("--delay cannot be negative")

    has_range = args.problem_id_l is not None or args.problem_id_r is not None
    if args.archive is not None:
        if has_range:
            parser.error("use either --archive or a problem ID range, not both")
        try:
            problem_ids = archive_problem_ids(args.archive)
        except RuntimeError as error:
            parser.error(str(error))
    else:
        if args.problem_id_l is None or args.problem_id_r is None:
            parser.error("provide problem_id_l and problem_id_r, or --archive")
        if args.problem_id_l <= 0:
            parser.error("problem_id_l must be positive")
        if args.problem_id_r < args.problem_id_l:
            parser.error("problem_id_r must be greater than or equal to problem_id_l")
        problem_ids = range(args.problem_id_l, args.problem_id_r + 1)

    urls = submission_urls(args.username.strip(), problem_ids)

    for index, url in enumerate(urls):
        print(url, flush=True)
        if not args.dry_run:
            webbrowser.open_new_tab(url)
            if index < len(urls) - 1:
                time.sleep(args.delay)

    action = "Listed" if args.dry_run else "Opened"
    print(f"{action} {len(urls)} QOJ submission pages.")


if __name__ == "__main__":
    main()
