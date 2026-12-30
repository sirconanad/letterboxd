#!/usr/bin/env python3
"""Backdated git diary history (was diary/build.py).

Builds the Letterboxd diary history from a fresh data export:

- Reads every diary entry from the export's ``diary.csv`` (watched date,
  title, year, rating, rewatch and tags) and marks ``liked`` from
  ``likes/films.csv``. No HTML scraping, no Letterboxd API.
- Incremental: only pulls entries that are not yet committed.
- Writes ``diary.json`` (a merged record of everything pulled so far) and
  one markdown file per new film under ``films/``.
- Creates one git commit per new film in chronological order, with both the
  author and committer dates set to noon (local time) on the day the film
  was watched, so GitHub's contribution graph shows it on that day.

Requires a git repo. The commit author is taken from the repo's git config
(``user.name`` / ``user.email``), falling back to a built-in default.

    python -m letterboxd diary                 # auto-detect the export
    python -m letterboxd diary --export PATH --no-commit
"""

import argparse
import json
import os
import re
import subprocess
import sys
from collections import Counter
from dataclasses import asdict
from datetime import date, datetime, time as dtime
from pathlib import Path

from .common import Entry, export_entries, find_export, safe_filename

AUTHOR_NAME = "sirconanad"
AUTHOR_EMAIL = "sirconanad@cock.li"
COMMIT_HOUR = 12     # noon local, keeps US/Pacific day aligned


def git_config_value(key: str) -> str:
    proc = subprocess.run(["git", "config", "--get", key],
                          capture_output=True, text=True)
    return proc.stdout.strip() if proc.returncode == 0 else ""


def git_identity() -> dict[str, str]:
    name = git_config_value("user.name") or AUTHOR_NAME
    email = git_config_value("user.email") or AUTHOR_EMAIL
    return {"GIT_AUTHOR_NAME": name, "GIT_AUTHOR_EMAIL": email,
            "GIT_COMMITTER_NAME": name, "GIT_COMMITTER_EMAIL": email}


def key_of(e: Entry) -> tuple[str, str]:
    return (e.when.isoformat(), safe_filename(e.title).lower())


def fetch_new_entries(export: Path, known: Counter, full: bool = False
                      ) -> list[Entry]:
    """Parse the export and keep entries not yet committed.

    ``known`` is a multiset of (date, base-title) already committed; each
    matching entry consumes one slot. Returns only the entries with nothing
    left to consume, newest first (so ``main`` can reverse them into
    chronological order for committing).
    """
    entries, _liked = export_entries(export)
    print(f"export {export.name}: {len(entries)} diary entry/entries",
          file=sys.stderr)
    uncommitted: list[Entry] = []
    for e in entries:
        key = key_of(e)
        if known.get(key, 0) > 0:
            known[key] -= 1
            continue  # already committed
        uncommitted.append(e)
    uncommitted.sort(key=lambda e: e.when, reverse=True)  # newest first
    return uncommitted


# ------------------------------------------------------------------- files


def film_body(e: Entry) -> str:
    lines = [f"# {e.title}", "", f"- **Date:** {e.when.isoformat()}"]
    if e.rating is not None:
        lines.append(f"- **Rating:** {e.rating:g}/5")
    if e.rewatch:
        lines.append("- **Rewatch:** yes")
    lines.append(f"- **Liked:** {'yes' if e.liked else 'no'}")
    if e.tags:
        lines.append(f"- **Tags:** {', '.join(e.tags)}")
    lines.append("")
    return "\n".join(lines) + "\n"


def film_doc(e: Entry, n: int) -> str:
    """Deterministic filename for entry e, with n = prior same-title count."""
    base = safe_filename(e.title)
    name = f"{base} ({n + 1})" if n else base
    return f"{e.when.isoformat()} - {name}.md"


def write_new_entries(entries: list[Entry], films_dir: Path,
                      base_counts: dict[str, int]) -> list[Path]:
    """Write files for new entries (chronological order); skip committed."""
    seen = dict(base_counts)  # continue duplicate numbering across runs
    paths: list[Path] = []
    for e in entries:
        base_lower = safe_filename(e.title).lower()
        n = seen.get(base_lower, 0)
        seen[base_lower] = n + 1
        path = films_dir / film_doc(e, n)
        path.write_text(film_body(e), encoding="utf-8")
        paths.append(path)
    return paths


# -------------------------------------------------------------------- git


def git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], capture_output=True, text=True, check=True
    ).stdout.strip()


def author_env(identity: dict[str, str], when: date) -> dict[str, str]:
    local = datetime.combine(when, dtime(COMMIT_HOUR)).astimezone()
    stamp = local.strftime("%Y-%m-%d %H:%M:%S %z")
    env = dict(os.environ, **identity)
    env["GIT_AUTHOR_DATE"] = stamp
    env["GIT_COMMITTER_DATE"] = stamp
    return env


def commit_files(identity: dict[str, str], when: date, message: str,
                 files: list[Path]):
    """Stage and commit; no-ops if nothing changed (idempotent re-runs)."""
    git("add", "--", *[str(f) for f in files])
    if subprocess.run(["git", "diff", "--cached", "--quiet"],
                      capture_output=True).returncode == 0:
        return
    env = author_env(identity, when)
    subprocess.run(["git", "commit", "-m", message],
                   env=env, check=True, capture_output=True)


def committed_state() -> tuple[Counter, dict[str, int]]:
    """Return (known_counts, base_counts) from film files in HEAD's tree.

    Uses ``-z`` so non-ASCII filenames come back raw (not quoted/escaped).
    ``known_counts`` is a multiset: a film watched twice on one day yields
    two file names that must both be counted.
    """
    proc = subprocess.run(
        ["git", "ls-tree", "-r", "--name-only", "-z", "HEAD", "--",
         "data/films/"],
        capture_output=True)
    if proc.returncode != 0:  # no HEAD yet -> nothing committed
        return Counter(), {}
    known: Counter = Counter()
    counts: dict[str, int] = {}
    for name in proc.stdout.split(b"\0"):
        if not name:
            continue
        line = name.decode("utf-8", "replace")
        if line.startswith("data/films/"):
            line = line[len("data/films/"):]
        if not line.endswith(".md"):
            continue
        m = re.match(r"^(\d{4}-\d{2}-\d{2}) - (.+)\.md$", line)
        if not m:
            continue
        base = re.sub(r" \(\d+\)$", "", m.group(2))
        base_lower = base.lower()
        known[(m.group(1), base_lower)] += 1
        counts[base_lower] = counts.get(base_lower, 0) + 1
    return known, counts


def load_diary_json(path: Path) -> list[dict]:
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except (json.JSONDecodeError, OSError):
        return []


def merge_diary(merged: list[dict], new_entries: list[Entry]):
    """Append export entries that aren't already represented in diary.json.

    A film watched twice on the same day produces two rows sharing the same
    (date, title) key; both are real viewings and both must be kept. The
    duplicate check therefore consumes a multiset (Counter) -- one slot per
    matching row, mirroring fetch_new_entries / committed_state -- rather
    than a set that would silently collapse the two into one.
    """
    merged_counts: Counter = Counter()
    for e in merged:
        merged_counts[(e.get("when"), e.get("title"))] += 1
    for e in new_entries:
        row = asdict(e)
        row["when"] = e.when.isoformat()
        key = (row["when"], row["title"])
        if merged_counts.get(key, 0) > 0:
            # An entry already in diary.json accounts for this one.
            merged_counts[key] -= 1
            continue
        merged.append(row)
    return merged


# -------------------------------------------------------------------- main


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(
        prog="letterboxd diary",
        description="Build the Letterboxd diary history: diary.json, "
                    "films/*.md and one backdated git commit per film.")
    ap.add_argument("--export", metavar="PATH",
                    help="Letterboxd data export zip (auto-detected next to "
                         "the repo); a fresh download is required for new "
                         "entries")
    ap.add_argument("--no-commit", action="store_true",
                    help="parse and write files but do not commit")
    ap.add_argument("--full", action="store_true",
                    help="ignore committed state; treat every diary entry as new")
    args = ap.parse_args(argv)

    identity = git_identity() if not args.no_commit else {}
    repo = Path.cwd()
    data_dir = repo / "data"
    films_dir = data_dir / "films"
    films_dir.mkdir(parents=True, exist_ok=True)

    export = Path(args.export) if args.export else find_export()
    if export is None or not export.exists():
        print("error: no Letterboxd data export found; download a fresh "
              "export from https://letterboxd.com/settings/data/ and place "
              "the zip in ./data/exports (or pass --export PATH)",
              file=sys.stderr)
        return 1

    known, base_counts = committed_state()
    if args.full:
        known, base_counts = Counter(), {}
    print(f"already committed: {sum(known.values())} film(s)", file=sys.stderr)

    try:
        new_entries = fetch_new_entries(export, known, full=args.full)
    except (ValueError, OSError, json.JSONDecodeError) as exc:
        print(f"error: could not read export: {exc}", file=sys.stderr)
        return 1
    if not new_entries:
        print("no new diary entries to add", file=sys.stderr)
        return 0
    new_entries.reverse()  # newest-first -> chronological for commits
    print(f"{len(new_entries)} new film(s): "
          f"{new_entries[0].when} .. {new_entries[-1].when}", file=sys.stderr)

    # Merge into diary.json (kept as a complete chronological record).
    merged = load_diary_json(data_dir / "diary.json")
    merged = merge_diary(merged, new_entries)
    (data_dir / "diary.json").write_text(
        json.dumps(merged, indent=2, default=str) + "\n", encoding="utf-8")

    film_paths = write_new_entries(new_entries, films_dir, base_counts)
    print(f"wrote {len(film_paths)} new film file(s)", file=sys.stderr)

    if args.no_commit:
        return 0

    # Root commit (only if the repo has no commits yet).
    has_head = bool(subprocess.run(
        ["git", "rev-parse", "--verify", "--quiet", "HEAD"],
        capture_output=True).returncode == 0)
    if not has_head:
        root_files = [f for f in (repo / "README.md",
                                  data_dir / "diary.json") if f.exists()]
        commit_files(identity, date.today(), "Import Letterboxd diary",
                     root_files)

    for e, path in zip(new_entries, film_paths):
        commit_files(identity, e.when, e.title, [path])
        print(f"  committed {e.when}: {e.title}", file=sys.stderr)

    print(f"done: {len(film_paths)} backdated commit(s)", file=sys.stderr)
    return 0