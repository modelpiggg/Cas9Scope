"""Synchronous in-process ASGI test client using Starlette's test transport."""
from __future__ import annotations

from starlette.testclient import TestClient


class SyncASGIClient:
    def __init__(self, app):
        # TestClient drives ASGI in its managed AnyIO portal. The previous
        # asyncio.run(ASGITransport(...)) adapter created a new Windows
        # Proactor loop for every request and could block while constructing
        # its self-pipe in restricted Windows environments.
        self._client = TestClient(app, raise_server_exceptions=False)

    def request(self, method: str, url: str, **kwargs):
        return self._client.request(method, url, **kwargs)

    def get(self, url: str, **kwargs):
        return self.request("GET", url, **kwargs)

    def post(self, url: str, **kwargs):
        return self.request("POST", url, **kwargs)
