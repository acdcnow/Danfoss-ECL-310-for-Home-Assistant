"""What every entity of the Danfoss ECL 310 integration has in common.

The name of an entity is written in English next to its register, in
``const.py`` or ``applications.py``. That name is the reference for two things:

* the translation key. Home Assistant looks the displayed name up in
  ``translations/<language>.json`` and falls back to the English text.
* the entity id. It stays English in every language, because the dashboards
  that ship with the integration address the entities by id.
"""

from __future__ import annotations

from collections.abc import Mapping
import re
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.entity import Entity
from homeassistant.util import slugify

from .const import GROUP_NAMES

#: A sign in front of a number, as in ``-30°C``. It tells two heat curve points
#: apart, so it must not get lost in the key.
_SIGNS = ((re.compile(r"-(?=\d)"), "minus "), (re.compile(r"\+(?=\d)"), "plus "))


def translation_key_for(name: str) -> str:
    """Derive the translation key from the English name.

    ``Limit: Flow Max`` becomes ``limit_flow_max`` and ``Curve: -30°C`` becomes
    ``curve_minus_30_c``.
    """
    for pattern, word in _SIGNS:
        name = pattern.sub(word, name)
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


class DanfossEntity(Entity):
    """An entity that is named by the translation files."""

    _attr_has_entity_name = True

    def _identify(
        self,
        platform: str,
        entry: ConfigEntry,
        group: str,
        name: str,
        *,
        translation_key: str | None = None,
        translation_placeholders: Mapping[str, str] | None = None,
        entity_id: str | None = None,
    ) -> None:
        """Set the device, the translated name and the English entity id.

        Home Assistant only uses the entity id when it registers an entity for
        the first time. An entity it already knows keeps the id it has. Pass
        ``entity_id`` where the id differs from the device and the name.
        """
        self._attr_device_info = entry.runtime_data.device_info[group]
        self._attr_translation_key = translation_key or translation_key_for(name)
        if translation_placeholders is not None:
            self._attr_translation_placeholders = translation_placeholders
        self.entity_id = entity_id or (
            f"{platform}.{slugify(f'{entry.title} {GROUP_NAMES[group]} {name}')}"
        )

    @property
    def _label(self) -> str:
        """Return the name an error message shows for this entity."""
        name: Any = self.name
        return name if isinstance(name, str) else self.entity_id
