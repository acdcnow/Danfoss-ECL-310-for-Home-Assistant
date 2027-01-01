from __future__ import annotations

import asyncio

from danfoss_ecl310.device import (
    ALARM_REFS,
    DanfossEcl310,
    active_alarms,
    plan_block_reads,
)


class _Unit:
    """A controller that holds the two alarm registers."""

    def __init__(self, registers: dict[int, int]) -> None:
        self.registers = registers
        self.requests: list[tuple[int, int]] = []

    async def read_holding_registers(self, address: int, count: int) -> list[int]:
        self.requests.append((address, count))
        return [self.registers[address + offset] for offset in range(count)]


def _alarms(registers: dict[int, int]) -> list[int] | None:
    device = DanfossEcl310(_Unit(registers))
    return active_alarms(asyncio.run(device.async_read_group(ALARM_REFS)))


def test_no_alarm() -> None:
    assert _alarms({1023: 0, 1024: 0}) == []


def test_every_bit_has_its_number() -> None:
    # Parameter 1025 (address 1024) holds alarms 1 to 16, 1024 holds 17 to 32.
    for number in range(1, 17):
        assert _alarms({1023: 0, 1024: 1 << (number - 1)}) == [number]
        assert _alarms({1023: 1 << (number - 1), 1024: 0}) == [number + 16]


def test_several_alarms_are_listed_in_order() -> None:
    assert _alarms({1023: 0x8002, 1024: 0x8001}) == [1, 16, 18, 32]


def test_a_missing_register_is_not_reported_as_no_alarm() -> None:
    assert active_alarms({}) is None
    assert active_alarms({"alarms_1_16": 0, "alarms_17_32": None}) is None
    assert active_alarms({"alarms_1_16": None, "alarms_17_32": 1}) is None


def test_the_alarms_cost_one_request() -> None:
    assert len(plan_block_reads(ALARM_REFS)) == 1
    unit = _Unit({1023: 0, 1024: 0})
    asyncio.run(DanfossEcl310(unit).async_read_group(ALARM_REFS))
    assert unit.requests == [(1023, 2)]
