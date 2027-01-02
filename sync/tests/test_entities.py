from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from catalogue import entities, standard
from catalogue.github import Repository

NOW = datetime(2026, 12, 31, 6, 0, tzinfo=UTC)


def repo(name: str = "app", **over: Any) -> Repository:
    values: dict[str, Any] = {
        "name": name,
        "description": "A thing",
        "url": f"https://github.com/o/{name}",
        "pushed_at": "2026-12-30T10:00:00Z",
        "topics": ["gcp", "python"],
        "release": "v1.2.3",
        "open_prs": 2,
        "waiting": [],
        "waiting_urls": [],
        **over,
    }
    return Repository(**values)


def write(root: Path, name: str, text: str) -> None:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


@pytest.mark.parametrize(
    ("topics", "cloud"),
    [
        (["python", "gcp"], "Google Cloud"),
        (["azure"], "Azure"),
        (["aws", "lambda"], "AWS"),
        (["cloudflare", "dns"], "Cloudflare"),
        (["git"], None),
    ],
)
def test_cloud_comes_from_the_topics(topics: list[str], cloud: str | None) -> None:
    assert entities.cloud(topics) == cloud


@pytest.mark.parametrize(
    ("file", "text", "found"),
    [
        (
            ".github/workflows/ci.yml",
            "    uses: o/workflows/.github/workflows/x.yml@abc",
            "workflows",
        ),
        (
            "pyproject.toml",
            'appkit = { git = "https://github.com/o/appkit", tag = "v1" }',
            "appkit",
        ),
        ("app/Dockerfile", "FROM ghcr.io/o/dev-containers/python-app:v1", "dev-containers"),
        ("terraform/main.tf", 'image = "ghcr.io/o/dev-containers/placeholder"', "dev-containers"),
        ("renovate.json", '{"extends": ["github>o/renovate"]}', "renovate"),
    ],
)
def test_a_pin_is_a_dependency(tmp_path: Path, file: str, text: str, found: str) -> None:
    write(tmp_path, file, text)
    assert entities.pins("o", tmp_path) == {found}


def test_prose_comments_and_vendored_files_are_not_pins(tmp_path: Path) -> None:
    write(tmp_path, "README.md", "uses: o/workflows/.github/workflows/x.yml@abc")
    write(tmp_path, "Dockerfile", "# was ghcr.io/o/dev-containers/python-app")
    write(tmp_path, ".git/Dockerfile", "FROM ghcr.io/o/dev-containers/python-app")
    write(tmp_path, "pyproject.toml", 'x = "https://github.com/o/appkit-extras"')
    assert entities.pins("o", tmp_path) == set()


def test_a_link_out_of_the_clone_is_not_read(tmp_path: Path) -> None:
    write(tmp_path, "outside", "FROM ghcr.io/o/dev-containers/python-app")
    (tmp_path / "clone").mkdir()
    (tmp_path / "clone" / "Dockerfile").symlink_to(tmp_path / "outside")
    assert entities.pins("o", tmp_path / "clone") == set()


def test_docs_link_goes_to_the_folder_or_else_the_readme(tmp_path: Path) -> None:
    assert entities.docs_url(repo(), tmp_path) is None
    write(tmp_path, "README.md", "hi")
    assert entities.docs_url(repo(), tmp_path) == "https://github.com/o/app/blob/HEAD/README.md"
    write(tmp_path, "docs/a.md", "hi")
    assert entities.docs_url(repo(), tmp_path) == "https://github.com/o/app/tree/HEAD/docs"


def test_an_entity_carries_everything_the_blueprint_has(tmp_path: Path) -> None:
    write(tmp_path, "Dockerfile", "FROM ghcr.io/o/dev-containers/python-app")
    write(tmp_path, "README.md", "hi")
    estate = entities.Estate(live={"app": "https://app.example"}, depends_on={"app": ["base"]})
    waiting: dict[str, Any] = {
        "waiting": ["deploy-failed"],
        "waiting_urls": ["https://github.com/o/app/issues/7"],
    }
    repos = [repo(**waiting), repo("base"), repo("dev-containers")]
    clones = {"app": tmp_path, "base": tmp_path / "none", "dev-containers": tmp_path / "none"}
    checked = {"app": standard.Result(["files", "tf-lock"], ["no lock"])}
    assert entities.build("o", repos, clones, estate, checked, NOW)[0] == {
        "identifier": "app",
        "title": "app",
        "properties": {
            "description": "A thing",
            "cloud": "Google Cloud",
            "github_url": "https://github.com/o/app",
            "live_url": "https://app.example",
            "docs_url": "https://github.com/o/app/blob/HEAD/README.md",
            "release": "v1.2.3",
            "last_pushed": "2026-12-30T10:00:00Z",
            "last_synced": "2026-12-31T06:00:00Z",
            "open_prs": 2,
            "topics": ["gcp", "python"],
            "waiting": ["deploy-failed"],
            "waiting_urls": ["https://github.com/o/app/issues/7"],
            "standard_checked": True,
            "standard_failing": "[files] [tf-lock]",
            "standard_findings": ["no lock"],
            "needs_me": True,
        },
        "relations": {"depends_on": ["base", "dev-containers"]},
    }


def test_a_repository_never_depends_on_itself_or_one_that_is_gone(tmp_path: Path) -> None:
    write(tmp_path, "Dockerfile", "FROM ghcr.io/o/dev-containers/python-app")
    estate = entities.Estate(live={}, depends_on={"dev-containers": ["deleted"]})
    (entity,) = entities.build(
        "o", [repo("dev-containers")], {"dev-containers": tmp_path}, estate, {}, NOW
    )
    assert entity["relations"] == {"depends_on": []}


def test_names_in_the_hand_kept_file_that_no_longer_exist_are_reported() -> None:
    estate = entities.Estate(live={"gone": "https://x"}, depends_on={"app": ["old"], "past": []})
    assert entities.unknown_names(estate, [repo()]) == ["gone", "old", "past"]
    parked = entities.Estate(live={}, depends_on={}, parked=["archived"])
    assert entities.unknown_names(parked, [repo()]) == ["archived"]


def test_the_hand_kept_file_is_read(tmp_path: Path) -> None:
    text = 'parked = ["old"]\n[live]\napp = "https://x"\n[depends_on]\napp = ["base"]\n'
    write(tmp_path, "estate.toml", text)
    estate = entities.Estate.read(tmp_path / "estate.toml")
    assert estate == entities.Estate(
        live={"app": "https://x"}, depends_on={"app": ["base"]}, parked=["old"]
    )


def test_a_repository_that_meets_the_standard_is_not_one_that_was_never_checked(
    tmp_path: Path,
) -> None:
    repos, estate = [repo("good"), repo("skipped")], entities.Estate(live={}, depends_on={})
    clones = {"good": tmp_path, "skipped": tmp_path}
    good, skipped = entities.build(
        "o", repos, clones, estate, {"good": standard.Result([], [])}, NOW
    )
    assert good["properties"]["standard_checked"] is True
    assert skipped["properties"]["standard_checked"] is False
    assert good["properties"]["standard_failing"] == "none"


@pytest.mark.parametrize(
    ("over", "findings", "parked", "needs_me"),
    [
        ({}, [], [], False),
        ({"waiting": ["deploy-pending"]}, [], [], True),
        ({"open_prs": 1}, [], [], True),
        ({}, ["no lock"], [], True),
        ({"waiting": ["deploy-failed"], "open_prs": 7}, ["no lock"], ["app"], False),
    ],
)
def test_what_needs_the_owner(
    tmp_path: Path, over: dict[str, Any], findings: list[str], parked: list[str], needs_me: bool
) -> None:
    (entity,) = entities.build(
        "o",
        [repo(**{"open_prs": 0, **over})],
        {"app": tmp_path},
        entities.Estate(live={}, depends_on={}, parked=parked),
        {"app": standard.Result(["files"] if findings else [], findings)},
        NOW,
    )
    assert entity["properties"]["needs_me"] is needs_me
