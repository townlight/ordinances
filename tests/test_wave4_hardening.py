from __future__ import annotations

import pytest

from townlight_code import main as mod


@pytest.mark.parametrize("blank", ["", "   ", "\t\n"])
def test_blank_source_store_key_falls_back_to_memory(
    monkeypatch: pytest.MonkeyPatch, blank: str
) -> None:
    monkeypatch.setenv("TOWNLIGHT_CODE_SOURCE_REGISTRY_DB_URL", blank)
    assert mod._source_store_key() == "memory"


def test_source_store_key_strips_whitespace(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TOWNLIGHT_CODE_SOURCE_REGISTRY_DB_URL", "  sqlite:///./code.db  ")
    assert mod._source_store_key() == "sqlite:///./code.db"
