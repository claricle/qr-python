"""Reference vectors cross-checked against eikomatrix-qr's `qr_dump` oracle.

Every expected matrix below was produced by the `qr_dump` example binary of
eikomatrix/eikomatrix-qr at the pinned rev with the flags named in the test (`#` dark,
`.` light, one line per row).
"""

from __future__ import annotations

import eikomatrix_qr

# qr_dump --ec M --mask 0 "HELLO WORLD"  (identical to the default encoding)
HELLO_WORLD_MASK0 = """\
#######...#.#.#######
#.....#.###...#.....#
#.###.#...#.#.#.###.#
#.###.#...#.#.#.###.#
#.###.#.#.###.#.###.#
#.....#..###..#.....#
#######.#.#.#.#######
.....................
#.#.#.#..#..#...#..#.
.####...#..#....#...#
...#######.#..#.##...
####.#.##..###.#.###.
.#..####.#.#..###.#.#
........#.#...#...#.#
#######.....#..#.##..
#.....#..##...##.#...
#.###.#.##..#.#######
#.###.#...##.#.#...#.
#.###.#.####.###.#..#
#.....#....###...#.##
#######.##.#.###....#
"""

# qr_dump --ec Q --mask 7 "HELLO WORLD"
HELLO_WORLD_Q_MASK7 = """\
#######.##....#######
#.....#...##..#.....#
#.###.#.#...#.#.###.#
#.###.#.#.....#.###.#
#.###.#.......#.###.#
#.....#.#.##..#.....#
#######.#.#.#.#######
........#.#..........
.#.#.####..#####.##.#
.#......####....#...#
.######..#...##..#.#.
.#..#..##.#..###..###
#...#.#.#.###.###.#.#
........####.##.#.###
#######.#.##..##..#.#
#.....#.##.##.##.#...
#.###.#......###.##.#
#.###.#.##...###.#.##
#.###.#....#.###.#..#
#.....#.#..##...##..#
#######......#.#.#...
"""


def test_hello_world_default_matches_oracle():
    qr = eikomatrix_qr.make("HELLO WORLD")
    assert (qr.version, qr.mask, qr.error_level, qr.width, qr.height) == (
        1,
        0,
        "M",
        21,
        21,
    )
    assert qr.ascii() == HELLO_WORLD_MASK0
    assert str(qr) == HELLO_WORLD_MASK0


def test_forced_mask_zero_reproduces_the_default():
    qr = eikomatrix_qr.make("HELLO WORLD", error="m", mask=0)
    assert qr.ascii() == HELLO_WORLD_MASK0
    assert qr.matrix == eikomatrix_qr.make("HELLO WORLD").matrix


def test_forced_q_mask7_matches_oracle():
    # qr_dump --ec Q --mask 7 "HELLO WORLD" -> version=1 ec=Q mask=7 size=21
    qr = eikomatrix_qr.make("HELLO WORLD", error="q", mask=7)
    assert (qr.version, qr.mask, qr.error_level, qr.width) == (1, 7, "Q", 21)
    assert qr.ascii() == HELLO_WORLD_Q_MASK7


def test_forced_h_version2_matches_oracle():
    # qr_dump --ec H --version 2 "HELLO WORLD" -> version=2 ec=H mask=5 size=25
    qr = eikomatrix_qr.make("HELLO WORLD", error="h", version=2)
    assert (qr.version, qr.mask, qr.error_level, qr.width) == (2, 5, "H", 25)
    assert qr.width == 17 + 4 * qr.version


def test_forced_version3_matches_oracle():
    # qr_dump --version 3 "HELLO WORLD" -> version=3 ec=M mask=4 size=29
    qr = eikomatrix_qr.make("HELLO WORLD", version=3)
    assert (qr.version, qr.mask, qr.error_level, qr.width) == (3, 4, "M", 29)


def test_eci_matches_oracle():
    # qr_dump --eci 26 "HELLO WORLD" -> version=1 ec=M mask=0 size=21
    qr = eikomatrix_qr.make("HELLO WORLD", eci=26)
    assert (qr.version, qr.mask, qr.error_level, qr.width) == (1, 0, "M", 21)
    assert qr.ascii() != HELLO_WORLD_MASK0
