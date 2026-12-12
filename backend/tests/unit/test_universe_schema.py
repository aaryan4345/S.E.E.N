from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.pipeline.universe_schema import UniverseConfig, UniverseDraft


def test_custom_universe_requires_and_normalizes_a_name() -> None:
    with pytest.raises(ValidationError):
        UniverseConfig(kind="custom")
    config = UniverseConfig(kind="custom", custom_name="  The Night Train  ")
    assert config.custom_name == "The Night Train"
    assert config.display_name == "The Night Train"
    assert config.cache_hash.startswith("universe-sha256:")


def test_custom_name_is_rejected_for_preset() -> None:
    with pytest.raises(ValidationError):
        UniverseConfig(kind="anime", custom_name="Space pirates")


def test_universe_draft_rejects_unexpected_fields() -> None:
    with pytest.raises(ValidationError):
        UniverseDraft.model_validate({"unexpected": True})
