"""The few calls the sync makes to Port's API."""

import http.client
import json
import time
import urllib.error
import urllib.request
from itertools import batched
from typing import Any
from urllib.parse import quote

API = "https://api.port.io/v1"
ATTEMPTS = 4
# Port takes at most 20 entities a request.
BATCH = 20


class PortError(Exception):
    def __init__(self, message: str, code: int | None = None) -> None:
        super().__init__(message)
        self.code = code


class Client:
    def __init__(self, client_id: str, secret: str) -> None:
        self._token: str | None = None
        try:
            answer = self._call(
                "POST", "/auth/access_token", {"clientId": client_id, "clientSecret": secret}
            )
        except PortError as error:
            # Port's message could quote what was sent.
            raise PortError(f"Port sign-in failed ({error.code or 'no answer'})") from None
        self._token = answer["accessToken"]

    def upsert(self, blueprint: str, entities: list[dict[str, Any]]) -> None:
        """Replace each entity whole, so a value gone from GitHub goes from Port too."""
        flags = "upsert=true&merge=false&create_missing_related_entities=true"
        refused: list[str] = []
        for batch in batched(entities, BATCH):
            answer = self._call(
                "POST", f"/blueprints/{blueprint}/entities/bulk?{flags}", {"entities": batch}
            )
            refused += [f"{e['identifier']}: {e.get('message')}" for e in answer["errors"]]
        if refused:
            raise PortError("Port refused " + "; ".join(refused))

    def remove_others(self, blueprint: str, keep: set[str]) -> list[str]:
        if not keep:
            raise PortError("Refusing to empty the catalogue")
        path = f"/blueprints/{blueprint}/entities"
        gone = [
            entity["identifier"]
            for entity in self._call("GET", path)["entities"]
            if entity["identifier"] not in keep
        ]
        for name in gone:
            try:
                self._call("DELETE", f"{path}/{quote(name, safe='')}?delete_dependents=false")
            except PortError as error:
                # A retry after a lost answer finds it already gone.
                if error.code != 404:
                    raise
        return gone

    def _call(self, method: str, path: str, body: Any = None) -> Any:
        headers = {"Content-Type": "application/json"}
        if self._token:
            headers["Authorization"] = f"Bearer {self._token}"
        data = None if body is None else json.dumps(body).encode()
        code: int | None = None
        for attempt in range(1, ATTEMPTS + 1):
            request = urllib.request.Request(API + path, data, headers, method=method)  # noqa: S310
            try:
                with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310
                    return json.loads(response.read())
            except urllib.error.HTTPError as error:
                with error:
                    problem = f"{error.code}: {error.read().decode(errors='replace')[:500]}"
                code = error.code
                passing = code == 429 or code >= 500
            except (OSError, http.client.HTTPException) as error:
                problem, code, passing = f"no answer: {error!r}", None, True
            if not passing or attempt == ATTEMPTS:
                break
            time.sleep(5 * 2**attempt)
        raise PortError(problem, code)
