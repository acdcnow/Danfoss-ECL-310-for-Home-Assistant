from __future__ import annotations

from typing import Any

import pytest

from danfoss_ecl310.applications import (
    APPLICATION_A230_1_PROFILE,
    APPLICATION_A247_1_PROFILE,
    APPLICATION_P330_7_PROFILE,
)
from danfoss_ecl310.const import NO_SENSOR_RAW, decode_sensor_value


def _temperature(profile: Any, key: str) -> dict[str, Any]:
    return {config["key"]: config for config in profile.sensors_temperature}[key]


@pytest.mark.parametrize(
    "profile",
    [
        APPLICATION_A247_1_PROFILE,
        APPLICATION_P330_7_PROFILE,
        APPLICATION_A230_1_PROFILE,
    ],
)
def test_unconnected_eca_room_sensor_reports_unknown(profile: Any) -> None:
    config = _temperature(profile, "temp_eca_a")

    assert decode_sensor_value(config, NO_SENSOR_RAW) is None


def test_connected_eca_room_sensor_is_decoded() -> None:
    config = _temperature(APPLICATION_A247_1_PROFILE, "temp_eca_a")

    assert decode_sensor_value(config, 2240) == pytest.approx(22.4)


def test_regular_sensors_keep_decoding_values_and_status_codes() -> None:
    outdoor = _temperature(APPLICATION_A247_1_PROFILE, "temp_s1_outdoor")
    assert decode_sensor_value(outdoor, -150) == pytest.approx(-1.5)

    mode = next(
        config
        for config in APPLICATION_A247_1_PROFILE.sensors_status
        if config["key"] == "mode_heating"
    )
    assert decode_sensor_value(mode, 1) == "1"
