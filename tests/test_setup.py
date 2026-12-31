from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from danfoss_ecl310.applications import (
    APPLICATIONS,
    detect_application,
    is_unsupported,
)

TRANSLATIONS = (
    Path(__file__).resolve().parents[1]
    / "custom_components"
    / "danfoss_ecl310"
    / "translations"
)


def _texts(node: Any, path: str = "") -> dict[str, str]:
    """Return every text of a translation file by its path."""
    if isinstance(node, str):
        return {path: node}
    return {
        key: text
        for name, child in node.items()
        for key, text in _texts(child, f"{path}/{name}").items()
    }


def test_every_profile_is_detected() -> None:
    for key, app_key, subtype in (
        ("a247_1", 247, 1),
        ("p330_7", 330, 7),
        ("a230_1", 230, 1),
    ):
        assert detect_application(app_key, subtype) is APPLICATIONS[key]
        assert not is_unsupported(app_key, subtype)


def test_other_applications_are_reported_as_unsupported() -> None:
    for app_key, subtype in ((266, 1), (330, 5), (247, 3)):
        assert detect_application(app_key, subtype) is None
        assert is_unsupported(app_key, subtype)


def test_a_missing_answer_proves_nothing() -> None:
    for app_key, subtype in ((None, None), (330, None), (None, 7)):
        assert detect_application(app_key, subtype) is None
        assert not is_unsupported(app_key, subtype)


def test_a_profile_is_left_for_unsupported_applications() -> None:
    assert [key for key, app in APPLICATIONS.items() if not app.strict] == ["a247_1"]


def test_setup_texts_are_complete_in_every_language() -> None:
    def config(language: str) -> dict[str, str]:
        path = TRANSLATIONS / f"{language}.json"
        return _texts(json.loads(path.read_text(encoding="utf-8"))["config"])

    english = config("en")
    for language in ("de", "es", "fr", "it"):
        texts = config(language)
        assert texts.keys() == english.keys()
        for path, text in texts.items():
            placeholders = set(re.findall(r"{\w+}", text))
            assert placeholders == set(re.findall(r"{\w+}", english[path])), path
