#!/usr/bin/env python3
"""CLI entry point: ``python -m letterboxd <subcommand>``.

Subcommands (each was a standalone script in the old projects):

    diary    backdated git diary history       (was diary/build.py)
    sneak    sneak vs. German cinema release   (was sneak-preview/sneak-gap.py)
    site     static highlights page            (was diary/generate_site.py)
    tags     diary tag analysis                 (was tags/tags.py)
    graphs   contribution graph                 (was graphs/graph.py)
"""

import sys

from . import diary, graphs, sneak, site, tags

COMMANDS = {
    "diary": diary,
    "sneak": sneak,
    "site": site,
    "tags": tags,
    "graphs": graphs,
}


def usage() -> str:
    lines = ["usage: python -m letterboxd <command> [options]", "",
             "commands:"]
    width = max(len(name) for name in COMMANDS)
    for name, mod in COMMANDS.items():
        # first line of each module docstring, as the one-line description
        doc = (mod.__doc__ or "").strip().splitlines()
        desc = ""
        for line in doc:
            line = line.strip()
            if line and not line.startswith(("(", "was ", "-")):
                desc = line
                break
        lines.append(f"  {name:<{width}}  {desc}")
    lines += ["", "Run 'python -m letterboxd <command> --help' for details."]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(usage())
        return 0 if argv else 1
    command, rest = argv[0], argv[1:]
    mod = COMMANDS.get(command)
    if mod is None:
        print(f"error: unknown command '{command}'", file=sys.stderr)
        print(usage(), file=sys.stderr)
        return 1
    return mod.main(rest)


if __name__ == "__main__":
    sys.exit(main())