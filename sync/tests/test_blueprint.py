"""Terraform defines the blueprint and the sync fills it in, so the two have to match."""

import re
from datetime import UTC, datetime
from pathlib import Path

from catalogue import __main__, entities, github

TERRAFORM = Path(__file__).parents[2] / "terraform"
MAIN = (TERRAFORM / "main.tf").read_text()
LOCALS = (TERRAFORM / "locals.tf").read_text()


def keys_of(local: str) -> set[str]:
    block = re.search(rf"{local} = \{{(.*?)\n  \}}", LOCALS, re.S)
    assert block
    return set(re.findall(r'"([^"]+)"\s*=', block[1]))


def test_clouds_and_labels_are_the_blueprints() -> None:
    assert keys_of("cloud_colors") == set(entities.CLOUDS.values())
    assert keys_of("waiting_colors") == set(github.WAITING_LABELS)


def test_every_property_is_filled_in(tmp_path: Path) -> None:
    repo = github.Repository("app", None, "https://github.com/o/app", "", [], None, 0, [], [])
    estate = entities.Estate(live={}, depends_on={})
    (entity,) = entities.build("o", [repo], {"app": tmp_path}, estate, {}, datetime.now(UTC))
    blueprint = MAIN[: MAIN.index('resource "port_blueprint_relation"')]
    assert set(re.findall(r"^      (\w+) = \{", blueprint, re.M)) == set(entity["properties"])
    assert f'identifier  = "{__main__.BLUEPRINT}"' in blueprint
    assert re.findall(r'"port_blueprint_relation" "(\w+)"', MAIN) == list(entity["relations"])
