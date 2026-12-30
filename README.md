# letterboxd

One Python package combining the five old standalone Letterboxd scripts
(`old/letterboxd/{diary,graphs,sneak-preview,tags}`), with the shared
export parsing, `.env` loading and caching deduplicated into
`letterboxd/common.py`.

All commands run from the project root and read a Letterboxd data export
(`letterboxd-*.zip` from https://letterboxd.com/settings/data/). The
default location is `./data/exports/` (newest zip wins); `--export PATH`
or a positional path overrides it.

Default directories (per the `data/` layout):

| Path | Used by |
|---|---|
| `data/exports/` | export zips (default input location) |
| `data/diary.json` | `diary` output, `site` input |
| `data/films/` | `diary` film markdown files |
| `data/sneak/sneak-gap.csv` / `.md` | `sneak` results, `site` input |
| `data/sneak/sneak-cache.json` | `sneak` TMDB cache |
| `data/site/index.html` | `site` output |

| Command | Replaces | What it does |
|---|---|---|
| `diary` | `diary/build.py` | `diary.json` + `films/*.md` + one backdated git commit per film |
| `sneak` | `sneak-preview/sneak-gap.py` | sneak/OV-sneak vs. German cinema release (TMDB, cached) |
| `site` | `diary/generate_site.py` | self-contained `site/index.html` highlights page |
| `tags` | `tags/tags.py` | tag rankings, monthly trends, co-occurrence |
| `graphs` | `graphs/graph.py` | GitHub-style contribution graph (terminal + SVG) |

```
./venv/bin/python -m letterboxd diary
./venv/bin/python -m letterboxd sneak
./venv/bin/python -m letterboxd site
./venv/bin/python -m letterboxd site --publish
./venv/bin/python -m letterboxd tags
./venv/bin/python -m letterboxd graphs
```

The `diary` command authors commits with the repo's configured git
identity (`git config user.name` / `user.email`), falling back to a
built-in default if none is set.

`site --publish` regenerates the page and then publishes it to the
`sirconanad.github.io` GitHub Pages repo: it keeps a clone in
`.site-publish/` (gitignored), syncs it with the remote, replaces
`index.html`, and commits + pushes as `sirconanad <sirconanad@cock.li>`
using the repo's `.ssh/github-deepseek` key. Re-running is idempotent —
an unchanged page is not pushed twice.

`python -m letterboxd help` lists commands; every subcommand takes `--help`.

## Layout

```
letterboxd/
├── __init__.py    package docstring
├── __main__.py    CLI dispatcher (subcommand -> module)
├── common.py      shared: find_export, CSV parsing, Entry, dotenv, cache
├── diary.py       backdated git history
├── graphs.py      contribution graph (also used by `site`)
├── sneak.py       sneak-vs-release analysis
├── site.py        static highlights page (uses graphs.build_levels/render_svg)
└── tags.py        tag analysis
```

TMDB key for `sneak`/`site` posters: `TMDB_API_KEY` in `.env`, the
environment, or `--api-key`.

`sneak` details: `--csv` defaults to `data/sneak/sneak-gap.csv`. Search
prefers exact title matches over year-matched fuzzy hits (the diary year
often differs from the TMDB release year). Only successful lookups are
cached, so wrong/stale matches self-heal on the next run. When no German
theatrical release is found and stdin is a terminal, you're asked for the
release date (`YYYY-MM-DD` or `DD.MM.YYYY`) or a TMDB movie ID — useful
when TMDB lacks a DE entry or the Letterboxd title differs from the TMDB
title (e.g. `Heel` logged under the US title of `Good Boy`).