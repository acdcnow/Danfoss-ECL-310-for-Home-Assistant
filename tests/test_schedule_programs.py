from __future__ import annotations

from typing import Any

import pytest

from danfoss_ecl310.applications import (
    APPLICATION_A230_1_PROFILE,
    APPLICATION_A247_1_PROFILE,
    APPLICATION_P330_7_PROFILE,
)
from danfoss_ecl310.const import (
    GROUP_SCHEDULE_CIRCULATION,
    SCHEDULE_TIME_ENTITIES,
    schedule_legacy_entity_id,
    schedule_register,
    schedule_registers,
)
from danfoss_ecl310.services import IMPORT_SCHEMA


def _by_key(entries: list[dict[str, Any]], key: str) -> dict[str, Any]:
    return {entry["key"]: entry for entry in entries}[key]


def test_a247_1_exposes_circulation_pump_p3_weekly_program() -> None:
    profile = APPLICATION_A247_1_PROFILE

    assert profile.schedules == (
        ("Heating", 1),
        ("DHW", 2),
        ("Circulation Pump P3", 3),
    )
    assert len(profile.schedule_times) == 126
    assert SCHEDULE_TIME_ENTITIES == profile.schedule_times
    assert {entry["circuit"] for entry in profile.schedule_times} == {1, 2, 3}
    assert sum(entry["circuit"] == 3 for entry in profile.schedule_times) == 42


def test_p3_schedule_uses_circuit_three_register_block() -> None:
    registers = schedule_registers(3)

    assert len(registers) == 42
    assert schedule_register(3, 0, 1, stop=False) == 3309
    assert schedule_register(3, 0, 1, stop=True) == 3310
    assert schedule_register(3, 6, 3, stop=True) == 3374
    assert registers[0] == ("sched_c3_d0_p1_start", 3309)
    assert registers[-1] == ("sched_c3_d6_p3_stop", 3374)


def test_p3_time_entity_matches_existing_schedule_naming() -> None:
    entry = _by_key(SCHEDULE_TIME_ENTITIES, "sched_c3_d0_p1_start")

    assert entry["name"] == "Schedule: Circulation Pump P3 Monday P1 Start"
    assert entry["entity_id"] == (
        "time.configuration_schedule_circulation_pump_p3_monday_p1_start"
    )
    assert entry["entity_id"] == schedule_legacy_entity_id("time", entry["name"])
    assert entry["address"] == 3309
    assert entry["device_group"] == GROUP_SCHEDULE_CIRCULATION


def test_other_applications_keep_their_schedule_circuits() -> None:
    assert APPLICATION_P330_7_PROFILE.schedules == (("", 1), ("", 2))
    assert len(APPLICATION_P330_7_PROFILE.schedule_times) == 84
    assert APPLICATION_A230_1_PROFILE.schedules == (("Heating", 1), ("Relay P2", 2))
    assert APPLICATION_A230_1_PROFILE.schedule_times == []


def test_import_service_schema_accepts_circuit_three_and_rejects_unknown() -> None:
    assert IMPORT_SCHEMA({"source": "schedule.heating"})["circuit"] == 1
    assert IMPORT_SCHEMA({"source": "schedule.heating", "circuit": 3})["circuit"] == 3

    with pytest.raises(Exception, match=r"value must be one of \[1, 2, 3\]"):
        IMPORT_SCHEMA({"source": "schedule.heating", "circuit": 4})
