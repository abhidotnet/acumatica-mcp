"""Tests for BOM adapter."""

from __future__ import annotations

import pytest
import responses

from acumatica.client import AcumaticaClient
from acumatica.screens.bom import BomAdapter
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
def test_list_boms(settings: Settings) -> None:
    base = settings.api_base()
    auth = settings.auth_base()
    responses.post(f"{auth}/auth/login", json={"ok": True}, status=200)
    payload = [
        {
            "InventoryID": {"value": "INV01"},
            "RevisionID": {"value": "A"},
            "Status": {"value": "Active"},
        }
    ]
    responses.get(
        f"{base}/BillOfMaterial",
        json=payload,
        match=[
            responses.matchers.query_param_matcher({"$top": "3"}),
        ],
    )

    c = AcumaticaClient(settings)
    c.login()
    adapter = BomAdapter(c, settings)
    rows = adapter.list_boms(top=3)
    assert len(rows) == 1
    assert rows[0].get("InventoryID") == "INV01"
    assert rows[0].get("RevisionID") == "A"
