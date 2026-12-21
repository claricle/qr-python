"""Type stubs for the ``eikomatrix_qr`` extension module.

QR Code (ISO/IEC 18004), Micro QR Code and rMQR (ISO/IEC 23941) encoding
and decoding.

Exported names are also available as attributes of ``eikomatrix_qr``.
"""

import builtins
from typing import Literal, Sequence

__version__: str
__all__: list[str]

ErrorCorrectionLevel = Literal["L", "M", "Q", "H", "l", "m", "q", "h"]
"""An error-correction level, case-insensitive."""

SegmentMode = Literal["numeric", "alphanumeric", "byte", "kanji", "hanzi"]
"""Decoded segment mode."""

ModuleShape = Literal["square", "rounded", "dot"]
"""Module shape drawn by the SVG projection."""

Rgba = tuple[int, int, int] | tuple[int, int, int, int] | str
"""An RGBA colour: 3 or 4 channel values in 0..255, or ``#rrggbb`` / ``#rrggbbaa``."""

RmqrSizeName = Literal[
    "R7x43",
    "R7x59",
    "R7x77",
    "R7x99",
    "R7x139",
    "R9x43",
    "R9x59",
    "R9x77",
    "R9x99",
    "R9x139",
    "R11x27",
    "R11x43",
    "R11x59",
    "R11x77",
    "R11x99",
    "R11x139",
    "R13x27",
    "R13x43",
    "R13x59",
    "R13x77",
    "R13x99",
    "R13x139",
    "R15x43",
    "R15x59",
    "R15x77",
    "R15x99",
    "R15x139",
    "R17x43",
    "R17x59",
    "R17x77",
    "R17x99",
    "R17x139",
]
"""The 32 rMQR symbol size names (height x width in modules)."""

class QrError(ValueError):
    """An error from the eikomatrix-qr encoder, decoder or projection."""

class Segment:
    """A data segment: the typed input for ``make_segments()`` and the
    element type of ``Decoded.segments``."""

    @staticmethod
    def numeric(text: str) -> Segment:
        """A numeric-mode segment (characters 0-9)."""

    @staticmethod
    def alphanumeric(text: str) -> Segment:
        """An alphanumeric-mode segment."""

    @staticmethod
    def byte(data: "builtins.bytes | str | Sequence[int]") -> Segment:
        """A byte-mode segment: bytes, a str (encoded as UTF-8) or integers 0-255."""

    @staticmethod
    def kanji(data: "builtins.bytes | str | Sequence[int]") -> Segment:
        """A Kanji-mode segment carrying Shift JIS double-byte pairs."""

    @staticmethod
    def hanzi(data: "builtins.bytes | str | Sequence[int]") -> Segment:
        """A Hanzi-mode segment carrying GB 2312 double-byte pairs."""

    @property
    def mode(self) -> SegmentMode:
        """Segment mode."""

    @property
    def text(self) -> "str | builtins.bytes":
        """A ``str`` for numeric/alphanumeric segments; raw bytes otherwise."""

    @property
    def bytes(self) -> "builtins.bytes":
        """The segment content as a ``bytes`` object, for every mode."""

class StructuredAppend:
    """The Structured Append header of a decoded symbol."""

    @property
    def index(self) -> int:
        """Zero-based position of this symbol in the sequence."""

    @property
    def total(self) -> int:
        """Total number of symbols in the sequence."""

    @property
    def parity(self) -> int:
        """XOR parity of all bytes of the complete message."""

class Decoded:
    """The decoded payload of a symbol, returned by ``QrCode.decode()``."""

    @property
    def text(self) -> str:
        """The transmitted text."""

    @property
    def segments(self) -> list[Segment]:
        """The decoded data segments in stream order."""

    @property
    def eci(self) -> int | None:
        """The last ECI assignment number encountered, if any."""

    @property
    def fnc1(self) -> str | None:
        """``"first"`` or the Application Indicator for FNC1; ``None`` if absent."""

    @property
    def structured_append(self) -> StructuredAppend | None:
        """The Structured Append header, if any."""

class QrCode:
    """A QR Code, Micro QR Code or rMQR symbol (immutable)."""

    @property
    def version(self) -> int:
        """Symbol version (1-40 for QR; 1-4 for Micro QR; indicator 0-31 for rMQR)."""

    @property
    def error_level(self) -> str | None:
        """``"L"``, ``"M"``, ``"Q"`` or ``"H"``; ``None`` for Micro QR M1."""

    @property
    def mask(self) -> int:
        """Data mask pattern number."""

    @property
    def width(self) -> int:
        """Module grid width, excluding the quiet zone."""

    @property
    def height(self) -> int:
        """Module grid height, excluding the quiet zone."""

    @property
    def quiet_zone(self) -> int:
        """Quiet zone width in modules (4 for QR Code; 2 for Micro QR)."""

    @property
    def kind(self) -> Literal["qr", "micro_qr", "rmqr"]:
        """Symbol family: ``"qr"``, ``"micro_qr"`` or ``"rmqr"``."""

    @property
    def matrix(self) -> list[list[bool]]:
        """The module grid: ``matrix[row][column]``, ``True`` = dark."""

    def module(self, row: int, column: int) -> bool | None:
        """Whether ``(row, column)`` is dark; ``None`` when out of bounds."""

    def is_dark(self, row: int, column: int) -> bool:
        """Whether ``(row, column)`` is dark; out-of-bounds reads are ``False``."""

    def ascii(self) -> str:
        """Compact ASCII rendering: ``#`` dark, ``.`` light, one line per row."""

    def svg(
        self,
        size_mm: float = 32.0,
        border: int | None = None,
        dark: str = "#000000",
        light: str = "#ffffff",
        shape: ModuleShape = "square",
    ) -> str:
        """Render the symbol as an SVG document string."""

    def png(
        self,
        scale: int = 4,
        border: int | None = None,
        dark: Rgba | None = None,
        light: Rgba | None = None,
    ) -> bytes:
        """Render the symbol as an RGBA PNG image."""

    def decode(self) -> Decoded:
        """Decode this symbol back to its payload."""

    def __str__(self) -> str:
        """Same as ``ascii()``."""

def make(
    text: str,
    error: ErrorCorrectionLevel = "m",
    version: int | None = None,
    mask: int | None = None,
    eci: int | None = None,
    fnc1: str | None = None,
) -> QrCode:
    """Encode ``text`` as a QR Code symbol.

    ``fnc1`` is ``"first"`` for FNC1 in first position, or a two-digit
    Application Indicator (``"00"``-``"99"``) / single ASCII letter for
    FNC1 in second position.
    """

def make_micro(
    text: str,
    error: ErrorCorrectionLevel | None = None,
    version: int | None = None,
    mask: int | None = None,
) -> QrCode:
    """Encode ``text`` as a Micro QR Code symbol (M1-M4)."""

def make_rmqr(
    text: str,
    error: Literal["M", "H", "m", "h"] | None = None,
    size: RmqrSizeName | str | tuple[int, int] | list[int] | None = None,
    eci: int | None = None,
    fnc1: str | None = None,
) -> QrCode:
    """Encode ``text`` as an rMQR symbol (ISO/IEC 23941)."""

def make_structured(
    text: str,
    symbols: int,
    error: ErrorCorrectionLevel | None = None,
    version: int | None = None,
    mask: int | None = None,
    eci: int | None = None,
    fnc1: str | None = None,
) -> list[QrCode]:
    """Encode ``text`` as a Structured Append sequence of ``symbols`` (1-16) QR Codes."""

def make_segments(
    segments: Sequence[Segment],
    error: ErrorCorrectionLevel = "m",
    version: int | None = None,
    mask: int | None = None,
    eci: int | None = None,
    fnc1: str | None = None,
) -> QrCode:
    """Encode an explicit list of Segment objects as a QR Code symbol."""

def make_micro_segments(
    segments: Sequence[Segment],
    error: ErrorCorrectionLevel | None = None,
    version: int | None = None,
    mask: int | None = None,
) -> QrCode:
    """Encode an explicit list of Segment objects as a Micro QR Code symbol (M1-M4)."""

def make_rmqr_segments(
    segments: Sequence[Segment],
    error: Literal["M", "H", "m", "h"] | None = None,
    size: RmqrSizeName | str | tuple[int, int] | list[int] | None = None,
    eci: int | None = None,
    fnc1: str | None = None,
) -> QrCode:
    """Encode an explicit list of Segment objects as an rMQR symbol (ISO/IEC 23941)."""
