from __future__ import annotations

import sys
import types
from collections.abc import Iterator
from pathlib import Path
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).parent))

from simulator import SimulatedEcl310, SimulatedNetwork  # noqa: E402

PACKAGE_DIR = (
    Path(__file__).resolve().parents[1] / "custom_components" / "danfoss_ecl310"
)


def _register_package() -> None:
    """Expose the integration submodules without executing __init__.py."""
    package = types.ModuleType("danfoss_ecl310")
    package.__path__ = [str(PACKAGE_DIR)]
    package.__package__ = "danfoss_ecl310"
    sys.modules.setdefault("danfoss_ecl310", package)


_register_package()


HOST = "192.0.2.10"


@pytest.fixture
def network() -> Iterator[SimulatedNetwork]:
    """Replace every Modbus connection of Home Assistant with a simulated one."""
    from homeassistant.components.modbus import connection

    simulated = SimulatedNetwork()
    with patch.object(connection, "ModbusConnection", simulated.connect):
        yield simulated


@pytest.fixture
def controller(network: SimulatedNetwork) -> SimulatedEcl310:
    """Return a P330.7 controller that answers on ``HOST``."""
    simulated = network.controllers[HOST] = SimulatedEcl310()
    return simulated
