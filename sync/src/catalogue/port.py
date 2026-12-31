"""The few calls the sync makes to Port's API."""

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
    pass


class Client:
    def __init__(self, client_id: str, secret: str) -> None:
        self._token: str | None = None
        try:
            answer = self._call(
                "POST", "/auth/access_token", {"clientId": client_id, "clientSecret": secret}
            )
        except PortError as error:
            # Port's message could quote what was sent.
            raise PortError(f"Port refused the sign-in ({str(error).split(':')[0]})") from None
        self._token = answer["accessToken"]

    def upsert(self, blueprint: str, entities: list[dict[str, Any]]) -> None:
        """Replace each entity whole, so a value gone from GitHub goes from Port too."""
        flags = "upsert=true&merge=false&create_missing_related_entities=true"
        for batch in batched(entities, BATCH):
            answer = self._call(
                "POST", f"/blueprints/{blueprint}/entities/bulk?{flags}", {"entities": batch}
            )
            if answer["errors"]:
                refused = [f"{e['identifier']}: {e.get('message')}" for e in answer["errors"]]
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
            self._call("DELETE", f"{path}/{quote(name, safe='')}?delete_dependents=false")
        return gone

    def _call(self, method: str, path: str, body: Any = None) -> Any:
        headers = {"Content-Type": "application/json"}
        if self._token:
            headers["Authorization"] = f"Bearer {self._token}"
        data = None if body is None else json.dumps(body).encode()
        for attempt in range(1, ATTEMPTS + 1):
            request = urllib.request.Request(API + path, data, headers, method=method)  # noqa: S310
            try:
                with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310
                    return json.loads(response.read())
            except urllib.error.HTTPError as error:
                with error:
                    problem = f"{error.code}: {error.read().decode(errors='replace')[:500]}"
                passing = error.code == 429 or error.code >= 500
            except (urllib.error.URLError, TimeoutError) as error:
                problem, passing = f"no answer: {error}", True
            if not passing or attempt == ATTEMPTS:
                break
            time.sleep(5 * 2**attempt)
        raise PortError(problem)
