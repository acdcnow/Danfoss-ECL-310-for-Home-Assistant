"""Danfoss ECL 310 device layer.

This module owns everything that knows how the controller is wired: which
register holds what, how a word is decoded, and how to read a group of
registers in as few Modbus requests as possible.

It deliberately knows nothing about Home Assistant. It receives a ``ModbusUnit``
handed out by the ``modbus`` integration and returns plain values, which makes
it testable against the ``modbus_connection`` mock backend with no Home
Assistant and no hardware in the loop.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
import logging
from typing import TYPE_CHECKING, Any

from modbus_connection import ModbusError

from .const import (
    ALARMS_1_16_REGISTER,
    ALARMS_17_32_REGISTER,
    APP_KEY_REGISTER,
    APP_PREFIX_REGISTER,
    APP_SUBTYPE_REGISTER,
    APP_VERSION_REGISTER,
    MAX_BLOCK_LENGTH,
)

if TYPE_CHECKING:
    from modbus_connection import ModbusUnit

_LOGGER = logging.getLogger(__name__)

#: Register spaces the ECL 310 is read from.
INPUT = "input"
HOLDING = "holding"


@dataclass(frozen=True, slots=True)
class RegisterRef:
    """A single register this integration cares about."""

    key: str
    address: int
    space: str
    signed: bool = False
    #: How many consecutive registers the value spans. ``2`` is a 32-bit value
    #: with the high word first, as used by the energy meters.
    length: int = 1


#: The application loaded on the controller, see ``reported_application``.
APPLICATION_REFS = (
    RegisterRef(key="app_prefix", address=APP_PREFIX_REGISTER, space=HOLDING),
    RegisterRef(key="app_key", address=APP_KEY_REGISTER, space=HOLDING),
    RegisterRef(key="app_subtype", address=APP_SUBTYPE_REGISTER, space=HOLDING),
    RegisterRef(key="app_version", address=APP_VERSION_REGISTER, space=HOLDING),
)

#: "Serial high part" and "Serial low part" of the Danfoss communication
#: description, parameters 36 and 37.
SERIAL_REF = RegisterRef(key="serial_number", address=35, space=HOLDING, length=2)

#: The alarms of the controller, see ``active_alarms``.
ALARM_REFS = (
    RegisterRef(key="alarms_1_16", address=ALARMS_1_16_REGISTER, space=HOLDING),
    RegisterRef(key="alarms_17_32", address=ALARMS_17_32_REGISTER, space=HOLDING),
)


def active_alarms(values: Mapping[str, int | None]) -> list[int] | None:
    """Return the numbers of the active alarms, or ``None`` if they are not known.

    Bit 0 of the first register is alarm 1, bit 0 of the second one alarm 17.
    """
    low, high = (values.get(ref.key) for ref in ALARM_REFS)
    if low is None or high is None:
        return None
    bits = high << 16 | low
    return [number for number in range(1, 33) if bits >> (number - 1) & 1]


def serial_unique_id(values: Mapping[str, int | None]) -> str | None:
    """Return the serial number as the id of a controller, if it reported one."""
    serial = values.get(SERIAL_REF.key)
    return str(serial) if serial else None


def decode_signed(word: int) -> int:
    """Decode a raw register as a two's-complement int16."""
    return word - 0x10000 if word > 0x7FFF else word


def decode_words(words: Sequence[int], *, signed: bool = False) -> int:
    """Combine consecutive registers into one value, high word first."""
    value = 0
    for word in words:
        value = (value << 16) | word
    bits = 16 * len(words)
    if signed and bits and value >= 1 << (bits - 1):
        value -= 1 << bits
    return value


def encode_signed(value: int) -> int:
    """Encode a negative value as a two's-complement register word."""
    return value + 0x10000 if value < 0 else value


def build_register_refs(
    configs: Iterable[Mapping[str, Any]], *, keys: Iterable[str] | None = None
) -> list[RegisterRef]:
    """Turn declarative sensor configs into register references.

    ``keys`` limits the result to the named registers.
    """
    wanted = None if keys is None else set(keys)
    return [
        RegisterRef(
            key=config["key"],
            address=config["addr"],
            space=config.get("type", HOLDING),
            signed=bool(config.get("signed", False)),
            length=int(config.get("count", 1)),
        )
        for config in configs
        if wanted is None or config["key"] in wanted
    ]


def plan_block_reads(
    refs: Iterable[RegisterRef],
) -> list[tuple[str, int, list[RegisterRef]]]:
    """Group references into contiguous runs.

    The controller answers one request at a time, so reading five neighbouring
    registers as one block instead of five requests cuts a poll cycle
    substantially. Runs never cross a register space and never exceed
    :data:`~.const.MAX_BLOCK_LENGTH` registers. A multi-register value counts
    with its full length.
    """
    blocks: list[tuple[str, int, list[RegisterRef]]] = []
    for space in (INPUT, HOLDING):
        ordered = sorted(
            (ref for ref in refs if ref.space == space), key=lambda ref: ref.address
        )
        current: list[RegisterRef] = []
        for ref in ordered:
            if current and (
                ref.address != current[-1].address + current[-1].length
                or sum(item.length for item in current) + ref.length
                > MAX_BLOCK_LENGTH
            ):
                blocks.append((space, current[0].address, current))
                current = []
            current.append(ref)
        if current:
            blocks.append((space, current[0].address, current))
    return blocks


class DanfossEcl310:
    """The controller as seen over one Modbus unit.

    Every read and write raises :class:`~modbus_connection.ModbusError` on
    failure; callers decide whether that means "retry later" or "this register
    has no value right now".
    """

    def __init__(self, unit: ModbusUnit) -> None:
        """Bind the device to a Modbus unit."""
        self._unit = unit

    async def async_read_group(
        self, refs: Sequence[RegisterRef]
    ) -> dict[str, int | None]:
        """Read a group of registers, batching contiguous addresses.

        A block that fails leaves its registers at ``None`` rather than
        discarding the whole cycle, so one bad register does not blank every
        entity. If nothing at all answered the first error is re-raised, which
        the coordinator turns into an unavailable device.
        """
        values: dict[str, int | None] = {}
        errors: list[ModbusError] = []
        answered = 0

        for space, address, block in plan_block_reads(refs):
            count = block[-1].address + block[-1].length - address
            try:
                raw = await self._async_read(space, address, count)
            except ModbusError as err:
                _LOGGER.debug("Block read %s@%s failed: %s", space, address, err)
                errors.append(err)
                raw = []

            if len(raw) != count:
                if raw:
                    _LOGGER.warning(
                        "Block read %s@%s returned %s of %s registers",
                        space,
                        address,
                        len(raw),
                        count,
                    )
                for ref in block:
                    values[ref.key] = None
                continue

            answered += 1
            for ref in block:
                start = ref.address - address
                words = raw[start : start + ref.length]
                values[ref.key] = decode_words(words, signed=ref.signed)

        if not answered:
            # Nothing at all came back: the link is down or the controller is
            # silent. Let the coordinator mark the device unavailable.
            if errors:
                raise errors[0]
            raise ModbusError("The controller returned no registers")

        if errors:
            failed = sorted(key for key, value in values.items() if value is None)
            _LOGGER.warning(
                "%s register(s) did not answer this cycle: %s",
                len(failed),
                ", ".join(failed),
            )

        return values

    async def async_write_value(self, address: int, value: int) -> None:
        """Write a single holding register."""
        await self._unit.write_register(address, encode_signed(int(value)))

    async def _async_read(self, space: str, address: int, count: int) -> list[int]:
        """Read ``count`` registers from one space."""
        if space == INPUT:
            return await self._unit.read_input_registers(address, count)
        return await self._unit.read_holding_registers(address, count)
