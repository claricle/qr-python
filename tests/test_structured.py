"""Structured Append: make_structured() and the Qr::StructuredAppend header."""

from __future__ import annotations

import pytest

import eikomatrix_qr


def test_structured_splits_the_text_across_the_requested_symbols():
    codes = eikomatrix_qr.make_structured("HELLO WORLD", 2)
    assert isinstance(codes, list)
    assert len(codes) == 2
    assert all(isinstance(code, eikomatrix_qr.QrCode) for code in codes)
    assert [code.kind for code in codes] == ["qr", "qr"]
    assert [code.decode().text for code in codes] == ["HELLO ", "WORLD"]


def test_structured_carries_the_header_in_every_symbol():
    codes = eikomatrix_qr.make_structured("HELLO WORLD", 2)
    headers = [code.decode().structured_append for code in codes]
    assert all(isinstance(header, eikomatrix_qr.StructuredAppend) for header in headers)
    assert [header.index for header in headers] == [0, 1]
    assert [header.total for header in headers] == [2, 2]
    assert [header.parity for header in headers] == [32, 32]
    assert repr(headers[0]) == "StructuredAppend(index=0, total=2, parity=32)"


def test_structured_single_symbol():
    codes = eikomatrix_qr.make_structured("HELLO", 1)
    assert len(codes) == 1
    decoded = codes[0].decode()
    assert decoded.text == "HELLO"
    assert decoded.structured_append.total == 1


def test_structured_honours_the_encoding_options():
    codes = eikomatrix_qr.make_structured("HELLO WORLD", 2, error="h", eci=26)
    decoded = codes[0].decode()
    assert codes[0].error_level == "H"
    assert decoded.eci == 26
    assert decoded.structured_append.total == 2


def test_structured_symbol_count_outside_1_to_16():
    with pytest.raises(eikomatrix_qr.QrError, match=r"symbol count 0 is outside 1\.\.=16"):
        eikomatrix_qr.make_structured("x", 0)
    with pytest.raises(eikomatrix_qr.QrError, match=r"symbol count 17 is outside 1\.\.=16"):
        eikomatrix_qr.make_structured("x", 17)


def test_structured_data_does_not_fit_the_fixed_version():
    with pytest.raises(eikomatrix_qr.QrError, match="data does not fit into the symbol"):
        eikomatrix_qr.make_structured("A" * 100, 2, version=1)
