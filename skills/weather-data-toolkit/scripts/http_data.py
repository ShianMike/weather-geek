"""Bounded reads from public weather data providers."""

from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class ResourceNotFound(OSError):
    """The provider returned HTTP 404."""


def get_bytes(url, *, max_bytes, accept, user_agent="WeatherDataToolkit/0.2"):
    request = Request(url, headers={"User-Agent": user_agent, "Accept": accept})
    try:
        with urlopen(request, timeout=20) as response:
            length = response.headers.get("Content-Length")
            if length and (not length.isdecimal() or int(length) > max_bytes):
                raise ValueError("provider returned an invalid or oversized Content-Length")
            body = response.read(max_bytes + 1)
    except HTTPError as exc:
        if exc.code == 404:
            raise ResourceNotFound(f"provider returned HTTP 404 for {url}") from exc
        detail = "rate limit reached, retry later" if exc.code == 429 else exc.reason
        raise OSError(f"provider returned HTTP {exc.code} for {url}: {detail}") from exc
    except (URLError, HTTPException, TimeoutError) as exc:
        raise OSError(f"could not read {url}: {exc}") from exc
    if len(body) > max_bytes:
        raise ValueError(f"response exceeds the {max_bytes}-byte limit for {url}")
    if length and len(body) != int(length):
        raise OSError(f"incomplete download from {url}")
    return body
