from __future__ import annotations

import asyncio
import json
from datetime import timedelta
from types import SimpleNamespace
from typing import Any

from danfoss_ecl310.device import RegisterRef
from danfoss_ecl310.diagnostics import async_get_config_entry_diagnostics


def _group(refs: list[RegisterRef], data: dict[str, int | None] | None) -> Any:
    return SimpleNamespace(
        refs=tuple(refs),
        data=data,
        last_update_success=data is not None,
        update_interval=timedelta(seconds=30),
    )


def _diagnostics(schedule: Any = None) -> dict[str, Any]:
    entry = SimpleNamespace(
        data={
            "host": "192.0.2.10",
            "port": 502,
            "name": "Holiday home",
            "application": "p330_7",
        },
        runtime_data=SimpleNamespace(
            status=_group(
                [
                    RegisterRef("mode_circuit_1", 4200, "input"),
                    RegisterRef("missing", 4100, "input"),
                ],
                {"mode_circuit_1": 1, "missing": None},
            ),
            temperature=_group([], {}),
            settings=_group(
                [RegisterRef("system_serial_number", 10, "holding", length=2)],
                {"system_serial_number": 123456789},
            ),
            alarms=_group(
                [RegisterRef("alarms_1_16", 1024, "holding")], {"alarms_1_16": 0}
            ),
            schedule=schedule,
        ),
    )
    return asyncio.run(async_get_config_entry_diagnostics(None, entry))


def test_diagnostics_list_raw_register_values() -> None:
    result = _diagnostics()

    assert result["application"] == "p330_7"
    assert result["groups"]["status"] == {
        "last_update_success": True,
        "interval": 30.0,
        "registers": [
            {"address": 4100, "space": "input", "key": "missing", "raw": None},
            {"address": 4200, "space": "input", "key": "mode_circuit_1", "raw": 1},
        ],
    }
    assert result["groups"]["alarms"]["registers"][0]["raw"] == 0
    assert "schedule" not in result["groups"]


def test_diagnostics_hold_nothing_that_identifies_the_installation() -> None:
    text = json.dumps(_diagnostics())

    for private in ("192.0.2.10", "Holiday home", "123456789"):
        assert private not in text


def test_diagnostics_work_before_the_first_answer() -> None:
    schedule = _group([RegisterRef("sched", 3109, "holding")], None)

    group = _diagnostics(schedule)["groups"]["schedule"]
    assert group["last_update_success"] is False
    assert group["registers"][0]["raw"] is None
