import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

from catalogue import standard

ANSWER = {
    "app": {
        "skipped": None,
        "findings": [
            {"rule": "tf-lock", "detail": "no lock"},
            {"rule": "files:LICENSE", "detail": "LICENSE missing"},
            {"rule": "files:README.md", "detail": "README.md missing"},
        ],
    },
    "good": {"skipped": None, "findings": []},
    "demo": {"skipped": "the exception", "findings": []},
}


def answers(monkeypatch: pytest.MonkeyPatch, code: int, stdout: str) -> list[Any]:
    seen: list[Any] = []

    def run(args: list[str], **kw: Any) -> subprocess.CompletedProcess[str]:
        seen.append((args, kw))
        return subprocess.CompletedProcess(args, code, stdout=stdout)

    monkeypatch.setattr(subprocess, "run", run)
    return seen


def test_findings_are_read_for_every_repository_checked(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # The check exits 1 when it finds something.
    seen = answers(monkeypatch, 1, json.dumps(ANSWER))
    monkeypatch.setenv("PORT_CLIENT_SECRET", "hush")
    monkeypatch.setenv("GH_TOKEN", "hush")
    results = standard.check(tmp_path)
    # One rule for all the files, and each named once.
    assert results["app"].failing == ["files", "tf-lock"]
    assert results["app"].findings == ["no lock", "LICENSE missing", "README.md missing"]
    assert results["good"] == standard.Result([], [])
    assert "demo" not in results
    ((args, kw),) = seen
    assert args[1:] == [
        str(tmp_path / "factory/scripts/standard-check.py"),
        "--repos",
        str(tmp_path),
        "--json",
    ]
    assert not {"PORT_CLIENT_SECRET", "GH_TOKEN"} & set(kw["env"])


@pytest.mark.parametrize(
    ("code", "stdout"),
    [(2, ""), (1, "Traceback"), (0, "[]"), (1, '{"app": {}}')],
    ids=["it could not run", "it crashed", "another shape", "a missing field"],
)
def test_a_check_that_did_not_work_is_an_error_not_a_pass(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, code: int, stdout: str
) -> None:
    answers(monkeypatch, code, stdout)
    with pytest.raises(standard.CheckFailed):
        standard.check(tmp_path)


def test_a_check_that_hangs_is_an_error(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    def run(args: list[str], **_: Any) -> None:
        raise subprocess.TimeoutExpired(args, 1)

    monkeypatch.setattr(subprocess, "run", run)
    with pytest.raises(standard.CheckFailed):
        standard.check(tmp_path)


def test_rules_the_scorecard_does_not_have_are_reported() -> None:
    results = {"app": standard.Result(["tf-lock", "brand-new"], []), "b": standard.Result([], [])}
    assert standard.unknown_rules(results) == ["brand-new"]
