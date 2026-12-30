#!/usr/bin/env python3
"""Shared helpers: export detection, diary CSV parsing, .env and caching.

Every subcommand reads the same input -- a Letterboxd data export zip --
so the export plumbing lives here once instead of in five copies.
"""

import csv
import io
import os
import re
import zipfile
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path


# ------------------------------------------------------------------ export


@dataclass
class Entry:
    when: date
    title: str
    rating: float | None
    rewatch: bool
    liked: bool = False
    tags: list[str] = field(default_factory=list)
    year: int | None = None


def find_export() -> Path | None:
    """Locate the newest Letterboxd backup zip.

    Default location: ``./data/exports/``. Falls back to the legacy
    locations (repo root and its parent) for old setups.
    """
    hits = []
    for d in (Path.cwd() / "data" / "exports", Path.cwd(), Path.cwd().parent):
        hits.extend(d.glob("letterboxd-*.zip"))
    return max(hits, key=lambda p: p.stat().st_mtime) if hits else None


def read_export(path: Path) -> dict[str, list[dict]]:
    """Read the export's diary and likes CSVs into lists of row dicts."""
    if not zipfile.is_zipfile(path):
        raise ValueError(f"{path} is not a Letterboxd export zip")
    with zipfile.ZipFile(path) as zf:
        def rows(name: str) -> list[dict]:
            try:
                raw = zf.read(name).decode("utf-8", "replace")
            except KeyError:
                return []
            return list(csv.DictReader(io.StringIO(raw)))

        return {"diary": rows("diary.csv"), "likes": rows("likes/films.csv")}


def diary_rows(path: Path) -> list[dict]:
    """Just the diary.csv rows (tags/graphs don't need the likes CSV)."""
    return read_export(path)["diary"]


def liked_keys(like_rows: list[dict]) -> set[tuple[str, str]]:
    """Set of (name, year) the member has liked, from likes/films.csv."""
    out = set()
    for r in like_rows:
        name = (r.get("Name") or "").strip()
        year = (r.get("Year") or "").strip()
        if name and year:
            out.add((name, year))
    return out


def parse_entry(r: dict) -> Entry | None:
    """Parse one diary.csv row into an Entry (None if unusable)."""
    when = (r.get("Watched Date") or "").strip()
    title = (r.get("Name") or "").strip()
    if not when or not title:
        return None
    try:
        when_date = date.fromisoformat(when)
    except ValueError:
        return None
    rating = (r.get("Rating") or "").strip()
    rewatch = (r.get("Rewatch") or "").strip().lower() == "yes"
    year = None
    try:
        year = int((r.get("Year") or "").strip())
    except ValueError:
        pass
    tags = [t.strip() for t in (r.get("Tags") or "").split(",") if t.strip()]
    return Entry(when=when_date, title=title,
                 rating=float(rating) / 2 if rating else None,
                 rewatch=rewatch, tags=tags, year=year)


def export_entries(path: Path) -> tuple[list[Entry], set[tuple[str, str]]]:
    """Parse the export into (chronological entries, liked name/year set)."""
    data = read_export(path)
    liked = liked_keys(data["likes"])
    entries = []
    for r in data["diary"]:
        e = parse_entry(r)
        if e is None:
            continue
        if (e.title, str(e.year or "")) in liked:
            e.liked = True
        entries.append(e)
    entries.sort(key=lambda e: e.when)
    return entries, liked


# ------------------------------------------------------------------- files


def safe_filename(title: str) -> str:
    name = re.sub(r'[/\\:*?"<>|]', "-", title)
    name = re.sub(r"\s+", " ", name).strip().strip(".")
    return name or "untitled"


# ------------------------------------------------------------------ config


def load_dotenv(paths=()) -> None:
    """Load KEY=VALUE pairs from .env files without overriding existing vars."""
    if not paths:
        paths = (Path.cwd() / ".env", Path.cwd().parent / ".env")
    for path in paths:
        if not path.exists():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            os.environ.setdefault(key.strip(), value.strip().strip('"'))


# ------------------------------------------------------------------ cache


def load_cache(path: Path) -> dict:
    if path.exists():
        try:
            import json
            return json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            pass
    return {}


def save_cache(path: Path, cache: dict) -> None:
    import json
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(cache, indent=2, ensure_ascii=False) + "\n",
                   encoding="utf-8")
    tmp.replace(path)