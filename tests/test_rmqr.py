"""rMQR (ISO/IEC 23941): make_rmqr() and the rMQR symbol surface."""

from __future__ import annotations

import pytest

import eikomatrix_qr


def test_rmqr_defaults_pick_the_smallest_fitting_size():
    qr = eikomatrix_qr.make_rmqr("HELLO")
    assert qr.kind == "rmqr"
    assert qr.width == 27
    assert qr.height == 11
    assert qr.version == 10
    assert qr.error_level == "M"


def test_rmqr_fixed_size_by_name_or_dimensions():
    by_name = eikomatrix_qr.make_rmqr("HELLO", size="R7x43")
    by_dims = eikomatrix_qr.make_rmqr("HELLO", size=(7, 43))
    by_list = eikomatrix_qr.make_rmqr("HELLO", size=[7, 43])
    assert (by_name.width, by_name.height, by_name.version) == (43, 7, 0)
    assert (by_dims.width, by_dims.height) == (43, 7)
    assert by_list.ascii() == by_name.ascii()
    assert by_dims.ascii() == by_name.ascii()


def test_rmqr_size_name_is_case_insensitive():
    assert eikomatrix_qr.make_rmqr("HELLO", size="r7x43").width == 43


def test_rmqr_error_correction_level():
    assert eikomatrix_qr.make_rmqr("HELLO", error="h").error_level == "H"
    with pytest.raises(eikomatrix_qr.QrError, match="rMQR supports error-correction levels M and H only"):
        eikomatrix_qr.make_rmqr("HELLO", error="l")


def test_rmqr_eci_and_fnc1_options():
    assert eikomatrix_qr.make_rmqr("HELLO", eci=26).decode().eci == 26
    assert eikomatrix_qr.make_rmqr("HELLO", fnc1="first").decode().fnc1 == "first"


def test_rmqr_decodes_back_to_its_text():
    decoded = eikomatrix_qr.make_rmqr("HELLO").decode()
    assert decoded.text == "HELLO"
    assert [(s.mode, s.text) for s in decoded.segments] == [("alphanumeric", "HELLO")]


def test_rmqr_data_too_long():
    with pytest.raises(eikomatrix_qr.QrError, match="data does not fit into the symbol"):
        eikomatrix_qr.make_rmqr("A" * 500)


def test_rmqr_unknown_size():
    with pytest.raises(eikomatrix_qr.QrError, match="unknown rMQR size"):
        eikomatrix_qr.make_rmqr("HELLO", size="R9x10")
    with pytest.raises(eikomatrix_qr.QrError, match=r"size must be \[height, width\]"):
        eikomatrix_qr.make_rmqr("HELLO", size=(7, 43, 1))
