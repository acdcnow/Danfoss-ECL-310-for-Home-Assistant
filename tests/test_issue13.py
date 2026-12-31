from __future__ import annotations

from datetime import time
from typing import Any

import pytest

from danfoss_ecl310.applications import (
    APPLICATION_A230_1_PROFILE,
    APPLICATION_A247_1_PROFILE,
)
from danfoss_ecl310.weekly import (
    canonical_period,
    describe,
    is_unused,
    to_time,
)


def _config_by_key(configs: list[dict[str, Any]], key: str) -> dict[str, Any]:
    return {config["key"]: config for config in configs}[key]


@pytest.mark.parametrize(
    "profile",
    [APPLICATION_A247_1_PROFILE, APPLICATION_A230_1_PROFILE],
)
def test_return_limit_active_is_scaled_in_hundredths(profile: Any) -> None:
    config = _config_by_key(profile.sensors_temperature, "temp_return_limit_active")

    assert config["scale"] == 0.01
    assert config["precision"] == 1
    assert 5000 * config["scale"] == pytest.approx(50.0)


def test_a247_1_does_not_expose_parameters_of_other_applications() -> None:
    keys = {config["key"] for config in APPLICATION_A247_1_PROFILE.numbers}

    assert keys.isdisjoint(
        {"conf_curve_y_low", "conf_curve_y_high", "conf_dhw_adapt_time"}
    )
    assert len(APPLICATION_A247_1_PROFILE.numbers) == 53


@pytest.mark.parametrize(
    ("start", "stop", "expected", "description"),
    [
        (0, 0, (0, 2400), "00:00-24:00"),
        (600, 600, (600, 600), "off"),
        (600, 2000, (600, 2000), "06:00-20:00"),
        (2200, 0, (2200, 2400), "22:00-24:00"),
        (2400, 2400, (2400, 2400), "off"),
    ],
)
def test_weekly_period_storage_and_description(
    start: int,
    stop: int,
    expected: tuple[int, int],
    description: str,
) -> None:
    canonical = canonical_period(start, stop)

    assert canonical == expected
    assert describe(*canonical) == description
    assert is_unused(*canonical) is (description == "off")


def test_weekly_period_rejects_stop_before_start() -> None:
    with pytest.raises(ValueError):
        canonical_period(2200, 600)


def test_weekly_midnight_maps_back_to_midnight() -> None:
    assert to_time(2400) == time(0, 0)
