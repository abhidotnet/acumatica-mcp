"""Tests for generic entity GET adapter."""

from __future__ import annotations

import json

import pytest
import responses

from acumatica.client import AcumaticaClient
from acumatica.screens.entities import MasterDataAdapter
from settings import Settings


@pytest.fixture
def settings(monkeypatch: pytest.MonkeyPatch) -> Settings:
    monkeypatch.setenv("ACU_URL", "https://example.test/entity")
    monkeypatch.setenv("ACU_ENDPOINT", "TrialBalanceEXT")
    monkeypatch.setenv("ACU_VER", "22.200.001")
    monkeypatch.setenv("ACU_USER", "u")
    monkeypatch.setenv("ACU_PWD", "p")
    monkeypatch.setenv("ACU_COMPANY", "C")
    return Settings()


@responses.activate
def test_get_customer_list_with_expand_select(settings: Settings) -> None:
    base = settings.api_base()
    auth = settings.auth_base()
    responses.post(f"{auth}/auth/login", json={"ok": True}, status=200)
    responses.get(
        f"{base}/Customer",
        json=[{"CustomerID": {"value": "A"}, "CustomerName": {"value": "Test"}}],
    )

    c = AcumaticaClient(settings)
    c.login()
    ad = MasterDataAdapter(c, settings)
    out = ad.get_entity(
        "Customer",
        expand="MainContact",
        select="CustomerID,CustomerName",
        top=3,
    )
    assert isinstance(out, list)
    assert out[0]["CustomerID"] == "A"


@responses.activate
def test_get_vendor_orderby_top(settings: Settings) -> None:
    base = settings.api_base()
    auth = settings.auth_base()
    responses.post(f"{auth}/auth/login", json={"ok": True}, status=200)

    def cb(req: responses.PreparedRequest) -> tuple[int, dict, str]:
        assert req.url
        assert "%24orderby" in req.url or "$orderby" in req.url
        assert "%24top" in req.url or "$top" in req.url
        return (200, {}, json.dumps([{"VendorID": {"value": "V1"}}]))

    responses.add_callback(
        responses.GET,
        f"{base}/Vendor",
        callback=cb,
        content_type="application/json",
    )

    c = AcumaticaClient(settings)
    c.login()
    ad = MasterDataAdapter(c, settings)
    out = ad.get_entity("Vendor", orderby="VendorName asc", top=4)
    assert isinstance(out, list)
    assert len(out) == 1


@responses.activate
def test_get_customer_by_key(settings: Settings) -> None:
    base = settings.api_base()
    auth = settings.auth_base()
    responses.post(f"{auth}/auth/login", json={"ok": True}, status=200)
    responses.get(
        f"{base}/Customer/%28%27CUST1%27%29",
        json={"CustomerID": {"value": "CUST1"}, "CustomerName": {"value": "N"}},
    )

    c = AcumaticaClient(settings)
    c.login()
    ad = MasterDataAdapter(c, settings)
    out = ad.get_entity("Customer", keys=("CUST1",))
    assert isinstance(out, dict)
    assert out["CustomerName"] == "N"
