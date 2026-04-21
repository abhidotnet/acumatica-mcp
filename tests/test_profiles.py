"""API profile / ACU_ENDPOINT_MAP tests."""

from __future__ import annotations

import json

import pytest

from settings import Settings


def test_single_default_from_legacy_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ACU_URL", "https://x/entity")
    monkeypatch.setenv("ACU_ENDPOINT", "Default")
    monkeypatch.setenv("ACU_VER", "25.1")
    monkeypatch.setenv("ACU_USER", "u")
    monkeypatch.setenv("ACU_PWD", "p")
    s = Settings()
    assert s.api_base() == "https://x/entity/Default/25.1"
    assert "default" in s.endpoint_profiles()


def test_endpoint_map_profiles(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ACU_URL", "https://x/entity")
    monkeypatch.setenv("ACU_ENDPOINT", "Default")
    monkeypatch.setenv("ACU_VER", "25.1")
    monkeypatch.setenv("ACU_USER", "u")
    monkeypatch.setenv("ACU_PWD", "p")
    m = {
        "trialbalance": {"endpoint": "TrialBalanceEXT", "ver": "22.200.001"},
        "manufacturing": {"endpoint": "MANUFACTURING", "ver": "20.200.001"},
    }
    monkeypatch.setenv("ACU_ENDPOINT_MAP", json.dumps(m))
    s = Settings()
    assert s.api_base("trialbalance") == "https://x/entity/TrialBalanceEXT/22.200.001"
    assert s.api_base("manufacturing") == "https://x/entity/MANUFACTURING/20.200.001"
    assert s.api_base("default") == "https://x/entity/Default/25.1"
