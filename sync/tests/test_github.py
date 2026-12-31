import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

from catalogue import github


def node(name: str, **over: Any) -> dict[str, Any]:
    return {
        "name": name,
        "description": "A thing",
        "url": f"https://github.com/o/{name}",
        "pushedAt": "2026-12-30T10:00:00Z",
        "repositoryTopics": {"nodes": [{"topic": {"name": "gcp"}}]},
        "latestRelease": {"tagName": "v1.2.3"},
        "pullRequests": {"totalCount": 2},
        "issues": {"totalCount": 0, "nodes": []},
        **over,
    }


def answer(*nodes: dict[str, Any], more: bool = False) -> dict[str, Any]:
    repos = {"pageInfo": {"hasNextPage": more}, "nodes": list(nodes)}
    return {"data": {"repositoryOwner": {"repositories": repos}}}


def test_a_repository_is_read_from_githubs_answer() -> None:
    issue = {
        "url": "https://github.com/o/app/issues/7",
        "labels": {"nodes": [{"name": "deploy-pending"}, {"name": "help"}]},
    }
    (repo,) = github.parse(answer(node("app", issues={"totalCount": 1, "nodes": [issue]})))
    assert repo.name == "app"
    assert repo.topics == ["gcp"]
    assert repo.release == "v1.2.3"
    assert repo.open_prs == 2
    assert repo.waiting == ["deploy-pending"]
    assert repo.waiting_urls == ["https://github.com/o/app/issues/7"]


def test_missing_description_and_release_are_left_empty() -> None:
    (repo,) = github.parse(answer(node("app", description=None, latestRelease=None)))
    assert repo.description is None
    assert repo.release is None


@pytest.mark.parametrize(
    "reply",
    [
        answer(),
        answer(node("app"), more=True),
        {"errors": [{"message": "boom"}], **answer(node("app"))},
        {"data": {"repositoryOwner": None}},
    ],
    ids=["no repositories", "a second page", "a partial answer", "no such owner"],
)
def test_an_incomplete_answer_is_refused(reply: dict[str, Any]) -> None:
    # Whatever is missing would be deleted from Port.
    with pytest.raises(github.Incomplete):
        github.parse(reply)


def test_only_public_active_repositories_are_asked_for(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[list[str]] = []

    def run(args: list[str], **_: Any) -> subprocess.CompletedProcess[str]:
        seen.append(args)
        return subprocess.CompletedProcess(args, 0, stdout=json.dumps(answer(node("app"))))

    monkeypatch.setattr(subprocess, "run", run)
    assert [r.name for r in github.repositories("o")] == ["app"]
    query = " ".join(seen[0])
    assert "privacy: PUBLIC" in query
    assert "isArchived: false" in query
    assert "owner=o" in seen[0]


def test_clone_is_shallow_and_sends_no_credentials(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    seen: list[tuple[list[str], dict[str, str]]] = []
    monkeypatch.setattr(subprocess, "run", lambda args, **kw: seen.append((args, kw["env"])))
    monkeypatch.setenv("PORT_CLIENT_SECRET", "hush")
    path = github.clone("https://github.com/o/app", tmp_path / "app")
    ((args, env),) = seen
    assert path == tmp_path / "app"
    assert "--depth=1" in args
    assert "PORT_CLIENT_SECRET" not in env
    assert env["GIT_TERMINAL_PROMPT"] == "0"
