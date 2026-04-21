"""Unit tests for Cases adapter (mocked HTTP)."""

from __future__ import annotations

import json

import pytest
import responses

from acumatica.client import AcuAuthError, AcumaticaClient
from acumatica.screens.cases import CasesAdapter, unwrap_entity
from settings import Settings


@pytest.fixture
def settings(monkeypatch: pytest.MonkeyPatch) -> Settings:
    monkeypatch.setenv("ACU_URL", "https://example.test/entity")
    monkeypatch.setenv("ACU_ENDPOINT", "Default")
    monkeypatch.setenv("ACU_VER", "24.200.001")
    monkeypatch.setenv("ACU_USER", "u")
    monkeypatch.setenv("ACU_PWD", "p")
    monkeypatch.setenv("ACU_COMPANY", "C")
    return Settings()


@responses.activate
def test_normalize_and_get_case(settings: Settings) -> None:
    base = settings.api_base()
    auth = settings.auth_base()
    responses.post(
        f"{auth}/auth/login",
        json={"loggedIn": True},
        status=200,
    )
    case_body = {
        "CaseID": {"value": "CAS001"},
        "Subject": {"value": "Hi"},
        "Status": {"value": "Open"},
        "Owner": {"value": "admin"},
    }
    responses.get(
        f"{base}/Case/%28%27CAS001%27%29",
        json=case_body,
        status=200,
    )

    c = AcumaticaClient(settings)
    c.login()
    adapter = CasesAdapter(c, settings)
    out = adapter.get_case("CAS001")
    assert out["CaseNbr"] == "CAS001"
    assert out["Subject"] == "Hi"


def test_unwrap_entity() -> None:
    raw = {"A": {"value": 1}, "B": {"nested": {"value": "x"}}}
    assert unwrap_entity(raw) == {"A": 1, "B": {"nested": "x"}}


@responses.activate
def test_create_case_validates_error(settings: Settings) -> None:
    base = settings.api_base()
    auth = settings.auth_base()
    responses.post(f"{auth}/auth/login", json={"ok": True}, status=200)
    responses.put(
        f"{base}/Case",
        json={"error": "bad"},
        status=401,
    )
    c = AcumaticaClient(settings)
    c.login()
    adapter = CasesAdapter(c, settings)
    with pytest.raises(AcuAuthError):
        adapter.create_case("Sub")


@responses.activate
def test_search_cases(settings: Settings) -> None:
    base = settings.api_base()
    auth = settings.auth_base()
    responses.post(f"{auth}/auth/login", json={"ok": True}, status=200)

    def request_callback(request: responses.PreparedRequest) -> tuple[int, dict, str]:
        assert request.url
        assert "$filter" in request.url or "%24filter" in request.url
        body = [
            {
                "CaseID": {"value": "1"},
                "Subject": {"value": "S"},
                "Status": {"value": "Open"},
                "Owner": {"value": "o"},
            }
        ]
        return (200, {}, json.dumps(body))

    responses.add_callback(
        responses.GET,
        f"{base}/Case",
        callback=request_callback,
        content_type="application/json",
    )

    c = AcumaticaClient(settings)
    c.login()
    adapter = CasesAdapter(c, settings)
    rows = adapter.search_cases(status="Open")
    assert len(rows) == 1
    assert rows[0]["CaseNbr"] == "1"
