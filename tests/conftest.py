from __future__ import annotations

import sys
import types
from pathlib import Path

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
