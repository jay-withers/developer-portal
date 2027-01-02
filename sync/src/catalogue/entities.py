"""Turns repositories into Port entities."""

import re
import tomllib
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from catalogue.github import Repository
from catalogue.standard import Result

CLOUDS = {"azure": "Azure", "gcp": "Google Cloud", "aws": "AWS", "cloudflare": "Cloudflare"}

# Repository -> which files name it, and how. {o} is the owner.
PINS = {
    "workflows": (r"\.github/workflows/[^/]+\.ya?ml", r"uses:\s*{o}/workflows/"),
    "appkit": (r"(.+/)?pyproject\.toml", r"github\.com/{o}/appkit[\"'.@]"),
    "dev-containers": (r"(.+/)?(Dockerfile[^/]*|[^/]+\.(tf|tfvars))", r"{o}/dev-containers/\w"),
    "renovate": (r"renovate\.json", r"github>{o}/renovate\b"),
}


@dataclass(frozen=True)
class Estate:
    """The hand-kept file: what GitHub can't say."""

    live: dict[str, str]
    depends_on: dict[str, list[str]]
    parked: list[str] = field(default_factory=list)

    @classmethod
    def read(cls, path: Path) -> "Estate":
        return cls(**tomllib.loads(path.read_text()))


def cloud(topics: list[str]) -> str | None:
    return next((name for topic, name in CLOUDS.items() if topic in topics), None)


def pins(owner: str, clone: Path) -> set[str]:
    found = set()
    for path in clone.rglob("*"):
        name = path.relative_to(clone).as_posix()
        if name.startswith(".git/") or path.is_symlink() or not path.is_file():
            continue
        for repo, (files, pin) in PINS.items():
            if repo in found or not re.fullmatch(files, name):
                continue
            pattern = re.compile(pin.replace("{o}", re.escape(owner)))
            lines = path.read_text(errors="replace").splitlines()
            if any(pattern.search(line) for line in lines if not line.lstrip().startswith("#")):
                found.add(repo)
    return found


def docs_url(repo: Repository, clone: Path) -> str | None:
    if (clone / "docs").is_dir():
        return f"{repo.url}/tree/HEAD/docs"
    if (clone / "README.md").is_file():
        return f"{repo.url}/blob/HEAD/README.md"
    return None


def _bracketed(rules: list[str]) -> str:
    """Port's scorecards can search text but not a list, so mark where each name ends."""
    return " ".join(f"[{rule}]" for rule in rules) or "none"


def build(
    owner: str,
    repos: list[Repository],
    clones: Mapping[str, Path],
    estate: Estate,
    checked: Mapping[str, Result],
    now: datetime,
) -> list[dict[str, Any]]:
    names = {repo.name for repo in repos}
    entities = []
    for repo in repos:
        clone = clones[repo.name]
        standard = checked.get(repo.name)
        findings = standard.findings if standard else []
        needs = pins(owner, clone) | set(estate.depends_on.get(repo.name, []))
        entities.append(
            {
                "identifier": repo.name,
                "title": repo.name,
                "properties": {
                    "description": repo.description,
                    "cloud": cloud(repo.topics),
                    "github_url": repo.url,
                    "live_url": estate.live.get(repo.name),
                    "docs_url": docs_url(repo, clone),
                    "release": repo.release,
                    "last_pushed": repo.pushed_at,
                    "last_synced": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "open_prs": repo.open_prs,
                    "topics": repo.topics,
                    "waiting": repo.waiting,
                    "waiting_urls": repo.waiting_urls,
                    "standard_checked": standard is not None,
                    "standard_failing": _bracketed(standard.failing) if standard else None,
                    "standard_findings": findings,
                    "needs_me": repo.name not in estate.parked
                    and bool(repo.waiting or repo.open_prs or findings),
                },
                "relations": {"depends_on": sorted(needs & names - {repo.name})},
            }
        )
    return entities


def unknown_names(estate: Estate, repos: Iterable[Repository]) -> list[str]:
    used = {
        *estate.live,
        *estate.parked,
        *estate.depends_on,
        *(n for ns in estate.depends_on.values() for n in ns),
    }
    return sorted(used - {repo.name for repo in repos})
