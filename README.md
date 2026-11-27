# NTU ICPC Scoreboards

A tool for hosting live scoreboards and organizing practice contest results for the NTU ICPC Class.

## Requirements

Install the Python dependencies:

```bash
pip install -r requirements.txt
```

System dependencies:

- Chrome or Chromium
- `xvfb-run`

## Run the Server

```bash
python app.py <port>
```

The default port is `5000`.

## Teams

Team information must be stored in `teams/teams.json`. The following is an example entry:

```json
{
    "teamname": "std_abs",
    "qoj-name": "std_abs",
    "qoj-username": "std_abs",
    "codeforces-team-id": [108680],
    "codeforces-usernames": ["member1", "member2", "member3"]
}
```

The fields have the following meanings:

- `teamname`: the name used to identify and display the team.
- `qoj-name`: the team's display name on QOJ.
- `qoj-username`: the team's QOJ username.
- `codeforces-team-id`: the team's Codeforces team ID. Multiple team IDs are supported.
- `codeforces-usernames`: the Codeforces handles of the team's members, used
  to identify accepted submissions when building a Codeforces upsolve scoreboard.

Unofficial QOJ teams can be stored in `teams/unofficial.json` using the same
format, with an additional boolean `live` field. They are included in the QOJ
live scoreboard and marked with a star whose tooltip reads **Unofficial**. They
are ranked normally together with official teams. A team with `live: true` is
currently competing, so its standings are shown directly. For a team with
`live: false`, accepted solutions are replayed against the elapsed time of the
current contest, so an accepted solution is not revealed until the current
contest reaches the same elapsed minute. QOJ wrong-attempt times cannot be
reconstructed, so wrong attempts are hidden until the corresponding accepted
solution is revealed; wrong attempts on problems without an accepted solution
are not shown. Unofficial teams are removed when archiving the live scoreboard.
Ranks and first solves are recalculated using official teams only before the
archive is written. The Codeforces live scoreboard, direct archives, ratings,
yearly statistics, and upsolve scoreboards only use official teams from
`teams/teams.json`.

## Homework

Homework information is stored as JSON files in the `homework/` directory. Each file represents one homework assignment and may link to multiple scoreboards. For example, `homework/hw1.json` can contain:

```json
{
    "title": "Homework 1",
    "note": "Solve at least 5 problems in each contest.",
    "deadline": "2026/09/30 23:59:59",
    "ended": false,
    "scoreboards": [
        {
            "title": "Contest 1",
            "url": "/archive/20260901"
        },
        {
            "title": "Contest 2",
            "url": "https://example.com/scoreboard"
        }
    ]
}
```

The fields have the following meanings:

- `title`: the homework title displayed on the home page.
- `note` (optional): a short note displayed in small text below the homework title.
  Omit it or leave it empty to show no note. Line breaks (`\n`) are preserved.
- `deadline`: the deadline in `YYYY/MM/DD HH:MM:SS` format. Deadlines use the Asia/Taipei timezone (UTC+8).
- `ended`: set this to `false` to display the homework, or `true` to hide it.
- `scoreboards`: a list of scoreboards included in the homework. Each entry must
  contain a display `title` and a local or external `url`.

When at least one homework has `ended` set to `false`, the home page displays an **Ongoing Homework** section. Ongoing homework is ordered from the earliest to the latest deadline, and the remaining time is calculated whenever the home page is loaded. An expired homework remains visible as `Expired` until `ended` is set to `true`. Missing or invalid deadlines are displayed as `Unknown` and sorted after valid deadlines.

## Live Scoreboard

Two platforms are currently supported: Codeforces and QOJ. The tool downloads and filters the standings every 60 seconds, then displays the result at `/live`.

### Codeforces

```bash
python live/live.py codeforces <scoreboard_link>
```

- Contests hosted in a Codeforces group are recommended. Regular contests and gyms may not display correctly because of unofficial participation or limits on the number of teams shown in the standings.

### QOJ

```bash
python live/live.py qoj <scoreboard_link> <start_time> <id_l> <id_r>
```

- `scoreboard_link` must point to an External Standings page, such as `https://qoj.ac/results/QOJ3747`.
- `start_time` must use ISO 8601 format, such as `2026-08-12T18:25:00`. If no timezone is provided, UTC+8 is used by default. You may also specify an offset explicitly, such as `2026-08-12T18:25:00+08:00`. The QOJ live scoreboard freezes four hours after the contest starts and unfreezes after five hours.
- `id_l` and `id_r` are the first and last QOJ problem IDs for the contest. The tool assumes that all problem IDs in the contest are consecutive.

## Tools

### Stop the Live Scoreboard

After the contest ends, disable the live scoreboard with:

```bash
python tools/stop-live.py
```

### Archive a Scoreboard

```bash
python tools/archive.py codeforces <archive_id> <title> <html>
python tools/archive.py qoj <archive_id> <title> <html> <id_l> <id_r>
python tools/archive.py live <archive_id> <title>
```

- Use the `YYYYMMDD` format for `archive_id` so that yearly statistics are displayed correctly.
- When archiving Codeforces or QOJ standings, first save the standings page as an HTML file, then pass the file path through the `html` argument.
- For QOJ, `id_l` and `id_r` are the first and last problem IDs. The tool assumes that all problem IDs in the contest are consecutive.
- `title` is the title displayed on the archived scoreboard.

### Archive a DOMjudge Scoreboard

DOMjudge scoreboards are archived manually. Create `archive/<archive_id>/scoreboard.json`
with `"contest-type": "domjudge"` (see existing DOMjudge archives for the format) and
`archive/<archive_id>/problem.json`.

If the contest is also available on QOJ, you can add an optional `qoj-url` field to
`scoreboard.json`, for example `"qoj-url": "https://qoj.ac/contest/1234"`, and fill
`problem.json` with the QOJ problem IDs in the same format as QOJ archives:

```json
{
    "A": {"id": 4798, "url": "https://qoj.ac/contest/1234/problem/4798"},
    "B": {"id": 4799, "url": "https://qoj.ac/contest/1234/problem/4799"}
}
```

With `qoj-url` set, `tools/build-upsolve.py` and `tools/update-upsolve.py` treat the
archive like a QOJ archive, and the upsolve scoreboard links to the QOJ contest. The
archived scoreboard's **Contest Page** link also points to `qoj-url` when `contest-url`
is empty. Without
`qoj-url`, `problem.json` can be `{}` and no upsolve scoreboard can be built.

### Build Ratings

Creating an archive does not automatically generate its ratings. To create rating,

```bash
python tools/build-rating.py <archive_id>
```

### Build an Upsolve Scoreboard

This feature supports QOJ and Codeforces archives, and DOMjudge archives with `qoj-url` (built the same way as QOJ archives).

QOJ user profile pages cannot be downloaded easily by a crawler, so each profile must be saved manually in the `teams/` directory. The filename must be `<qoj_username>.html`, for example `std_abs.html`. This includes teams in `teams.json` that did not participate in the archived contest; they appear on the upsolve scoreboard if they solved at least one problem.

Use `tools/open-team-profiles.py` to open every team's QOJ profile in your browser. Then run the JavaScript from `tools/download-user-page.js` in the browser's developer console to download each page as an HTML file.

After saving all profile pages, run:

```bash
python tools/build-upsolve.py <archive_id>
```

For Codeforces archives, first open the contest standings and enable `show unofficial`, then save the complete page as an HTML file. The tool checks the handles listed in `codeforces-usernames` against that saved standings:

```bash
python tools/build-upsolve.py <archive_id> <scoreboard_html>
```

To open one QOJ account's submission pages for an inclusive range of problem
IDs, run:

```bash
python tools/open-team-submissions.py <qoj_username> <problem_id_l> <problem_id_r>
```

Alternatively, pass `--archive <archive_id>` instead of the ID range to open
the submission pages for every problem of an archived contest. This works for
QOJ archives and DOMjudge archives with `qoj-url`, using the IDs in the
archive's `problem.json`:

```bash
python tools/open-team-submissions.py <qoj_username> --archive <archive_id>
```

Use `--dry-run` to list the URLs without opening browser tabs, or `--delay`
to change the number of seconds between tabs.

To correct one team's result in an existing QOJ upsolve scoreboard and
recalculate the rankings, run:

```bash
python tools/update-upsolve.py <archive_id> <team_name> <problem_id>
```

Each run toggles `unsolved` to `upsolved` or `upsolved` to `unsolved`.
Quote team names that contain spaces. Problems already marked
`contest-solved` are left unchanged.
