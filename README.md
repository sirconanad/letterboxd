# letterboxd

One Python package combining the five old standalone Letterboxd scripts
(`old/letterboxd/{diary,graphs,sneak-preview,tags}`), with the shared
export parsing, `.env` loading and caching deduplicated into
`letterboxd/common.py`.

All commands run from the project root and read a Letterboxd data export
(`letterboxd-*.zip` from https://letterboxd.com/settings/data/),
auto-detected next to the repo or passed via `--export` / positional path.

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
./venv/bin/python -m letterboxd tags
./venv/bin/python -m letterboxd graphs
```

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