import http.client
import io
import json
import urllib.error
import urllib.request
from email.message import Message
from typing import Any

import pytest

from catalogue import port


class Port:
    """Stands in for Port's API: answers each request from a list, and keeps what was sent."""

    def __init__(self, *answers: Any) -> None:
        self.answers = list(answers)
        self.sent: list[tuple[str, str, Any, str | None]] = []

    def __call__(self, request: urllib.request.Request, timeout: float) -> io.BytesIO:
        assert isinstance(request.data, bytes | None)
        body = json.loads(request.data) if request.data else None
        auth = request.get_header("Authorization")
        self.sent.append((request.get_method(), request.full_url, body, auth))
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return io.BytesIO(json.dumps(answer).encode())


def refusal(code: int, message: str = "") -> urllib.error.HTTPError:
    body = io.BytesIO(json.dumps({"ok": False, "error": "x", "message": message}).encode())
    return urllib.error.HTTPError("https://api.port.io", code, "no", Message(), body)


def install(monkeypatch: pytest.MonkeyPatch, *answers: Any) -> Port:
    fake = Port({"accessToken": "tok", "expiresIn": 60, "tokenType": "Bearer"}, *answers)
    monkeypatch.setattr(urllib.request, "urlopen", fake)
    monkeypatch.setattr("time.sleep", lambda _: None)
    return fake


def ok(*names: str) -> dict[str, Any]:
    return {"ok": True, "entities": [{"identifier": n} for n in names], "errors": []}


def test_signs_in_and_replaces_entities_twenty_at_a_time(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = install(monkeypatch, ok(), ok())
    port.Client("id", "secret").upsert("bp", [{"identifier": str(n)} for n in range(25)])
    signin, first, second = fake.sent
    assert signin[2] == {"clientId": "id", "clientSecret": "secret"}
    assert first[3] == "Bearer tok"
    assert [len(call[2]["entities"]) for call in (first, second)] == [20, 5]
    # Without merge, a value that has gone from GitHub goes from Port too. The
    # third flag lets the first batch name repositories still in the second.
    assert first[1].endswith(
        "/v1/blueprints/bp/entities/bulk?upsert=true&merge=false&create_missing_related_entities=true"
    )


def test_an_entity_port_refuses_fails_the_run(monkeypatch: pytest.MonkeyPatch) -> None:
    errors = [
        {"identifier": "app", "index": 0, "statusCode": 422, "error": "x", "message": "bad url"}
    ]
    install(monkeypatch, {"ok": False, "entities": [], "errors": errors})
    with pytest.raises(port.PortError, match="app: bad url"):
        port.Client("id", "secret").upsert("bp", [{"identifier": "app"}])


def test_entities_that_are_gone_are_removed(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = install(monkeypatch, ok("app", "old name"), {"ok": True})
    assert port.Client("id", "secret").remove_others("bp", {"app"}) == ["old name"]
    method, url, _, _ = fake.sent[-1]
    assert method == "DELETE"
    # Never the entities that depended on it.
    assert url.endswith("/v1/blueprints/bp/entities/old%20name?delete_dependents=false")


def test_nothing_is_removed_when_there_is_nothing_to_keep(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = install(monkeypatch)
    with pytest.raises(port.PortError):
        port.Client("id", "secret").remove_others("bp", set())
    assert len(fake.sent) == 1


@pytest.mark.parametrize(
    "first",
    [
        refusal(429),
        refusal(503),
        urllib.error.URLError("reset"),
        http.client.RemoteDisconnected("closed"),
        http.client.IncompleteRead(b""),
    ],
)
def test_a_passing_fault_is_tried_again(monkeypatch: pytest.MonkeyPatch, first: Exception) -> None:
    fake = install(monkeypatch, first, ok())
    port.Client("id", "secret").upsert("bp", [{"identifier": "app"}])
    assert len(fake.sent) == 3


def test_a_lasting_fault_gives_up(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = install(monkeypatch, *[refusal(503) for _ in range(port.ATTEMPTS)])
    with pytest.raises(port.PortError, match="503"):
        port.Client("id", "secret").upsert("bp", [{"identifier": "app"}])
    assert len(fake.sent) == 1 + port.ATTEMPTS


def test_a_refusal_is_not_retried_and_says_why(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = install(monkeypatch, refusal(404, "no blueprint bp"))
    with pytest.raises(port.PortError, match=r"404.*no blueprint bp"):
        port.Client("id", "secret").upsert("bp", [{"identifier": "app"}])
    assert len(fake.sent) == 2


def test_a_failed_sign_in_never_shows_the_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(urllib.request, "urlopen", Port(refusal(401, "bad secret hunter2")))
    with pytest.raises(port.PortError) as caught:
        port.Client("id", "hunter2")
    assert "hunter2" not in str(caught.value)


def test_one_refused_entity_does_not_hold_back_the_others(monkeypatch: pytest.MonkeyPatch) -> None:
    errors = [{"identifier": "0", "index": 0, "statusCode": 422, "error": "x", "message": "bad"}]
    fake = install(monkeypatch, {"ok": False, "entities": [], "errors": errors}, ok())
    with pytest.raises(port.PortError, match="0: bad"):
        port.Client("id", "secret").upsert("bp", [{"identifier": str(n)} for n in range(25)])
    assert len(fake.sent) == 3


def test_an_entity_already_gone_counts_as_removed(monkeypatch: pytest.MonkeyPatch) -> None:
    # What a retry gets when the first delete worked but its answer was lost.
    fake = install(monkeypatch, ok("app", "old"), refusal(503), refusal(404, "not found"))
    assert port.Client("id", "secret").remove_others("bp", {"app"}) == ["old"]
    assert len(fake.sent) == 4
