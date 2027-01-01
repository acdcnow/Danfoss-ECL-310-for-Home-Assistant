from __future__ import annotations

import json
from pathlib import Path

MANIFEST = (
    Path(__file__).resolve().parents[1]
    / "custom_components"
    / "danfoss_ecl310"
    / "manifest.json"
)


def test_manifest_keys_are_in_the_order_hassfest_expects() -> None:
    """Domain and name come first, everything else is sorted by name."""
    keys = list(json.loads(MANIFEST.read_text(encoding="utf-8")))

    assert keys == ["domain", "name", *sorted(set(keys) - {"domain", "name"})]
