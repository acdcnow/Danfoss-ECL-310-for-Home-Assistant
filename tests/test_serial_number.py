from __future__ import annotations

from danfoss_ecl310.device import SERIAL_REF, decode_words, serial_unique_id


def test_serial_number_combines_both_registers() -> None:
    assert (SERIAL_REF.address, SERIAL_REF.length) == (35, 2)
    assert serial_unique_id({SERIAL_REF.key: decode_words([4, 61646])}) == "323790"


def test_missing_serial_number_gives_no_id() -> None:
    for values in ({}, {SERIAL_REF.key: None}, {SERIAL_REF.key: 0}):
        assert serial_unique_id(values) is None
