"""Typed usage sample for the eikomatrix_qr stubs; checked with mypy --strict in CI.

Not collected by pytest (the file name does not match the test pattern).
"""

import eikomatrix_qr

qr: eikomatrix_qr.QrCode = eikomatrix_qr.make(
    "HELLO WORLD", error="m", version=None, mask=None, eci=None, fnc1="first"
)
micro: eikomatrix_qr.QrCode = eikomatrix_qr.make_micro("12345")
rmqr: eikomatrix_qr.QrCode = eikomatrix_qr.make_rmqr("HELLO", error="H", size="R7x43")
codes: list[eikomatrix_qr.QrCode] = eikomatrix_qr.make_structured("HELLO WORLD", 2)

numeric = eikomatrix_qr.Segment.numeric("12345")
alphanumeric = eikomatrix_qr.Segment.alphanumeric("HELLO")
raw = eikomatrix_qr.Segment.byte(b"12345")
raw_text = eikomatrix_qr.Segment.byte("12345")
raw_values = eikomatrix_qr.Segment.byte([1, 2, 3])
kanji = eikomatrix_qr.Segment.kanji(b"\x93\x5f")
hanzi = eikomatrix_qr.Segment.hanzi([0xB5, 0xE3])

mode: str = numeric.mode
text: str | bytes = numeric.text
content: bytes = numeric.bytes
segments_qr: eikomatrix_qr.QrCode = eikomatrix_qr.make_segments([numeric, alphanumeric])
segments_micro: eikomatrix_qr.QrCode = eikomatrix_qr.make_micro_segments([numeric])
segments_rmqr: eikomatrix_qr.QrCode = eikomatrix_qr.make_rmqr_segments([alphanumeric], size="R7x43")

decoded: eikomatrix_qr.Decoded = qr.decode()
decoded_text: str = decoded.text
eci: int | None = decoded.eci
fnc1: str | None = decoded.fnc1
header: eikomatrix_qr.StructuredAppend | None = decoded.structured_append
segments: list[eikomatrix_qr.Segment] = decoded.segments

row: bool | None = qr.module(0, 0)
dark: bool = qr.is_dark(0, 0)
matrix: list[list[bool]] = qr.matrix
svg: str = qr.svg(size_mm=32.0, border=None, dark="#000000", light="#ffffff", shape="square")
png: bytes = qr.png(scale=4, border=None, dark=(0, 0, 0, 255), light="#ffffff")

try:
    eikomatrix_qr.make("x", version=41)
except eikomatrix_qr.QrError as exc:
    message: str = str(exc)
