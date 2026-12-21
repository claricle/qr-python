"""SVG and PNG projections."""

from __future__ import annotations

import struct
import zlib

import pytest

import eikomatrix_qr


@pytest.fixture(scope="module")
def qr():
    return eikomatrix_qr.make("HELLO WORLD")


def decode_rgba_png(data: bytes):
    """Parse the PNG produced by eikomatrix-qr: 8-bit RGBA, filter type None rows.

    Returns `(width, height, rows)` where each row is the raw RGBA bytes of
    one scanline.
    """
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    position = 8
    idat = bytearray()
    width = height = None
    while position < len(data):
        length = struct.unpack(">I", data[position : position + 4])[0]
        kind = data[position + 4 : position + 8]
        payload = data[position + 8 : position + 8 + length]
        position += 12 + length
        if kind == b"IHDR":
            (
                width,
                height,
                bit_depth,
                color_type,
                compression,
                filter_method,
                interlace,
            ) = struct.unpack(">IIBBBBB", payload)
            assert (bit_depth, color_type) == (8, 6)  # 8-bit RGBA
            assert (compression, filter_method, interlace) == (0, 0, 0)
        elif kind == b"IDAT":
            idat.extend(payload)
        elif kind == b"IEND":
            break
    assert width is not None
    raw = zlib.decompress(bytes(idat))
    stride = width * 4 + 1
    assert len(raw) == stride * height
    rows = []
    for y in range(height):
        row = raw[y * stride : (y + 1) * stride]
        assert row[0] == 0  # filter type None
        rows.append(row[1:])
    return width, height, rows


def png_size(data: bytes) -> tuple[int, int]:
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    assert data[12:16] == b"IHDR"
    return struct.unpack(">II", data[16:24])


# -- SVG ---------------------------------------------------------------


def test_svg_default(qr):
    svg = qr.svg()
    assert svg.startswith(
        '<svg xmlns="http://www.w3.org/2000/svg" '
        'viewBox="0 0 29 29" width="32mm" height="32mm"'
    )
    assert svg.endswith("</svg>\n")
    # 21 modules + 4-module quiet zone on each side = 29.
    assert 'viewBox="0 0 29 29"' in svg
    assert 'fill="#ffffff"' in svg  # background
    assert 'fill="#000000"' in svg  # dark modules
    # The top-left dark module sits at the quiet-zone offset (4, 4).
    assert 'd="M4 4h1v1h-1z' in svg


def test_svg_size_mm(qr):
    svg = qr.svg(size_mm=64.0)
    assert 'width="64mm" height="64mm"' in svg


def test_svg_border_override(qr):
    borderless = qr.svg(border=0)
    assert 'viewBox="0 0 21 21"' in borderless
    assert 'd="M0 0h1v1h-1z' in borderless
    wide = qr.svg(border=10)
    assert 'viewBox="0 0 41 41"' in wide


def test_svg_shapes(qr):
    square = qr.svg(shape="square")
    assert "<path " in square
    assert "<rect x=" not in square

    rounded = qr.svg(shape="rounded")
    assert "<rect x=" in rounded
    assert 'rx="0.2"' in rounded
    assert "<path fill=" not in rounded

    dot = qr.svg(shape="dot")
    assert "<circle cx=" in dot
    assert 'r="0.45"' in dot

    # Shape names are case-insensitive.
    assert qr.svg(shape="DOT") == dot


def test_svg_colours(qr):
    svg = qr.svg(dark="#1d4ed8", light="yellow")
    assert 'fill="#1d4ed8"' in svg
    assert 'fill="yellow"' in svg


def test_svg_invalid_shape(qr):
    with pytest.raises(ValueError, match="unknown module shape"):
        qr.svg(shape="triangle")


# -- PNG ---------------------------------------------------------------


def test_png_default_geometry(qr):
    png = qr.png()
    assert isinstance(png, bytes)
    width, height = png_size(png)
    # (21 modules + 2 * 4 quiet zone) * 4 px per module.
    assert (width, height) == (29 * 4, 29 * 4)
    # IHDR bit depth and colour type: 8-bit RGBA.
    assert png[24] == 8
    assert png[25] == 6
    decode_rgba_png(png)


def test_png_scale_and_border(qr):
    assert png_size(qr.png(scale=1, border=0)) == (21, 21)
    assert png_size(qr.png(scale=2)) == (29 * 2, 29 * 2)
    assert png_size(qr.png(scale=2, border=1)) == (23 * 2, 23 * 2)
    assert png_size(qr.png(border=0)) == (21 * 4, 21 * 4)


def test_png_pixels_match_the_matrix(qr):
    scale = 2
    border = 1
    dark = (10, 20, 30, 255)
    light = (200, 210, 220, 255)
    data = qr.png(scale=scale, border=border, dark=dark, light=light)
    width, height, rows = decode_rgba_png(data)
    assert (width, height) == ((qr.width + 2 * border) * scale, (qr.height + 2 * border) * scale)
    dark_bytes = bytes(dark)
    light_bytes = bytes(light)
    matrix = qr.matrix
    for py in range(height):
        for px in range(width):
            module_row = py // scale - border
            module_col = px // scale - border
            inside = (
                0 <= module_row < qr.height and 0 <= module_col < qr.width
            )
            want = (
                dark_bytes
                if inside and matrix[module_row][module_col]
                else light_bytes
            )
            assert rows[py][px * 4 : (px + 1) * 4] == want


def test_png_hex_colours_and_three_component_tuple(qr):
    # border 0, scale 1: pixel (0, 0) is module (0, 0) (dark), pixel (7, 0)
    # is module (7, 0), a light separator module.
    dark = qr.png(scale=1, border=0, dark="#112233", light="#aabbccdd")
    width, height, rows = decode_rgba_png(dark)
    assert (width, height) == (21, 21)
    assert rows[0][0:4] == bytes([0x11, 0x22, 0x33, 0xFF])
    assert rows[7][0:4] == bytes([0xAA, 0xBB, 0xCC, 0xDD])

    # A 3-tuple defaults alpha to 255.
    rgb = qr.png(scale=1, border=0, dark=(1, 2, 3))
    _, _, rows = decode_rgba_png(rgb)
    assert rows[0][0:4] == bytes([1, 2, 3, 255])


def test_png_invalid_colours(qr):
    with pytest.raises(ValueError, match="invalid dark colour"):
        qr.png(dark="#12345")
    with pytest.raises(ValueError, match="invalid dark colour"):
        qr.png(dark="not-a-colour")
    with pytest.raises(ValueError, match="invalid light colour"):
        qr.png(light=(1, 2))
    with pytest.raises(ValueError, match="invalid dark colour component"):
        qr.png(dark=(0, 0, 0, 256))
    with pytest.raises(ValueError, match="invalid light colour"):
        qr.png(light={"r": 0})


def test_png_invalid_scale_and_border(qr):
    with pytest.raises(ValueError, match="invalid scale -1"):
        qr.png(scale=-1)
    with pytest.raises(ValueError, match="invalid border -1"):
        qr.png(border=-1)
