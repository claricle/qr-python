"""Typed usage sample for the claricle_qr stubs; checked with mypy --strict in CI.

Not collected by pytest (the file name does not match the test pattern).
"""

import claricle_qr

qr: claricle_qr.QrCode = claricle_qr.make(
    "HELLO WORLD", error="m", version=None, mask=None, eci=None, fnc1="first"
)
micro: claricle_qr.QrCode = claricle_qr.make_micro("12345")
rmqr: claricle_qr.QrCode = claricle_qr.make_rmqr("HELLO", error="H", size="R7x43")
codes: list[claricle_qr.QrCode] = claricle_qr.make_structured("HELLO WORLD", 2)

numeric = claricle_qr.Segment.numeric("12345")
alphanumeric = claricle_qr.Segment.alphanumeric("HELLO")
raw = claricle_qr.Segment.byte(b"12345")
raw_text = claricle_qr.Segment.byte("12345")
raw_values = claricle_qr.Segment.byte([1, 2, 3])
kanji = claricle_qr.Segment.kanji(b"\x93\x5f")
hanzi = claricle_qr.Segment.hanzi([0xB5, 0xE3])

mode: str = numeric.mode
text: str | bytes = numeric.text
content: bytes = numeric.bytes
segments_qr: claricle_qr.QrCode = claricle_qr.make_segments([numeric, alphanumeric])
segments_micro: claricle_qr.QrCode = claricle_qr.make_micro_segments([numeric])
segments_rmqr: claricle_qr.QrCode = claricle_qr.make_rmqr_segments([alphanumeric], size="R7x43")

decoded: claricle_qr.Decoded = qr.decode()
decoded_text: str = decoded.text
eci: int | None = decoded.eci
fnc1: str | None = decoded.fnc1
header: claricle_qr.StructuredAppend | None = decoded.structured_append
segments: list[claricle_qr.Segment] = decoded.segments

row: bool | None = qr.module(0, 0)
dark: bool = qr.is_dark(0, 0)
matrix: list[list[bool]] = qr.matrix
svg: str = qr.svg(size_mm=32.0, border=None, dark="#000000", light="#ffffff", shape="square")
png: bytes = qr.png(scale=4, border=None, dark=(0, 0, 0, 255), light="#ffffff")

try:
    claricle_qr.make("x", version=41)
except claricle_qr.QrError as exc:
    message: str = str(exc)
