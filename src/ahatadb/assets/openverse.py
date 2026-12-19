"""Explicitly invoked Openverse CC0 candidate discovery and a local review ledger.

Nothing here is used by generation, builds or validation. A search result is only a
candidate: its licence must be verified at the original source and approved by a person
before any content is fetched or integrated. See docs/assets.md.
"""

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from ahatadb.resources import canonical_json

API_URL = "https://api.openverse.org/v1/images/"
USER_AGENT = "asset-discovery-client/0.1"
MAX_PAGE_SIZE = 20
MAX_RESPONSE_BYTES = 2_000_000
MAX_RETRY_WAIT_SECONDS = 30
TRANSITIONS = {
    "discovered": {"source_verified", "rejected", "unverifiable"},
    "source_verified": {"approved", "rejected", "unverifiable"},
    "approved": {"cached", "rejected"},
    "cached": {"processed", "rejected"},
    "processed": {"integrated", "rejected"},
    "integrated": set(),
    "rejected": set(),
    "unverifiable": set(),
}
FIELDS = (
    "id",
    "title",
    "creator",
    "creator_url",
    "foreign_landing_url",
    "url",
    "provider",
    "source",
    "category",
    "filetype",
    "filesize",
    "width",
    "height",
    "license",
    "license_version",
    "license_url",
)


class DiscoveryError(ValueError):
    """Search or ledger failure that is safe to show to the user."""


def _get(url, opener, sleep):
    request = urllib.request.Request(  # noqa: S310 - fixed https API URL
        url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"}
    )
    for attempt in range(3):
        try:
            with opener(request, timeout=20) as response:
                data = response.read(MAX_RESPONSE_BYTES + 1)
        except urllib.error.HTTPError as exc:
            if exc.code == 429 and attempt < 2:
                try:
                    wait = int(exc.headers.get("Retry-After", "5"))
                except (TypeError, ValueError):
                    wait = 5
                if wait > MAX_RETRY_WAIT_SECONDS:
                    raise DiscoveryError(
                        f"Openverse asked to wait {wait} s; try again later"
                    ) from exc
                sleep(max(wait, 1))
                continue
            raise DiscoveryError(f"Openverse search failed (HTTP {exc.code})") from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise DiscoveryError(f"Openverse search failed ({type(exc).__name__})") from exc
        if len(data) > MAX_RESPONSE_BYTES:
            raise DiscoveryError("Openverse response exceeds the size limit")
        try:
            return json.loads(data)
        except ValueError as exc:
            raise DiscoveryError("Openverse response is not JSON") from exc
    raise DiscoveryError("Openverse search failed after retries")


def search(query, *, page_size=MAX_PAGE_SIZE, page=1, photographs_only=True, opener=None,
           sleep=time.sleep):  # fmt: skip
    """Return CC0 1.0 image candidates. Other licences, including PDM, are dropped."""
    if not isinstance(query, str) or not query.strip() or len(query) > 200:
        raise DiscoveryError("query must be 1–200 characters")
    if type(page_size) is not int or not 1 <= page_size <= MAX_PAGE_SIZE:
        raise DiscoveryError(f"page size must be 1–{MAX_PAGE_SIZE}")
    if type(page) is not int or not 1 <= page <= 20:
        raise DiscoveryError("page must be 1–20")
    parameters = {
        "q": query.strip(),
        "license": "cc0",
        "page_size": page_size,
        "page": page,
        "mature": "false",
    }
    if photographs_only:
        parameters["category"] = "photograph"
    document = _get(
        API_URL + "?" + urllib.parse.urlencode(parameters),
        opener or urllib.request.urlopen,
        sleep,
    )
    results = document.get("results") if isinstance(document, dict) else None
    if not isinstance(results, list):
        raise DiscoveryError("Openverse response has no result list")
    candidates = []
    for result in results:
        if (
            not isinstance(result, dict)
            or result.get("license") != "cc0"
            or result.get("license_version") != "1.0"
            or result.get("mature") is not False
            or result.get("unstable__sensitivity")
            or not all(
                isinstance(result.get(key), str)
                and result[key].startswith("https://")
                and len(result[key]) <= 2000
                for key in ("foreign_landing_url", "url")
            )
            or not isinstance(result.get("id"), str)
        ):
            continue
        candidates.append({key: result.get(key) for key in FIELDS})
    return candidates


def empty_ledger():
    return {"ledger_version": 1, "candidates": []}


def read_ledger(path):
    path = Path(path)
    if not path.exists():
        return empty_ledger()
    try:
        ledger = json.loads(path.read_text("utf-8"))
    except (OSError, ValueError) as exc:
        raise DiscoveryError("candidate ledger is unreadable") from exc
    if (
        not isinstance(ledger, dict)
        or ledger.get("ledger_version") != 1
        or not isinstance(ledger.get("candidates"), list)
    ):
        raise DiscoveryError("unsupported candidate ledger")
    return ledger


def write_ledger(path, ledger):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(canonical_json(ledger) + "\n", encoding="utf-8")
    temporary.replace(path)


def record_discovered(ledger, candidates, *, query, intended_use, at):
    """Add new candidates in state ``discovered``; known Openverse IDs are left alone."""
    known = {c["openverse"]["id"] for c in ledger["candidates"]}
    added = 0
    for candidate in candidates:
        if candidate["id"] in known:
            continue
        known.add(candidate["id"])
        ledger["candidates"].append(
            {
                "openverse": candidate,
                "discovery_query": query,
                "intended_use": intended_use,
                "state": "discovered",
                "history": [
                    {"state": "discovered", "at": at, "actor": "openverse-search", "note": ""}
                ],
            }
        )
        added += 1
    return added


def transition(ledger, openverse_id, state, *, actor, note, at):
    """Record a reviewed state change; evidence and reasons belong in ``note``."""
    if not actor.strip() or not note.strip():
        raise DiscoveryError("a state change needs an actor and a note")
    for candidate in ledger["candidates"]:
        if candidate["openverse"]["id"] == openverse_id:
            if state not in TRANSITIONS.get(candidate["state"], ()):
                raise DiscoveryError(
                    f"cannot move a candidate from {candidate['state']} to {state}"
                )
            candidate["state"] = state
            candidate["history"].append({"state": state, "at": at, "actor": actor, "note": note})
            return candidate
    raise DiscoveryError("no such candidate in the ledger")
