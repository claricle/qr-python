"""Explicit segment-mode encoding: Segment constructors and make_*_segments()."""

from __future__ import annotations

import pytest

import eikomatrix_qr


def test_segment_constructors_and_accessors():
    numeric = eikomatrix_qr.Segment.numeric("12345")
    assert numeric.mode == "numeric"
    assert numeric.text == "12345"
    assert numeric.bytes == b"12345"

    alphanumeric = eikomatrix_qr.Segment.alphanumeric("HELLO WORLD")
    assert alphanumeric.mode == "alphanumeric"
    assert alphanumeric.text == "HELLO WORLD"
    assert alphanumeric.bytes == b"HELLO WORLD"

    byte = eikomatrix_qr.Segment.byte(b"\x00\xffab")
    assert byte.mode == "byte"
    assert byte.text == b"\x00\xffab"
    assert byte.bytes == b"\x00\xffab"


def test_byte_modes_accept_str_bytes_and_integer_sequences():
    assert eikomatrix_qr.Segment.byte("12345").bytes == b"12345"
    assert eikomatrix_qr.Segment.byte(b"12345").bytes == b"12345"
    assert eikomatrix_qr.Segment.byte([49, 50, 51]).bytes == b"123"
    assert eikomatrix_qr.Segment.byte((49, 50)).bytes == b"12"

    kanji = eikomatrix_qr.Segment.kanji(bytes([0x93, 0x5F]))
    assert kanji.mode == "kanji"
    assert kanji.bytes == b"\x93\x5f"
    hanzi = eikomatrix_qr.Segment.hanzi([0xB5, 0xE3])
    assert hanzi.mode == "hanzi"
    assert hanzi.bytes == b"\xb5\xe3"


def test_make_segments_encodes_the_given_modes():
    decoded = eikomatrix_qr.make_segments(
        [
            eikomatrix_qr.Segment.numeric("12345"),
            eikomatrix_qr.Segment.alphanumeric("HELLO"),
        ]
    ).decode()
    assert decoded.text == "12345HELLO"
    assert [segment.mode for segment in decoded.segments] == ["numeric", "alphanumeric"]


def test_make_segments_forces_byte_mode_on_numeric_looking_text():
    decoded = eikomatrix_qr.make_segments([eikomatrix_qr.Segment.byte("12345")]).decode()
    assert [segment.mode for segment in decoded.segments] == ["byte"]
    assert decoded.segments[0].text == b"12345"


def test_make_segments_encodes_kanji_and_hanzi_reference_vectors():
    kanji = eikomatrix_qr.make_segments(
        [eikomatrix_qr.Segment.kanji(bytes([0x93, 0x5F]))], version=1, mask=0
    )
    assert kanji.ascii().splitlines()[0] == "#######..###..#######"
    assert kanji.decode().segments[0].bytes == b"\x93\x5f"

    hanzi = eikomatrix_qr.make_segments(
        [eikomatrix_qr.Segment.hanzi(bytes([0xB5, 0xE3]))], version=1, mask=0
    )
    assert hanzi.ascii().splitlines()[0] == "#######....#..#######"
    assert hanzi.decode().segments[0].mode == "hanzi"


def test_make_segments_honours_the_encoding_options():
    qr = eikomatrix_qr.make_segments(
        [eikomatrix_qr.Segment.alphanumeric("HELLO")], error="h", eci=26, fnc1="first"
    )
    assert qr.error_level == "H"
    decoded = qr.decode()
    assert decoded.eci == 26
    assert decoded.fnc1 == "first"


def test_make_segments_rejects_invalid_content_and_arguments():
    with pytest.raises(eikomatrix_qr.QrError, match="invalid character"):
        eikomatrix_qr.make_segments([eikomatrix_qr.Segment.numeric("12A")])
    with pytest.raises(eikomatrix_qr.QrError, match="double-byte pairs"):
        eikomatrix_qr.make_segments([eikomatrix_qr.Segment.kanji(bytes([0x93]))])
    with pytest.raises(TypeError):
        eikomatrix_qr.make_segments(["12345"])
    with pytest.raises(eikomatrix_qr.QrError, match="bytes must contain integers in 0..255"):
        eikomatrix_qr.Segment.byte([256])


def test_make_micro_segments():
    qr = eikomatrix_qr.make_micro_segments([eikomatrix_qr.Segment.numeric("12345")])
    assert qr.kind == "micro_qr"
    assert qr.version == 1
    assert qr.decode().text == "12345"

    with pytest.raises(eikomatrix_qr.QrError):
        eikomatrix_qr.make_micro_segments([eikomatrix_qr.Segment.alphanumeric("HELLO")], version=1)


def test_make_rmqr_segments():
    qr = eikomatrix_qr.make_rmqr_segments(
        [eikomatrix_qr.Segment.alphanumeric("HELLO")], error="h", size="R9x59", fnc1="first"
    )
    assert qr.kind == "rmqr"
    assert (qr.width, qr.height) == (59, 9)
    assert qr.error_level == "H"
    decoded = qr.decode()
    assert decoded.text == "HELLO"
    assert decoded.fnc1 == "first"

    with pytest.raises(eikomatrix_qr.QrError, match="Hanzi mode is not available in rMQR"):
        eikomatrix_qr.make_rmqr_segments([eikomatrix_qr.Segment.hanzi(bytes([0xB5, 0xE3]))])
