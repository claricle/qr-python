# eikomatrix-qr (Python)

Python bindings for the Claricle QR Code engine — a clean-room
[ISO/IEC 18004](https://www.iso.org/standard/83368.html) QR Code encoder
and decoder (QR Code versions 1–40, Micro QR M1–M4, and
[ISO/IEC 23941](https://www.iso.org/standard/80985.html) rMQR), built with
[PyO3](https://github.com/PyO3/pyo3) + [maturin](https://github.com/PyO3/maturin).

The engine lives in [`eikomatrix/eikomatrix-qr`](https://github.com/eikomatrix/eikomatrix-qr)
(crate `eikomatrix-qr`, published on crates.io) and lands here as a Cargo
dependency; this repository owns only the Python surface and the packaging. The
same engine backs the Ruby (`eikomatrix/eikomatrix-qr-ruby`) and TypeScript
(`eikomatrix/eikomatrix-qr-ts`) bindings.

## Install

```sh
pip install eikomatrix-qr
```

## Usage

```python
import eikomatrix_qr

qr = eikomatrix_qr.make("HELLO WORLD")
qr.version        # 1
qr.width          # 21 (modules, excluding the quiet zone)
qr.height         # 21
qr.mask           # 0 (data mask pattern)
qr.error_level    # "M"
qr.quiet_zone     # 4 (modules)

qr.matrix         # list[list[bool]]: True = dark module
qr.module(0, 0)   # True (in-bounds); None when out of bounds
qr.is_dark(0, 0)  # True (out-of-bounds reads are False)
print(qr)         # ASCII matrix: '#' dark, '.' light, one line per row
```

### Options

```python
# error-correction level "L" / "M" / "Q" / "H" (case-insensitive; default "m")
qr = eikomatrix_qr.make("https://example.org", error="h")

# fix the symbol version (1-40) and/or data mask (0-7)
qr = eikomatrix_qr.make("HELLO WORLD", error="q", version=2, mask=5)

# add an ECI assignment number (e.g. 26 = UTF-8)
qr = eikomatrix_qr.make("Hello, world", eci=26)

# FNC1 in first position, or in second position with an Application
# Indicator ("00"-"99" or a single ASCII letter)
gs1 = eikomatrix_qr.make("0104012345678901", fnc1="first")
aim = eikomatrix_qr.make("https://example.org", fnc1="12")
```

### SVG output

```python
svg = qr.svg()
svg = qr.svg(size_mm=64.0, border=2, dark="#1d4ed8", light="#ffffff", shape="rounded")
```

`size_mm` is the output width in millimetres (default 32.0); the height
follows the symbol's aspect ratio. `border` overrides the quiet zone in
modules (default: the symbol's quiet zone). `dark` / `light` are
foreground/background colours (`#000000` / `#ffffff`). `shape` is
`"square"` (default), `"rounded"` or `"dot"`.

### PNG output

```python
png = qr.png()
png = qr.png(scale=8, border=4, dark=(0, 0, 0, 255), light="#ffffff")
```

Returns the PNG file bytes: an 8-bit RGBA image with `scale` pixels per
module (default 4). `border` overrides the quiet zone in modules
(default: the symbol's quiet zone). `dark` / `light` are RGBA colours,
given either as a tuple of 3 or 4 integers (0–255) or as a
`#rrggbb` / `#rrggbbaa` hex string (default: opaque black / opaque white).

### Micro QR

```python
micro = eikomatrix_qr.make_micro("12345")
micro.kind         # "micro_qr"
micro.version      # 1 (M1)
micro.width        # 11
micro.error_level  # None (M1 carries no error correction level)

micro = eikomatrix_qr.make_micro("HELLO", error="m", version=2, mask=3)
```

`make_micro(text, error=None, version=None, mask=None)`: `error` is the
error-correction level (`"L"`, `"M"`, `"Q"` or `"H"`; `None` selects the
version default — none for M1, `"L"` for M2–M4); `version` fixes the
symbol version 1–4 (M1–M4); `mask` fixes the data mask 0–3.

### rMQR

```python
rmqr = eikomatrix_qr.make_rmqr("HELLO")
rmqr.kind         # "rmqr"
rmqr.width        # 27 (the smallest-area size that fits)
rmqr.height       # 11
rmqr.version      # 10 (the rMQR version indicator, 0-31)

rmqr = eikomatrix_qr.make_rmqr("HELLO", error="h", size="R7x43")
rmqr = eikomatrix_qr.make_rmqr("HELLO", size=(9, 59))   # same as "R9x59"
```

`make_rmqr(text, error=None, size=None, eci=None, fnc1=None)`: `error` is
`"M"` (default) or `"H"`; `size` is an rMQR size name such as `"R7x43"`
or a `(height, width)` sequence; without it the smallest-area size that
fits is chosen. `eci` and `fnc1` work as for `make`.

### Structured Append

```python
codes = eikomatrix_qr.make_structured("A" * 100, 3)
len(codes)                              # 3 (each a QrCode)
codes[0].decode().structured_append.index  # 0
codes[0].decode().structured_append.total  # 3
```

`make_structured(text, symbols, error=None, version=None, mask=None,
eci=None, fnc1=None)` splits `text` across `symbols` (1–16) symbols and
returns a list of `QrCode`.

### Segment-mode encoding

`make_segments(segments, error="m", version=None, mask=None, eci=None,
fnc1=None)` encodes an explicit list of `Segment` objects in the given
modes instead of letting the encoder pick modes automatically:

```python
numeric = eikomatrix_qr.Segment.numeric("12345")       # digits 0-9
alphanumeric = eikomatrix_qr.Segment.alphanumeric("HELLO")
byte = eikomatrix_qr.Segment.byte(b"12345")            # bytes, str or [0..255]
kanji = eikomatrix_qr.Segment.kanji(b"\x93\x5f")       # Shift JIS pairs
hanzi = eikomatrix_qr.Segment.hanzi([0xB5, 0xE3])      # GB 2312 pairs

numeric.mode    # "numeric"
numeric.text    # "12345"
numeric.bytes   # b"12345"

qr = eikomatrix_qr.make_segments([numeric, alphanumeric])
qr.decode().text  # "12345HELLO"
```

`make_micro_segments(segments, error=None, version=None, mask=None)` and
`make_rmqr_segments(segments, error=None, size=None, eci=None, fnc1=None)`
take the same segment list for Micro QR Code and rMQR. Segment content is
validated when encoding: a character outside the segment's mode or an
odd-length Kanji/Hanzi byte pair raises `QrError`.

### Decoding

```python
decoded = eikomatrix_qr.make("HELLO WORLD").decode()
decoded.text               # "HELLO WORLD"
decoded.eci                # None (the last ECI assignment number, if any)
decoded.fnc1               # None ("first", or the Application Indicator)
decoded.structured_append  # None (a StructuredAppend, or None)
decoded.segments           # [Segment(mode='alphanumeric', text='HELLO WORLD')]
```

`QrCode.decode()` decodes a QR Code, Micro QR Code or rMQR symbol back to
a `Decoded` object. Each `Segment` has `mode` (`"numeric"`,
`"alphanumeric"`, `"byte"`, `"kanji"` or `"hanzi"`) and `text`: a `str`
for numeric and alphanumeric segments, the raw `bytes` for byte, kanji
and hanzi segments. A `StructuredAppend` exposes `index` (zero-based
position in the sequence), `total` (sequence length) and `parity` (the
XOR parity byte of the complete message).

### Errors

Every failure from the encoder (unknown error-correction level, invalid
version or mask, data too long, invalid ECI number, ...) raises
`eikomatrix_qr.QrError`, a subclass of `ValueError`:

```python
import eikomatrix_qr

try:
    eikomatrix_qr.make("HELLO WORLD", version=41)
except eikomatrix_qr.QrError as exc:    # also a ValueError
    print(exc)                         # invalid version 41
```

## Python API

| Member | Description |
|---|---|
| `make(text, error="m", version=None, mask=None, eci=None, fnc1=None)` | Encode a QR Code; returns `QrCode` |
| `make_micro(text, error=None, version=None, mask=None)` | Encode a Micro QR Code (M1–M4); returns `QrCode` |
| `make_rmqr(text, error=None, size=None, eci=None, fnc1=None)` | Encode an rMQR symbol; returns `QrCode` |
| `make_structured(text, symbols, error=None, version=None, mask=None, eci=None, fnc1=None)` | Encode a Structured Append sequence; returns `list[QrCode]` |
| `make_segments(segments, error="m", version=None, mask=None, eci=None, fnc1=None)` | Encode an explicit list of `Segment` objects; returns `QrCode` |
| `make_micro_segments(segments, error=None, version=None, mask=None)` | Encode a Micro QR Code from `Segment` objects; returns `QrCode` |
| `make_rmqr_segments(segments, error=None, size=None, eci=None, fnc1=None)` | Encode an rMQR symbol from `Segment` objects; returns `QrCode` |
| `Segment.numeric`, `.alphanumeric`, `.byte`, `.kanji`, `.hanzi` | Segment constructors for `make_*_segments()` |
| `QrCode.decode()` | Decode the symbol back to a `Decoded` |
| `QrCode.matrix` | `list[list[bool]]`, row-major, `True` = dark; excludes the quiet zone |
| `QrCode.svg(size_mm=32.0, border=None, dark="#000000", light="#ffffff", shape="square")` | SVG document string |
| `QrCode.png(scale=4, border=None, dark=None, light=None)` | PNG bytes (RGBA) |
| `QrCode.version` | Symbol version (1–40 for QR; 1–4 for Micro QR; indicator 0–31 for rMQR) |
| `QrCode.width`, `QrCode.height` | Module grid size, excluding the quiet zone |
| `QrCode.mask` | Data mask pattern number (0–7 for QR; 0–3 for Micro QR) |
| `QrCode.error_level` | `"L"`, `"M"`, `"Q"` or `"H"`; `None` for Micro QR M1 |
| `QrCode.kind` | `"qr"`, `"micro_qr"` or `"rmqr"` |
| `QrCode.quiet_zone` | Quiet zone width in modules (4 for QR; 2 for Micro QR) |
| `QrCode.module(row, column)` | `True`/`False` in bounds, `None` out of bounds |
| `QrCode.is_dark(row, column)` | `True`/`False`; out-of-bounds reads `False` |
| `QrCode.ascii()`, `str(qr)` | ASCII rendering: `#` dark, `.` light, one line per row |
| `Decoded.text`, `.eci`, `.fnc1`, `.segments`, `.structured_append` | Decoded payload |
| `Segment.mode`, `.text`, `.bytes` | Segment mode and content (`str` or `bytes`, and raw `bytes`) |
| `StructuredAppend.index`, `.total`, `.parity` | Structured Append header |
| `QrError` | Exception raised for encoder/projection/decoder failures (subclass of `ValueError`) |

`QrCode` instances are immutable. `matrix`, `module`, `is_dark`,
`ascii`, `svg` and `png` all operate on the module grid *without* the
quiet zone; the projections apply the quiet zone themselves.

## Typing

The package ships PEP 561 type information (`python/eikomatrix_qr/py.typed`
and `__init__.pyi`), so mypy and pyright see the full API, including
`Literal` types for error-correction levels, `Segment.mode`, module shapes
and the 32 rMQR size names.

```sh
mypy --strict your_script.py
```

## Development

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install maturin pytest mypy
maturin develop            # builds the extension into the venv
python -m pytest -q
mypy --strict tests/typecheck_usage.py   # checks the shipped stub

cargo fmt --check
cargo clippy --all-targets -- -D warnings
```

Layout: the Rust extension crate is `src/lib.rs`; `python/eikomatrix_qr/`
holds the package `__init__.py`, the type stub `__init__.pyi` and the
`py.typed` marker (maturin's mixed source layout, `python-source =
"python"`), and the compiled extension is placed inside the package at
build time.

`eikomatrix-qr` is a crates.io dependency in `Cargo.toml`. To pick up a newer
engine release, bump the version there (and refresh `Cargo.lock`).

Reference vectors in `tests/test_reference.py` are cross-checked against
`eikomatrix-qr`'s `qr_dump` example binary (the Rust oracle).

## License

BSD-2-Clause. Same as the engine.
