import json
from collections.abc import Callable

import httpx
import pytest

from unofficial_livecounts_api import http


@pytest.fixture(autouse=True)
def no_backoff(monkeypatch):
    """Los reintentos no esperan en las pruebas."""
    monkeypatch.setattr(http, "_sleep", lambda _: None)


class Recorder:
    """Transporte falso: responde según la ruta y guarda cada petición."""

    def __init__(self, routes: dict[str, Callable[[httpx.Request], httpx.Response] | tuple[int, object]]):
        self.routes = routes
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        for prefix, answer in self.routes.items():
            if request.url.path.startswith(prefix):
                if callable(answer):
                    return answer(request)
                status, body = answer
                content = body if isinstance(body, bytes) else json.dumps(body).encode()
                return httpx.Response(status, content=content)
        return httpx.Response(404, json={"error": {"message": "ruta no simulada"}})

    def paths(self) -> list[str]:
        return [r.url.path for r in self.requests]

    def client(self) -> httpx.Client:
        return http.make_client(transport=httpx.MockTransport(self))
