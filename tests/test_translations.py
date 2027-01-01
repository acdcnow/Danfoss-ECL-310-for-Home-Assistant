from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from danfoss_ecl310.applications import APPLICATIONS
from danfoss_ecl310.const import (
    ALARM_NAME,
    GROUP_NAMES,
    INTERVAL_ENTITIES,
    schedule_entity_name,
)
from danfoss_ecl310.entity import DanfossEntity, translation_key_for

PACKAGE_DIR = (
    Path(__file__).resolve().parents[1] / "custom_components" / "danfoss_ecl310"
)
LANGUAGES = ("en", "de", "es", "fr", "it")


def _load(path: str) -> dict[str, Any]:
    return json.loads((PACKAGE_DIR / path).read_text(encoding="utf-8"))


def _entities() -> Iterator[tuple[str, str, str, dict[str, str], bool]]:
    """Yield platform, English name, translation key, placeholders, has states."""
    yield "binary_sensor", ALARM_NAME, translation_key_for(ALARM_NAME), {}, False
    for application in APPLICATIONS.values():
        for _group, configs, _interval in application.sensor_groups:
            for config in configs:
                name = config["name"]
                has_states = config.get("trans_key") is not None
                yield "sensor", name, translation_key_for(name), {}, has_states
        for name, *_ in application.movement_sensors:
            yield "sensor", name, translation_key_for(name), {}, True
        for label, _circuit in application.schedules:
            for day in application.schedule_days:
                name = schedule_entity_name("Schedule:", label, day)
                yield "sensor", name, translation_key_for(name), {}, False
        for config in (*application.numbers, *INTERVAL_ENTITIES):
            name = config["name"]
            yield "number", name, translation_key_for(name), {}, False
        for config in application.switches:
            name = config["name"]
            yield "switch", name, translation_key_for(name), {}, False
        for config in application.selects:
            name = config["name"]
            yield "select", name, translation_key_for(name), {}, True
        for config in application.schedule_times:
            placeholders = {"period": str(config["period"])}
            yield (
                "time",
                config["name"],
                config["translation_key"],
                placeholders,
                False,
            )


def test_english_names_match_the_definitions() -> None:
    entities = _load("strings.json")["entity"]

    for platform, name, key, placeholders, _has_states in _entities():
        assert entities[platform][key]["name"].format(**placeholders) == name


def test_every_language_names_every_entity_and_device() -> None:
    for language in LANGUAGES:
        translation = _load(f"translations/{language}.json")
        for platform, _name, key, placeholders, _has_states in _entities():
            name = translation["entity"][platform][key]["name"]
            for placeholder in placeholders:
                assert f"{{{placeholder}}}" in name
            assert name.format(**placeholders)
        assert translation["device"].keys() == GROUP_NAMES.keys()


def test_status_codes_have_texts_in_every_language() -> None:
    english = _load("strings.json")["entity"]

    for language in LANGUAGES:
        entities = _load(f"translations/{language}.json")["entity"]
        for platform, _name, key, _placeholders, has_states in _entities():
            assert ("state" in english[platform][key]) is has_states
            if has_states:
                states = entities[platform][key]["state"]
                assert states.keys() == english[platform][key]["state"].keys()


def test_no_translation_without_an_entity() -> None:
    known = {(platform, key) for platform, _name, key, *_ in _entities()}

    for language in LANGUAGES:
        entities = _load(f"translations/{language}.json")["entity"]
        listed = {(platform, key) for platform in entities for key in entities[platform]}
        assert listed <= known


def test_strings_and_english_translation_are_the_same() -> None:
    strings = _load("strings.json")

    def resolve(value: Any) -> Any:
        """Replace a reference to another text, which only strings.json may use."""
        if isinstance(value, dict):
            return {key: resolve(item) for key, item in value.items()}
        prefix = "[%key:component::danfoss_ecl310::"
        if not value.startswith(prefix):
            return value
        target = strings
        for key in value.removeprefix(prefix).removesuffix("%]").split("::"):
            target = target[key]
        return target

    assert resolve(strings) == _load("translations/en.json")


def test_translations_contain_no_references() -> None:
    """Home Assistant shows the texts of a custom integration as they are."""
    for path in (PACKAGE_DIR / "translations").glob("*.json"):
        assert "[%key:" not in path.read_text(encoding="utf-8"), path.name


def test_device_names_match_the_definitions() -> None:
    devices = _load("strings.json")["device"]

    assert {group: text["name"] for group, text in devices.items()} == GROUP_NAMES


def test_the_sign_of_a_heat_curve_point_is_kept() -> None:
    assert translation_key_for("Curve: -5°C") == "curve_minus_5_c"
    assert translation_key_for("Curve: +5°C") == "curve_plus_5_c"
    assert translation_key_for("Set: Winter Cut-out") == "set_winter_cut_out"


def test_entity_id_is_built_from_the_english_name() -> None:
    entry = SimpleNamespace(
        title="ECL 1",
        runtime_data=SimpleNamespace(device_info={"circuit_1": None}),
    )
    entity = DanfossEntity()
    entity._identify("sensor", entry, "circuit_1", "Limit: Flow Max")

    assert entity.entity_id == "sensor.ecl_1_heating_circuit_1_limit_flow_max"
