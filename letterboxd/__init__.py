"""letterboxd — combined Letterboxd tooling.

One CLI that merges the former standalone projects:

- ``diary``   (was ``diary/build.py``)         backdated git history
- ``sneak``  (was ``sneak-preview/sneak-gap.py``) sneak vs. cinema release
- ``site``   (was ``diary/generate_site.py``)   static highlights page
- ``tags``   (was ``tags/tags.py``)             diary tag analysis
- ``graphs`` (was ``graphs/graph.py``)          contribution graph

All data comes from official Letterboxd data exports
(``letterboxd-*.zip`` from https://letterboxd.com/settings/data/);
the only external API is TMDB (German release dates, key via ``.env``).
"""

__version__ = "1.0.0"