"""What GitHub says about each repository."""

import json
import os
import shutil
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

# The labels jay-withers/workflows puts on the issues it opens.
WAITING_LABELS = ["terraform-pending", "deploy-pending", "deploy-failed", "build-failed", "drift"]
ATTEMPTS = 3

# Public only: everything read here is sent to Port.
QUERY = """
query($owner: String!) {
  repositoryOwner(login: $owner) {
    repositories(
      first: 100, ownerAffiliations: OWNER, privacy: PUBLIC, isArchived: false,
      orderBy: {field: NAME, direction: ASC}
    ) {
      pageInfo { hasNextPage }
      nodes {
        name
        description
        url
        pushedAt
        repositoryTopics(first: 20) { nodes { topic { name } } }
        latestRelease { tagName }
        pullRequests(states: OPEN) { totalCount }
        issues(states: OPEN, first: 20, labels: LABELS) {
          nodes { url labels(first: 20) { nodes { name } } }
        }
      }
    }
  }
}
""".replace("LABELS", json.dumps(WAITING_LABELS))


class Incomplete(Exception):
    """GitHub didn't list every repository."""


@dataclass(frozen=True)
class Repository:
    name: str
    description: str | None
    url: str
    pushed_at: str
    topics: list[str]
    release: str | None
    open_prs: int
    waiting: list[str]
    waiting_urls: list[str]


def _environment() -> dict[str, str]:
    """This process's environment without Port's credentials, for the commands it starts."""
    return {k: v for k, v in os.environ.items() if not k.startswith("PORT_")}


def parse(answer: dict[str, Any]) -> list[Repository]:
    # A repository left out of the answer would be deleted from Port.
    if answer.get("errors"):
        raise Incomplete(f"GitHub answered with errors: {answer['errors']}")
    owner = answer["data"]["repositoryOwner"]
    if owner is None or not owner["repositories"]["nodes"]:
        raise Incomplete("GitHub listed no repositories")
    if owner["repositories"]["pageInfo"]["hasNextPage"]:
        raise Incomplete("There are more than 100 repositories, and only the first page was read")
    return [_repository(node) for node in owner["repositories"]["nodes"]]


def _repository(node: dict[str, Any]) -> Repository:
    issues = node["issues"]["nodes"]
    labels = {label["name"] for issue in issues for label in issue["labels"]["nodes"]}
    return Repository(
        name=node["name"],
        description=node["description"],
        url=node["url"],
        pushed_at=node["pushedAt"],
        topics=[n["topic"]["name"] for n in node["repositoryTopics"]["nodes"]],
        release=(node["latestRelease"] or {}).get("tagName"),
        open_prs=node["pullRequests"]["totalCount"],
        waiting=[label for label in WAITING_LABELS if label in labels],
        waiting_urls=[issue["url"] for issue in issues],
    )


def _run(args: list[str], timeout: int, **env: str) -> str:
    attempt = 1
    while True:
        try:
            result = subprocess.run(  # noqa: S603
                args,
                env={**_environment(), **env},
                check=True,
                text=True,
                stdout=subprocess.PIPE,
                timeout=timeout,
            )
            return result.stdout
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
            if attempt == ATTEMPTS:
                raise
        time.sleep(5 * attempt)
        attempt += 1


def repositories(owner: str) -> list[Repository]:
    answer = _run(["gh", "api", "graphql", "-f", f"query={QUERY}", "-f", f"owner={owner}"], 60)
    return parse(json.loads(answer))


def clone(url: str, path: Path) -> Path:
    # A failed clone removes its own folder, but one stopped by the timeout can't.
    shutil.rmtree(path, ignore_errors=True)
    _run(
        ["git", "clone", "--quiet", "--depth=1", "--", url, str(path)], 60, GIT_TERMINAL_PROMPT="0"
    )
    return path
