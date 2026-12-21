"""Micro QR entry point: make_micro() and the micro symbol surface."""

from __future__ import annotations

import struct

import pytest

import eikomatrix_qr

# qr_dump --micro "12345" -> micro version=1 ec=None mask=2 size=11
MICRO_12345 = """\
#######.#.#
#.....#.##.
#.###.#.#..
#.###.#....
#.###.#.###
#.....#..##
#######.#..
.........##
##..###..##
.#.#...##..
####.....##
"""

# qr_dump --micro --version 2 --ec M "HELLO" -> micro version=2 ec=Some(M) mask=3 size=13
MICRO_HELLO_V2M = """\
#######.#.#.#
#.....#..#...
#.###.#.#####
#.###.#..##.#
#.###.#.#..#.
#.....#..#..#
#######..####
........##...
###.#...#..##
.#.###.######
#.#.#.#....##
.#.#.#.#.###.
###..#...###.
"""


def test_micro_defaults_match_oracle():
    qr = eikomatrix_qr.make_micro("12345")
    assert qr.kind == "micro_qr"
    assert qr.version == 1
    assert qr.width == 11
    assert qr.height == 11
    assert qr.mask == 2
    assert qr.error_level is None
    assert qr.quiet_zone == 2
    assert qr.ascii() == MICRO_12345
    assert repr(qr) == (
        "QrCode(kind='micro_qr', version=1, width=11, height=11, mask=2, error_level=None)"
    )


def test_micro_forced_version_and_level_match_oracle():
    qr = eikomatrix_qr.make_micro("HELLO", error="m", version=2)
    assert (qr.version, qr.width, qr.mask, qr.error_level) == (2, 13, 3, "M")
    assert qr.ascii() == MICRO_HELLO_V2M


def test_micro_level_l_matches_oracle():
    # qr_dump --micro --ec l "12345" -> micro version=2 ec=Some(L) mask=0 size=13
    qr = eikomatrix_qr.make_micro("12345", error="L")
    assert (qr.version, qr.width, qr.mask, qr.error_level) == (2, 13, 0, "L")


def test_micro_mask_forcing():
    qr = eikomatrix_qr.make_micro("12345", mask=0)
    assert qr.mask == 0
    assert qr.version == 1
    assert qr.error_level is None


def test_micro_q_level_on_version4():
    # qr_dump --micro --version 4 --ec q "12345" -> micro version=4 ec=Some(Q) mask=0 size=17
    qr = eikomatrix_qr.make_micro("12345", error="q", version=4)
    assert (qr.version, qr.width, qr.mask, qr.error_level) == (4, 17, 0, "Q")


def test_micro_matrix_and_ascii():
    qr = eikomatrix_qr.make_micro("12345")
    matrix = qr.matrix
    assert len(matrix) == qr.height
    assert all(len(row) == qr.width for row in matrix)
    assert qr.module(0, 0) is True
    assert qr.module(-1, 0) is None
    assert qr.is_dark(0, 0) is True
    lines = qr.ascii().splitlines()
    assert lines == ["".join("#" if m else "." for m in row) for row in matrix]


def test_micro_projections_use_the_micro_quiet_zone():
    qr = eikomatrix_qr.make_micro("12345")
    # quiet zone 2 on each side: 11 + 2 * 2 = 15 modules.
    svg = qr.svg()
    assert svg.startswith("<svg")
    assert 'viewBox="0 0 15 15"' in svg
    png = qr.png()
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    width, height = struct.unpack(">II", png[16:24])
    # (11 modules + 2 * 2 quiet zone) * 4 px per module.
    assert (width, height) == (15 * 4, 15 * 4)


def test_micro_invalid_options_raise_value_error():
    with pytest.raises(ValueError, match="invalid version 5"):
        eikomatrix_qr.make_micro("12345", version=5)
    with pytest.raises(ValueError, match="invalid mask 4"):
        eikomatrix_qr.make_micro("12345", mask=4)
    with pytest.raises(ValueError, match="unknown error correction level"):
        eikomatrix_qr.make_micro("12345", error="Z")
    with pytest.raises(ValueError, match="not available for Micro QR M2"):
        eikomatrix_qr.make_micro("12345", error="q", version=2)


def test_micro_data_too_long_raises_value_error():
    with pytest.raises(eikomatrix_qr.QrError, match="data does not fit into the symbol"):
        eikomatrix_qr.make_micro("x" * 100)
