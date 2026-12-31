"""Runs factory's standard check over the clones."""

import json
import os
import subprocess
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

# The scorecard's rules, which Terraform reads too.
RULES = Path(__file__).parents[3] / "terraform" / "standard-rules.json"


class CheckFailed(Exception):
    pass


@dataclass(frozen=True)
class Result:
    failing: list[str]
    findings: list[str]


def check(clones: Path) -> dict[str, Result]:
    """Every repository the standard applies to. One it skips on purpose is left out."""
    script = clones / "factory" / "scripts" / "standard-check.py"
    keep = {k: v for k, v in os.environ.items() if k in ("PATH", "HOME", "LANG")}
    try:
        done = subprocess.run(  # noqa: S603
            [sys.executable, str(script), "--repos", str(clones), "--json"],
            env=keep,
            text=True,
            stdout=subprocess.PIPE,
            timeout=120,
        )
        # 1 means it found something.
        if done.returncode not in (0, 1):
            raise CheckFailed(f"The standard check exited {done.returncode}")
        return {
            name: _result(repo["findings"])
            for name, repo in json.loads(done.stdout).items()
            if not repo["skipped"]
        }
    except (subprocess.TimeoutExpired, ValueError, KeyError, TypeError, AttributeError) as error:
        raise CheckFailed(f"The standard check gave no usable answer: {error!r}") from error


def _result(findings: list[dict[str, str]]) -> Result:
    # `files:LICENSE` and `files:README.md` are one rule on the scorecard.
    return Result(
        failing=sorted({finding["rule"].partition(":")[0] for finding in findings}),
        findings=[finding["detail"] for finding in findings],
    )


def unknown_rules(results: Mapping[str, Result]) -> list[str]:
    failing = {rule for result in results.values() for rule in result.failing}
    return sorted(failing - set(json.loads(RULES.read_text())))
