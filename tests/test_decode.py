"""Decoding surface: QrCode.decode(), Decoded, Segment and FNC1 round-trips."""

from __future__ import annotations

import pytest

import eikomatrix_qr


def test_decode_returns_text_and_segments():
    decoded = eikomatrix_qr.make("HELLO WORLD").decode()
    assert isinstance(decoded, eikomatrix_qr.Decoded)
    assert decoded.text == "HELLO WORLD"
    assert decoded.eci is None
    assert decoded.fnc1 is None
    assert decoded.structured_append is None
    assert len(decoded.segments) == 1
    segment = decoded.segments[0]
    assert isinstance(segment, eikomatrix_qr.Segment)
    assert segment.mode == "alphanumeric"
    assert segment.text == "HELLO WORLD"
    assert repr(decoded) == 'Decoded(text="HELLO WORLD", eci=None, fnc1=None, segments=1)'


def test_decode_micro():
    decoded = eikomatrix_qr.make_micro("12345").decode()
    assert decoded.text == "12345"
    assert [(s.mode, s.text) for s in decoded.segments] == [("numeric", "12345")]


def test_decode_reports_the_eci_assignment_number():
    assert eikomatrix_qr.make("HELLO WORLD", eci=26).decode().eci == 26


def test_decode_byte_segments_are_bytes():
    decoded = eikomatrix_qr.make("日本語").decode()
    segment = decoded.segments[0]
    assert segment.mode == "byte"
    assert isinstance(segment.text, bytes)
    assert segment.text == "日本語".encode()
    assert repr(segment) == "Segment(mode='byte', text=<9 bytes>)"


def test_fnc1_first_position():
    decoded = eikomatrix_qr.make("HELLO WORLD", fnc1="first").decode()
    assert decoded.fnc1 == "first"
    assert decoded.text == "HELLO WORLD"


def test_fnc1_second_position_digits():
    decoded = eikomatrix_qr.make("https://example.org", fnc1="12").decode()
    assert decoded.fnc1 == "12"
    assert decoded.text == "12https://example.org"


def test_fnc1_second_position_letter():
    decoded = eikomatrix_qr.make("https://example.org", fnc1="A").decode()
    assert decoded.fnc1 == "A"
    assert decoded.text == "Ahttps://example.org"


@pytest.mark.parametrize("bad", ["5", "123", "ABC"])
def test_fnc1_rejects_malformed_application_indicators(bad):
    with pytest.raises(eikomatrix_qr.QrError, match="fnc1 must be"):
        eikomatrix_qr.make("x", fnc1=bad)
