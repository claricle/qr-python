# claricle-qr (Python)

Python bindings for the Claricle QR Code engine — a clean-room
[ISO/IEC 18004](https://www.iso.org/standard/83368.html) QR Code encoder
(QR Code versions 1–40 and Micro QR M1–M4), built with
[PyO3](https://github.com/PyO3/pyo3) + [maturin](https://github.com/PyO3/maturin).

The engine lives in [`claricle/qr-rs`](https://github.com/claricle/qr-rs)
(crate `qr-core`) and lands here as a Cargo git dependency pinned to a
rev; this repository owns only the Python surface and the packaging. The
same engine backs the Ruby (`claricle/qr-ruby`) and TypeScript
(`claricle/qr-ts`) bindings.

## Install

```sh
pip install claricle-qr
```

## Usage

```python
import claricle_qr

qr = claricle_qr.make("HELLO WORLD")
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
qr = claricle_qr.make("https://example.org", error="h")

# fix the symbol version (1-40) and/or data mask (0-7)
qr = claricle_qr.make("HELLO WORLD", error="q", version=2, mask=5)

# add an ECI assignment number (e.g. 26 = UTF-8)
qr = claricle_qr.make("Hello, world", eci=26)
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
micro = claricle_qr.make_micro("12345")
micro.kind         # "micro_qr"
micro.version      # 1 (M1)
micro.width        # 11
micro.error_level  # None (M1 carries no error correction level)

micro = claricle_qr.make_micro("HELLO", error="m", version=2, mask=3)
```

`make_micro(text, error=None, version=None, mask=None)`: `error` is the
error-correction level (`"L"`, `"M"`, `"Q"` or `"H"`; `None` selects the
version default — none for M1, `"L"` for M2–M4); `version` fixes the
symbol version 1–4 (M1–M4); `mask` fixes the data mask 0–3.

### Errors

Every failure from the encoder (unknown error-correction level, invalid
version or mask, data too long, invalid ECI number, ...) raises
`claricle_qr.QrError`, a subclass of `ValueError`:

```python
import claricle_qr

try:
    claricle_qr.make("HELLO WORLD", version=41)
except claricle_qr.QrError as exc:    # also a ValueError
    print(exc)                         # invalid version 41
```

## Python API

| Member | Description |
|---|---|
| `make(text, error="m", version=None, mask=None, eci=None)` | Encode a QR Code; returns `QrCode` |
| `make_micro(text, error=None, version=None, mask=None)` | Encode a Micro QR Code (M1–M4); returns `QrCode` |
| `QrCode.matrix` | `list[list[bool]]`, row-major, `True` = dark; excludes the quiet zone |
| `QrCode.svg(size_mm=32.0, border=None, dark="#000000", light="#ffffff", shape="square")` | SVG document string |
| `QrCode.png(scale=4, border=None, dark=None, light=None)` | PNG bytes (RGBA) |
| `QrCode.version` | Symbol version (1–40 for QR; 1–4 for Micro QR) |
| `QrCode.width`, `QrCode.height` | Module grid size, excluding the quiet zone |
| `QrCode.mask` | Data mask pattern number (0–7 for QR; 0–3 for Micro QR) |
| `QrCode.error_level` | `"L"`, `"M"`, `"Q"` or `"H"`; `None` for Micro QR M1 |
| `QrCode.kind` | `"qr"` or `"micro_qr"` |
| `QrCode.quiet_zone` | Quiet zone width in modules (4 for QR; 2 for Micro QR) |
| `QrCode.module(row, column)` | `True`/`False` in bounds, `None` out of bounds |
| `QrCode.is_dark(row, column)` | `True`/`False`; out-of-bounds reads `False` |
| `QrCode.ascii()`, `str(qr)` | ASCII rendering: `#` dark, `.` light, one line per row |
| `QrError` | Exception raised for encoder/projection failures (subclass of `ValueError`) |

`QrCode` instances are immutable. `matrix`, `module`, `is_dark`,
`ascii`, `svg` and `png` all operate on the module grid *without* the
quiet zone; the projections apply the quiet zone themselves.

## Development

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install maturin pytest
maturin develop            # builds the extension into the venv
python -m pytest -q

cargo fmt --check
cargo clippy --all-targets -- -D warnings
```

`qr-core` is a Cargo git dependency pinned by rev in `Cargo.toml`. To
pick up a newer engine commit, bump the `rev` there (and refresh
`Cargo.lock`).

Reference vectors in `tests/test_reference.py` are cross-checked against
`qr-core`'s `qr_dump` example binary (the Rust oracle).

## License

BSD-2-Clause. Same as the engine.
