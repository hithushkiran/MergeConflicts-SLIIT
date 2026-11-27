"""Shared bounded JSON HTTP transport; no inherited proxies or redirects."""

from dataclasses import dataclass
import json
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


@dataclass
class JsonResult:
    status: int
    body: dict


def request_json(url: str, *, method: str = "GET", payload: dict | None = None,
                 timeout: float = 30, headers: dict | None = None) -> JsonResult:
    request_headers = {"Accept": "application/fhir+json, application/json", **(headers or {})}
    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        request_headers["Content-Type"] = "application/fhir+json"
        request_headers.setdefault("Prefer", "return=representation")
    with build_opener(ProxyHandler({}), NoRedirect()).open(
        Request(url, data=data, method=method, headers=request_headers), timeout=timeout,
    ) as response:
        data = response.read(2 * 1024 * 1024 + 1)
        if len(data) > 2 * 1024 * 1024:
            raise ValueError("JSON response exceeds local limit")
        body = {} if response.status == 204 and not data else json.loads(data)
        if not isinstance(body, dict):
            raise ValueError("Expected a JSON object")
        return JsonResult(response.status, body)


def read_json(url: str, timeout: float = 3, headers: dict | None = None) -> dict:
    return request_json(url, timeout=timeout, headers=headers).body
