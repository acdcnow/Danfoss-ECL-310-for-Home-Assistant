from __future__ import annotations

from danfoss_ecl310.applications import (
    APPLICATION_A230_1_PROFILE,
    APPLICATION_A247_1_PROFILE,
    APPLICATION_P330_7_PROFILE,
    APPLICATIONS,
    Application,
)


def _duplicates(application: Application) -> set[str]:
    """Return the keys of the sensors that start disabled as duplicates."""
    return {
        config["key"]
        for _group, configs, _interval in application.sensor_groups
        for config in configs
        if config["addr"] in application.writable_addresses
    }


def _names(application: Application) -> dict[str, str]:
    return {
        config["key"]: config["name"]
        for _group, configs, _interval in application.sensor_groups
        for config in configs
    }


def test_only_read_backs_count_as_duplicates() -> None:
    for application in APPLICATIONS.values():
        names = _names(application)
        for key in _duplicates(application):
            assert "Read)" in names[key]


def test_number_of_duplicates_per_application() -> None:
    assert len(_duplicates(APPLICATION_A247_1_PROFILE)) == 6
    assert len(_duplicates(APPLICATION_P330_7_PROFILE)) == 4
    assert len(_duplicates(APPLICATION_A230_1_PROFILE)) == 2


def test_only_comfort_and_setback_are_no_configuration() -> None:
    for application in APPLICATIONS.values():
        primary = {
            config["address"] % 1000
            for config in application.numbers
            if config.get("entity_category", "config") is None
        }
        assert primary == {179, 180}
