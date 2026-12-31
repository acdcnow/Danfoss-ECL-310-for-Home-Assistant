from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from danfoss_ecl310.applications import (
    APPLICATIONS,
    ReportedApplication,
    application_fits,
    detect_application,
    reported_application,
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


def _reported(
    prefix: str | None, number: int | None, subtype: int | None, version: int | None = 3
) -> ReportedApplication | None:
    """Decode the registers of a controller that runs this application."""
    return reported_application(
        {
            "app_prefix": ord(prefix) if prefix else None,
            "app_key": number,
            "app_subtype": subtype,
            "app_version": None if version is None else version << 8,
        }
    )


def test_every_profile_is_detected() -> None:
    for key, reported in (
        ("a247_1", _reported("A", 247, 1)),
        ("p330_7", _reported("P", 330, 7)),
        ("a230_1", _reported("A", 230, 1)),
    ):
        assert detect_application(reported) is APPLICATIONS[key]


def test_the_version_does_not_matter() -> None:
    for version in (None, 1, 3, 8):
        reported = _reported("P", 330, 7, version)
        assert detect_application(reported) is APPLICATIONS["p330_7"]
        assert application_fits(APPLICATIONS["p330_7"], reported)


def test_the_title_matches_the_display() -> None:
    for reported, title in (
        (_reported("P", 330, 7), "P330.7 V03"),
        (_reported("A", 266, 10, 12), "A266.10 V12"),
        (_reported("P", 330, 7, None), "P330.7"),
        (_reported(None, 266, 1, None), "266.1"),
    ):
        assert reported is not None
        assert reported.title == title


def test_the_letter_is_compared_if_reported() -> None:
    assert detect_application(_reported("A", 330, 7)) is None
    assert detect_application(_reported(None, 330, 7)) is APPLICATIONS["p330_7"]


def test_other_applications_have_no_profile() -> None:
    for number, subtype in ((266, 1), (330, 5), (247, 3)):
        assert detect_application(_reported("A", number, subtype)) is None


def test_a_missing_answer_proves_nothing() -> None:
    for number, subtype in ((None, None), (330, None), (None, 7), (0, 0)):
        reported = _reported("P", number, subtype)
        assert reported is None
        assert all(application_fits(app, reported) for app in APPLICATIONS.values())


def test_a_profile_fits_its_own_application() -> None:
    p330_7, a247_1 = APPLICATIONS["p330_7"], APPLICATIONS["a247_1"]
    assert not application_fits(p330_7, _reported("A", 247, 1))
    assert not application_fits(p330_7, _reported("A", 266, 1))
    # A247.1 stands in for an application without a profile only.
    assert application_fits(a247_1, _reported("A", 266, 1))
    assert not application_fits(a247_1, _reported("P", 330, 7))


def test_a_profile_is_left_for_unsupported_applications() -> None:
    assert [key for key, app in APPLICATIONS.items() if not app.strict] == ["a247_1"]


def test_new_texts_are_complete_in_every_language() -> None:
    def config(language: str) -> dict[str, str]:
        path = TRANSLATIONS / f"{language}.json"
        content = json.loads(path.read_text(encoding="utf-8"))
        return _texts({key: content[key] for key in ("config", "issues")})

    english = config("en")
    for language in ("de", "es", "fr", "it"):
        texts = config(language)
        assert texts.keys() == english.keys()
        for path, text in texts.items():
            placeholders = set(re.findall(r"{\w+}", text))
            assert placeholders == set(re.findall(r"{\w+}", english[path])), path
