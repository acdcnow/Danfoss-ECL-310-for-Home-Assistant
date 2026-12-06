"""The weekly program as Home Assistant sees it.

The controller stores a boundary as HHMM: 06:00 is ``600`` and the end of a day
is ``2400``. Home Assistant shows a time of day, and a time of day has no 24:00,
so the two representations meet here and nowhere else.

Two conventions come from the controller and are kept as they are:

* a period it does not use carries the same start and stop, which the panel
  writes as ``2400`` and ``2400``;
* a stop of midnight is ``2400`` rather than ``0``.

:func:`canonical_period` turns what a table cell shows back into what the
controller stores, so ``00:00``-``00:00`` is a period that runs all day while
``06:00``-``06:00`` leaves the period unused.
"""

from __future__ import annotations

from datetime import time as dt_time
from typing import Final

#: The value the controller uses for the end of a day, and for both boundaries
#: of a period it does not use.
MIDNIGHT: Final = 2400


def to_hhmm(value: dt_time) -> int:
    """Return the HHMM value for a time of day."""
    return value.hour * 100 + value.minute


def to_time(hhmm: int) -> dt_time:
    """Return the time of day for an HHMM value, ``2400`` being midnight."""
    hours, minutes = divmod(hhmm, 100)
    return dt_time(hour=hours % 24, minute=minutes)


def format_hhmm(hhmm: int) -> str:
    """Return ``HH:MM`` for an HHMM value."""
    hours, minutes = divmod(hhmm, 100)
    return f"{hours:02d}:{minutes:02d}"


def is_unused(start: int, stop: int) -> bool:
    """Return whether a period is not programmed.

    A period is unused when both boundaries are equal. A stored start of 2400
    is unused as well: a controller that clears a period leaves it at the end
    of the day instead of at midnight.
    """
    return start == stop or start == MIDNIGHT


def canonical_period(start: int, stop: int) -> tuple[int, int]:
    """Return the two values to store for one period.

    ``00:00`` as a stop means midnight, so a period from midnight to midnight
    spans the whole day. Any other equal pair leaves the period unused.

    Raises :class:`ValueError` when the stop would come before the start: the
    program is one day long, so a period cannot wrap past midnight.
    """
    if start == stop:
        return (0, MIDNIGHT) if start == 0 else (start, stop)
    if stop == 0:
        return start, MIDNIGHT
    if stop < start:
        raise ValueError(f"{format_hhmm(stop)} ends before {format_hhmm(start)}")
    return start, stop


def describe(start: int, stop: int) -> str:
    """Return ``06:00-20:00`` for a programmed period and ``off`` otherwise."""
    if is_unused(start, stop):
        return "off"
    return f"{format_hhmm(start)}-{format_hhmm(stop)}"
