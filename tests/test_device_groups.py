from __future__ import annotations

from typing import Any

from danfoss_ecl310.applications import (
    APPLICATION_A230_1_PROFILE,
    APPLICATION_A247_1_PROFILE,
    APPLICATION_P330_7_PROFILE,
)
from danfoss_ecl310.const import (
    GROUP_CIRCUIT_1,
    GROUP_CIRCUIT_2,
    GROUP_CONFIGURATION,
    GROUP_NAMES,
    GROUP_POLLING,
    GROUP_SCHEDULE_CIRCULATION,
    GROUP_SCHEDULE_DHW,
    GROUP_SCHEDULE_HEATING,
    GROUP_SCHEDULE_RELAY_P2,
    INTERVAL_ENTITIES,
    SCHEDULE_GROUPS_A230_1,
    SCHEDULE_GROUPS_A247_1,
    SCHEDULE_TIME_ENTITIES,
    schedule_entity_name,
    schedule_legacy_entity_id,
)


def _configs_in_group(
    configs: list[dict[str, Any]], group: str
) -> list[dict[str, Any]]:
    return [config for config in configs if config.get("device_group") == group]


def test_a247_1_configuration_is_split_into_topic_devices() -> None:
    profile = APPLICATION_A247_1_PROFILE

    assert profile.schedule_groups == SCHEDULE_GROUPS_A247_1 == {
        1: GROUP_SCHEDULE_HEATING,
        2: GROUP_SCHEDULE_DHW,
        3: GROUP_SCHEDULE_CIRCULATION,
    }
    for circuit, group in profile.schedule_groups.items():
        times = [
            config
            for config in profile.schedule_times
            if config["circuit"] == circuit
        ]
        assert len(times) == 42
        assert {config["device_group"] for config in times} == {group}

    assert len(SCHEDULE_TIME_ENTITIES) == 126
    assert not _configs_in_group(profile.schedule_times, GROUP_CONFIGURATION)

    # The Configuration device keeps only the controller-wide switches and the
    # power failure duration; polling intervals have their own device.
    assert len(_configs_in_group(profile.switches, GROUP_CONFIGURATION)) == 4
    assert len(_configs_in_group(profile.numbers, GROUP_CONFIGURATION)) == 1
    for config in INTERVAL_ENTITIES:
        assert config["device_group"] == GROUP_POLLING
        assert config["name"].startswith("Interval: ")
        assert config["entity_id"].startswith("number.configuration_interval_")


def test_topic_device_names() -> None:
    assert GROUP_NAMES[GROUP_SCHEDULE_HEATING] == "Heating Schedule"
    assert GROUP_NAMES[GROUP_SCHEDULE_DHW] == "DHW Schedule"
    assert GROUP_NAMES[GROUP_SCHEDULE_CIRCULATION] == "Circulation Pump P3 Schedule"
    assert GROUP_NAMES[GROUP_SCHEDULE_RELAY_P2] == "Relay P2 Schedule"
    assert GROUP_NAMES[GROUP_POLLING] == "Polling Intervals"
    assert GROUP_NAMES[GROUP_CONFIGURATION] == "Configuration"


def test_schedule_time_entities_keep_their_names_and_ids() -> None:
    by_key = {config["key"]: config for config in SCHEDULE_TIME_ENTITIES}

    heating = by_key["sched_c1_d0_p1_start"]
    dhw = by_key["sched_c2_d0_p1_start"]
    p3 = by_key["sched_c3_d0_p1_start"]

    assert heating["name"] == "Schedule: Heating Monday P1 Start"
    assert dhw["name"] == "Schedule: DHW Monday P1 Start"
    assert p3["name"] == "Schedule: Circulation Pump P3 Monday P1 Start"
    assert heating["entity_id"] == (
        "time.configuration_schedule_heating_monday_p1_start"
    )
    assert dhw["entity_id"] == "time.configuration_schedule_dhw_monday_p1_start"
    assert p3["entity_id"] == (
        "time.configuration_schedule_circulation_pump_p3_monday_p1_start"
    )
    assert heating["device_group"] == GROUP_SCHEDULE_HEATING
    assert dhw["device_group"] == GROUP_SCHEDULE_DHW
    assert p3["device_group"] == GROUP_SCHEDULE_CIRCULATION


def test_a230_1_schedules_have_their_own_devices() -> None:
    assert APPLICATION_A230_1_PROFILE.schedule_groups == SCHEDULE_GROUPS_A230_1 == {
        1: GROUP_SCHEDULE_HEATING,
        2: GROUP_SCHEDULE_RELAY_P2,
    }


def test_schedule_day_sensor_names_and_ids_stay_unchanged() -> None:
    heating = schedule_entity_name("Schedule:", "Heating", "Monday")
    relay = schedule_entity_name("Schedule:", "Relay P2", "Monday")

    assert heating == "Schedule: Heating Monday"
    assert schedule_legacy_entity_id("sensor", heating) == (
        "sensor.configuration_schedule_heating_monday"
    )
    assert relay == "Schedule: Relay P2 Monday"
    assert schedule_legacy_entity_id("sensor", relay) == (
        "sensor.configuration_schedule_relay_p2_monday"
    )


def test_p330_7_schedules_stay_on_the_circuit_devices_without_legacy_prefix() -> None:
    assert APPLICATION_P330_7_PROFILE.schedule_groups == {
        1: GROUP_CIRCUIT_1,
        2: GROUP_CIRCUIT_2,
    }
    assert all(
        "entity_id" not in config
        and config["name"].startswith("Schedule: ")
        for config in APPLICATION_P330_7_PROFILE.schedule_times
    )


def test_configuration_keeps_only_five_controller_wide_entities_on_a247_1() -> None:
    profile = APPLICATION_A247_1_PROFILE
    remaining = [
        *(_configs_in_group(profile.numbers, GROUP_CONFIGURATION)),
        *(_configs_in_group(profile.switches, GROUP_CONFIGURATION)),
    ]

    assert len(remaining) == 5
