"""Copy every public repository into Port.

uv run python -m catalogue [--dry-run]
"""

import argparse
import json
import os
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

from catalogue import entities, github, port, standard

BLUEPRINT = "estate_repository"
ESTATE = Path(__file__).parents[2] / "estate.toml"
PORTAL = "developer-portal"
NOT_CHECKED = "No repository was checked against the standard: that check failed in the last sync"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Copy every public repository into Port.")
    parser.add_argument("--dry-run", action="store_true", help="print the entities, send nothing")
    args = parser.parse_args(argv)

    names = ("PORT_CLIENT_ID", "PORT_CLIENT_SECRET")
    if not args.dry_run and (missing := [n for n in names if not os.environ.get(n)]):
        print(f"Not set: {', '.join(missing)}", file=sys.stderr)
        return 1

    problems: list[str] = []
    owner = os.environ.get("GITHUB_REPOSITORY_OWNER", "jay-withers")
    estate = entities.Estate.read(ESTATE)
    repos = github.repositories(owner)
    with tempfile.TemporaryDirectory() as folder:
        with ThreadPoolExecutor(8) as pool:
            paths = pool.map(lambda r: github.clone(r.url, Path(folder) / r.name), repos)
            clones = {r.name: path for r, path in zip(repos, paths, strict=True)}
        try:
            checked = standard.check(Path(folder))
        except standard.CheckFailed as error:
            checked = {}
            problems.append(str(error))
        built = entities.build(owner, repos, clones, estate, checked, datetime.now(UTC))
        if problems:
            for entity in built:
                if entity["identifier"] == PORTAL:
                    entity["properties"] |= {"needs_me": True, "standard_findings": [NOT_CHECKED]}

    if args.dry_run:
        print(json.dumps(built, indent=2))
    else:
        client = port.Client(*(os.environ[n] for n in names))
        try:
            client.upsert(BLUEPRINT, built)
        except port.PortError as error:
            problems.append(str(error))
        removed = client.remove_others(BLUEPRINT, {r.name for r in repos})
        print(f"Sent {len(built)} repositories. Removed: {', '.join(removed) or 'none'}")

    if unknown := entities.unknown_names(estate, repos):
        problems.append(f"No such repository, fix {ESTATE.name}: {', '.join(unknown)}")
    if rules := standard.unknown_rules(checked):
        problems.append(f"Not on the scorecard, add to {standard.RULES.name}: {', '.join(rules)}")
    for problem in problems:
        print(problem, file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
