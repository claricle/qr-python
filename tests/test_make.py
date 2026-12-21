"""QR Code encoding surface: make(), QrCode metadata, matrix access and errors."""

from __future__ import annotations

import pytest

import eikomatrix_qr


def test_module_surface():
    assert eikomatrix_qr.__version__ == "0.1.0"
    assert set(eikomatrix_qr.__all__) == {
        "Decoded",
        "QrCode",
        "QrError",
        "Segment",
        "StructuredAppend",
        "make",
        "make_micro",
        "make_micro_segments",
        "make_rmqr",
        "make_rmqr_segments",
        "make_segments",
        "make_structured",
        "__version__",
    }
    assert issubclass(eikomatrix_qr.QrError, ValueError)


def test_make_defaults():
    qr = eikomatrix_qr.make("HELLO WORLD")
    assert qr.kind == "qr"
    assert qr.version == 1
    assert qr.width == 21
    assert qr.height == 21
    assert qr.mask == 0
    assert qr.error_level == "M"
    assert qr.quiet_zone == 4


def test_make_accepts_text_keyword():
    assert eikomatrix_qr.make(text="HELLO WORLD").version == 1
    assert eikomatrix_qr.make(text="HELLO WORLD", error="m", mask=0).mask == 0


def test_matrix_layout():
    qr = eikomatrix_qr.make("HELLO WORLD")
    matrix = qr.matrix
    assert isinstance(matrix, list)
    assert len(matrix) == qr.height == 21
    for row in matrix:
        assert isinstance(row, list)
        assert len(row) == qr.width == 21
        assert all(isinstance(module, bool) for module in row)
    # Top-left module of a QR symbol is the dark finder-pattern corner.
    assert matrix[0][0] is True
    # Row 7 is the light finder separator.
    assert matrix[7][0] is False


def test_matrix_is_a_fresh_copy():
    qr = eikomatrix_qr.make("HELLO WORLD")
    matrix = qr.matrix
    matrix[0][0] = False
    assert qr.matrix[0][0] is True


def test_matrix_matches_module_and_is_dark():
    qr = eikomatrix_qr.make("https://example.org")
    matrix = qr.matrix
    dark = 0
    for row in range(qr.height):
        for column in range(qr.width):
            expected = matrix[row][column]
            assert qr.module(row, column) is expected
            assert qr.is_dark(row, column) is expected
            dark += expected
    assert dark > 0


def test_module_out_of_bounds():
    qr = eikomatrix_qr.make("HELLO WORLD")
    assert qr.module(-1, 0) is None
    assert qr.module(0, -1) is None
    assert qr.module(qr.height, 0) is None
    assert qr.module(0, qr.width) is None
    assert qr.module(10_000, 10_000) is None
    assert qr.is_dark(-1, 0) is False
    assert qr.is_dark(0, -1) is False
    assert qr.is_dark(qr.height, 0) is False
    assert qr.is_dark(0, qr.width) is False
    assert qr.is_dark(10_000, 10_000) is False


def test_ascii_and_str():
    qr = eikomatrix_qr.make("HELLO WORLD")
    lines = qr.ascii().splitlines()
    assert len(lines) == qr.height
    assert all(len(line) == qr.width for line in lines)
    assert set("".join(lines)) == {"#", "."}
    assert str(qr) == qr.ascii()
    assert lines == [
        "".join("#" if module else "." for module in row) for row in qr.matrix
    ]


def test_repr():
    qr = eikomatrix_qr.make("HELLO WORLD")
    assert repr(qr) == (
        "QrCode(kind='qr', version=1, width=21, height=21, mask=0, error_level='M')"
    )


def test_error_level_case_insensitive():
    for level in ("l", "L", "m", "M", "q", "Q", "h", "H"):
        qr = eikomatrix_qr.make("HELLO WORLD", error=level)
        assert qr.error_level == level.upper()


def test_force_version():
    qr = eikomatrix_qr.make("HELLO WORLD", error="h", version=2)
    assert qr.version == 2
    assert qr.width == 25
    assert qr.height == 25
    assert qr.error_level == "H"


def test_force_mask_changes_the_symbol():
    auto = eikomatrix_qr.make("HELLO WORLD", error="q")
    forced = eikomatrix_qr.make("HELLO WORLD", error="q", mask=7)
    assert forced.mask == 7
    assert forced.matrix != auto.matrix


def test_eci_changes_the_symbol():
    plain = eikomatrix_qr.make("HELLO WORLD")
    eci = eikomatrix_qr.make("HELLO WORLD", eci=26)
    assert eci.version == 1
    assert eci.matrix != plain.matrix


def test_auto_version_grows_with_data():
    small = eikomatrix_qr.make("12345")
    large = eikomatrix_qr.make("12345" * 20)
    assert small.version == 1
    assert small.width == 21
    assert large.version > small.version
    assert large.width == 17 + 4 * large.version
    assert large.height == large.width


def test_qrcode_is_immutable():
    qr = eikomatrix_qr.make("HELLO WORLD")
    with pytest.raises(AttributeError):
        qr.version = 2


def test_unknown_error_level_raises_value_error():
    with pytest.raises(eikomatrix_qr.QrError, match="unknown error correction level") as excinfo:
        eikomatrix_qr.make("HELLO WORLD", error="X")
    assert isinstance(excinfo.value, ValueError)


def test_invalid_version_raises_value_error():
    with pytest.raises(ValueError, match="invalid version 0"):
        eikomatrix_qr.make("HELLO WORLD", version=0)
    with pytest.raises(ValueError, match="invalid version 41"):
        eikomatrix_qr.make("HELLO WORLD", version=41)
    with pytest.raises(ValueError, match="invalid version 300"):
        eikomatrix_qr.make("HELLO WORLD", version=300)
    with pytest.raises(ValueError, match="invalid version -1"):
        eikomatrix_qr.make("HELLO WORLD", version=-1)


def test_invalid_mask_raises_value_error():
    with pytest.raises(ValueError, match="invalid mask 8"):
        eikomatrix_qr.make("HELLO WORLD", mask=8)
    with pytest.raises(ValueError, match="invalid mask 300"):
        eikomatrix_qr.make("HELLO WORLD", mask=300)
    with pytest.raises(ValueError, match="invalid mask -1"):
        eikomatrix_qr.make("HELLO WORLD", mask=-1)


def test_invalid_eci_raises_value_error():
    with pytest.raises(ValueError, match="invalid ECI assignment number 1000000"):
        eikomatrix_qr.make("HELLO WORLD", eci=1_000_000)
    with pytest.raises(ValueError, match="invalid ECI assignment number -1"):
        eikomatrix_qr.make("HELLO WORLD", eci=-1)


def test_data_too_long_raises_value_error():
    with pytest.raises(eikomatrix_qr.QrError, match="data does not fit into the symbol"):
        eikomatrix_qr.make("x" * 100, version=1)
