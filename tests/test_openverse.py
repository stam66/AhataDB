import io
import json
import urllib.error

import pytest

from ahatadb.assets import openverse
from ahatadb.cli import main


def result(identifier="a1", **changes):
    row = {
        "id": identifier,
        "title": "Plant pot",
        "creator": "Someone",
        "creator_url": None,
        "foreign_landing_url": "https://example.org/landing/" + identifier,
        "url": "https://example.org/files/" + identifier + ".jpg",
        "provider": "example",
        "source": "example",
        "category": "photograph",
        "filetype": "jpg",
        "filesize": 1000,
        "width": 800,
        "height": 600,
        "license": "cc0",
        "license_version": "1.0",
        "license_url": "https://creativecommons.org/publicdomain/zero/1.0/",
        "mature": False,
        "unstable__sensitivity": [],
    }
    row.update(changes)
    return row


class Response(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def opener_for(results, seen=None):
    def opener(request, timeout):
        if seen is not None:
            seen.append((request.full_url, dict(request.header_items()), timeout))
        return Response(json.dumps({"results": results}).encode())

    return opener


def test_search_requests_cc0_only_and_drops_everything_else():
    seen = []
    results = [
        result("ok"),
        result("pdm", license="pdm"),
        result("by", license="by", license_version="4.0"),
        result("old", license_version="2.0"),
        result("mature", mature=True),
        result("sensitive", unstable__sensitivity=["sensitive_text"]),
        result("http", url="http://example.org/x.jpg"),
        result("nolanding", foreign_landing_url=None),
        "not a record",
    ]
    found = openverse.search("plant pot", page_size=5, opener=opener_for(results, seen))
    assert [c["id"] for c in found] == ["ok"]
    assert set(found[0]) == set(openverse.FIELDS)
    url, headers, timeout = seen[0]
    assert url.startswith(openverse.API_URL + "?")
    assert "license=cc0" in url and "mature=false" in url and "category=photograph" in url
    assert headers["User-agent"] == openverse.USER_AGENT and timeout == 20


@pytest.mark.parametrize(
    "arguments",
    [
        {"query": " "},
        {"query": "x" * 201},
        {"query": "x", "page_size": 21},
        {"query": "x", "page": 0},
    ],
)
def test_search_rejects_unbounded_requests(arguments):
    with pytest.raises(openverse.DiscoveryError):
        openverse.search(**{"opener": opener_for([]), **arguments})


def test_search_honours_retry_after_within_a_bound():
    waits, calls = [], []

    def opener(request, timeout):
        calls.append(1)
        if len(calls) == 1:
            raise urllib.error.HTTPError(request.full_url, 429, "slow", {"Retry-After": "2"}, None)
        return Response(json.dumps({"results": [result()]}).encode())

    assert len(openverse.search("pot", opener=opener, sleep=waits.append)) == 1
    assert waits == [2]

    def refuse(request, timeout):
        raise urllib.error.HTTPError(request.full_url, 429, "slow", {"Retry-After": "600"}, None)

    with pytest.raises(openverse.DiscoveryError, match="try again later"):
        openverse.search("pot", opener=refuse, sleep=waits.append)


def test_search_reports_failures_without_details():
    def broken(request, timeout):
        raise urllib.error.URLError("secret-host unreachable")

    with pytest.raises(openverse.DiscoveryError) as caught:
        openverse.search("pot", opener=broken)
    assert "secret-host" not in str(caught.value)
    with pytest.raises(openverse.DiscoveryError, match="not JSON"):
        openverse.search("pot", opener=lambda request, timeout: Response(b"<html>"))


def test_ledger_records_candidates_once_and_enforces_review_order(tmp_path):
    path = tmp_path / "cache" / "ledger.json"
    ledger = openverse.read_ledger(path)
    candidates = openverse.search("pot", opener=opener_for([result("a"), result("b")]))
    arguments = {
        "query": "pot",
        "intended_use": "product illustration",
        "at": "2026-01-01T00:00:00Z",
    }
    assert openverse.record_discovered(ledger, candidates, **arguments) == 2
    assert openverse.record_discovered(ledger, candidates, **arguments) == 0
    review = {"actor": "reviewer", "at": "2026-01-02T00:00:00Z"}
    with pytest.raises(openverse.DiscoveryError, match="cannot move"):
        openverse.transition(ledger, "a", "approved", note="skipping verification", **review)
    with pytest.raises(openverse.DiscoveryError, match="actor and a note"):
        openverse.transition(ledger, "a", "source_verified", note=" ", **review)
    openverse.transition(
        ledger, "a", "source_verified", note="CC0 stated on landing page", **review
    )
    openverse.transition(ledger, "a", "approved", note="suitable", **review)
    openverse.transition(ledger, "b", "rejected", note="shows a brand", **review)
    with pytest.raises(openverse.DiscoveryError, match="cannot move"):
        openverse.transition(ledger, "b", "approved", note="changed my mind", **review)
    with pytest.raises(openverse.DiscoveryError, match="no such candidate"):
        openverse.transition(ledger, "missing", "rejected", note="x", **review)
    openverse.write_ledger(path, ledger)
    stored = openverse.read_ledger(path)
    assert [c["state"] for c in stored["candidates"]] == ["approved", "rejected"]
    assert [h["state"] for h in stored["candidates"][0]["history"]] == [
        "discovered",
        "source_verified",
        "approved",
    ]
    path.write_text("{}")
    with pytest.raises(openverse.DiscoveryError, match="unsupported"):
        openverse.read_ledger(path)


def test_cli_discovery_and_review(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(openverse.urllib.request, "urlopen", opener_for([result("a")]))
    ledger = tmp_path / "ledger.json"
    assert (
        main(
            [
                "discover-assets",
                "--query",
                "pot",
                "--intended-use",
                "product",
                "--ledger",
                str(ledger),
            ]
        )
        == 0
    )
    assert json.loads(capsys.readouterr().out)["added"] == 1
    review = ["review-asset", "--ledger", str(ledger), "--id", "a", "--actor", "me", "--note", "n"]
    assert main([*review, "--state", "approved"]) != 0
    assert "cannot move" in capsys.readouterr().err
    assert main([*review, "--state", "source_verified"]) == 0
    assert openverse.read_ledger(ledger)["candidates"][0]["state"] == "source_verified"
