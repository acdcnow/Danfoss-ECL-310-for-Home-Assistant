"""A simulated ECL 310 that stands in for the Modbus connection."""

from __future__ import annotations

from typing import Any

from modbus_connection import IllegalDataAddressError, ModbusError

SERIAL_NUMBER = 123456789

#: Letter, number, subtype and version as the controller stores them.
APPLICATION_REGISTERS = {
    "a247_1": ("A", 247, 1, 3),
    "p330_7": ("P", 330, 7, 3),
    "a230_1": ("A", 230, 1, 8),
}


class SimulatedEcl310:
    """Registers of one controller.

    Like the real controller it answers both read functions from the same
    registers. A register that was not set holds 0.
    """

    def __init__(self, application: str = "p330_7") -> None:
        self.registers: dict[int, int] = {34: 0x0204, 1023: 0, 1024: 0}
        self.set_application(*APPLICATION_REGISTERS[application])
        self.set_serial_number(SERIAL_NUMBER)
        #: Raised by every request while it is set.
        self.error: ModbusError | None = None
        #: Registers the controller does not know.
        self.refused: set[int] = set()
        self.reads: list[tuple[int, int]] = []
        self.writes: list[tuple[int, int]] = []
        self.open_connections = 0

    def set_application(
        self, letter: str, number: int, subtype: int, version: int
    ) -> None:
        self.registers.update(
            {2059: ord(letter), 2060: number, 2061: subtype, 2062: version << 8}
        )

    def set_serial_number(self, serial_number: int) -> None:
        self.registers[35], self.registers[36] = divmod(serial_number, 0x10000)

    async def read_holding_registers(self, address: int, count: int) -> list[int]:
        self.reads.append((address, count))
        if self.error is not None:
            raise self.error
        block = range(address, address + count)
        if not self.refused.isdisjoint(block):
            raise IllegalDataAddressError()
        return [self.registers.get(register, 0) for register in block]

    read_input_registers = read_holding_registers

    async def write_register(self, address: int, value: int) -> None:
        if self.error is not None:
            raise self.error
        self.registers[address] = value
        self.writes.append((address, value))


class SimulatedNetwork:
    """The controllers that can be reached, by host."""

    def __init__(self) -> None:
        self.controllers: dict[str, SimulatedEcl310] = {}

    def connect(self, params: Any) -> SimulatedConnection:
        """Stand in for the class that opens a Modbus connection."""
        return SimulatedConnection(self.controllers[params.host])


class SimulatedConnection:
    """An open connection to one controller."""

    def __init__(self, controller: SimulatedEcl310) -> None:
        self._controller = controller
        self.connected = True
        controller.open_connections += 1

    def for_unit(self, unit_id: int) -> SimulatedEcl310:
        assert unit_id == 254
        return self._controller

    async def close(self) -> None:
        self.connected = False
        self._controller.open_connections -= 1
