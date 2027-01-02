import json
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

import catalogue.__main__ as main
from catalogue import github, port, standard
from catalogue.github import Repository

REPO = Repository(
    "app", None, "https://github.com/o/app", "2026-12-30T10:00:00Z", [], None, 0, [], []
)


class FakePort:
    calls: list[tuple[str, Any]]

    def __init__(self, client_id: str, secret: str) -> None:
        FakePort.calls = [("signin", (client_id, secret))]

    def upsert(self, blueprint: str, entities: list[dict[str, Any]]) -> None:
        FakePort.calls.append(("upsert", [e["identifier"] for e in entities]))

    def remove_others(self, blueprint: str, keep: set[str]) -> list[str]:
        FakePort.calls.append(("remove", keep))
        return ["old"]


@pytest.fixture(autouse=True)
def estate(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    file = tmp_path / "estate.toml"
    file.write_text("[live]\n[depends_on]\n")
    monkeypatch.setattr(main, "ESTATE", file)
    monkeypatch.setattr(github, "repositories", lambda owner: [REPO])
    monkeypatch.setattr(github, "clone", lambda url, path: path)
    monkeypatch.setattr(standard, "check", lambda folder: {})
    monkeypatch.setattr(port, "Client", FakePort)
    monkeypatch.setenv("PORT_CLIENT_ID", "id")
    monkeypatch.setenv("PORT_CLIENT_SECRET", "secret")
    return file


def test_entities_are_written_before_old_ones_are_removed() -> None:
    assert main.main([]) == 0
    assert [name for name, _ in FakePort.calls] == ["signin", "upsert", "remove"]
    assert FakePort.calls[-1] == ("remove", {"app"})


def test_a_dry_run_prints_and_never_signs_in(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("PORT_CLIENT_ID")
    FakePort.calls = []
    assert main.main(["--dry-run"]) == 0
    assert [e["identifier"] for e in json.loads(capsys.readouterr().out)] == ["app"]
    assert FakePort.calls == []


def test_missing_credentials_are_named(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("PORT_CLIENT_SECRET", "")
    assert main.main([]) == 1
    assert "PORT_CLIENT_SECRET" in capsys.readouterr().err


def test_a_stale_name_fails_the_run_after_the_catalogue_is_updated(
    estate: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    estate.write_text('[live]\ngone = "https://x"\n[depends_on]\n')
    assert main.main([]) == 1
    assert FakePort.calls[-1] == ("remove", {"app"})
    assert "gone" in capsys.readouterr().err


def test_old_entries_go_even_when_port_refuses_a_new_one(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def refuse(self: FakePort, blueprint: str, entities: list[dict[str, Any]]) -> None:
        raise port.PortError("app: bad url")

    monkeypatch.setattr(FakePort, "upsert", refuse)
    assert main.main([]) == 1
    assert FakePort.calls[-1] == ("remove", {"app"})
    assert "app: bad url" in capsys.readouterr().err


def test_the_catalogue_is_updated_even_when_the_standard_check_fails(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def fail(folder: Path) -> None:
        raise standard.CheckFailed("the standard check broke")

    monkeypatch.setattr(standard, "check", fail)
    assert main.main([]) == 1
    assert [name for name, _ in FakePort.calls] == ["signin", "upsert", "remove"]
    assert "the standard check broke" in capsys.readouterr().err


def test_a_failed_standard_check_shows_as_needing_me_on_the_portal_alone(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def fail(folder: Path) -> None:
        raise standard.CheckFailed("the standard check broke")

    portal = replace(REPO, name="developer-portal")
    monkeypatch.setattr(github, "repositories", lambda owner: [REPO, portal])
    monkeypatch.setattr(standard, "check", fail)
    assert main.main(["--dry-run"]) == 1
    app, own = (e["properties"] for e in json.loads(capsys.readouterr().out))
    assert (app["needs_me"], app["standard_findings"]) == (False, [])
    assert (own["needs_me"], own["standard_findings"]) == (True, [main.NOT_CHECKED])


def test_a_rule_the_scorecard_does_not_have_fails_the_run_after_the_update(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    found = {"app": standard.Result(["brand-new"], ["something"])}
    monkeypatch.setattr(standard, "check", lambda folder: found)
    assert main.main([]) == 1
    assert FakePort.calls[-1] == ("remove", {"app"})
    assert "brand-new" in capsys.readouterr().err
