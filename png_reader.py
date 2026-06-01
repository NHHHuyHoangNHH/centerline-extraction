"""
PNG decoding and binary mask construction.

The challenge disallows third-party libraries, so this module implements just
enough PNG support with the Python standard library:

- parse PNG chunks,
- inflate concatenated IDAT data,
- undo the five PNG scanline filters,
- normalize supported color types to RGBA pixels,
- threshold dark pixels into a foreground mask.

The sample icons are non-interlaced 8-bit PNG files, which keeps this reader
small while still being honest about how image bytes become mask pixels.
"""

from __future__ import annotations

import struct
import zlib
from pathlib import Path


PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def paeth_predictor(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa = abs(p - a)
    pb = abs(p - b)
    pc = abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def read_png(path: Path) -> tuple[int, int, list[tuple[int, int, int, int]]]:
    """Read a non-interlaced 8-bit PNG and return RGBA pixels."""
    data = path.read_bytes()
    if not data.startswith(PNG_SIGNATURE):
        raise ValueError(f"{path} is not a PNG file")

    pos = len(PNG_SIGNATURE)
    width = height = None
    bit_depth = color_type = interlace = None
    compressed = bytearray()

    while pos < len(data):
        if pos + 8 > len(data):
            raise ValueError(f"{path} has a truncated PNG chunk")
        length = struct.unpack(">I", data[pos : pos + 4])[0]
        chunk_type = data[pos + 4 : pos + 8]
        chunk_data = data[pos + 8 : pos + 8 + length]
        pos += 12 + length

        if chunk_type == b"IHDR":
            width, height, bit_depth, color_type, _, _, interlace = struct.unpack(
                ">IIBBBBB", chunk_data
            )
        elif chunk_type == b"IDAT":
            compressed.extend(chunk_data)
        elif chunk_type == b"IEND":
            break

    if width is None or height is None:
        raise ValueError(f"{path} is missing IHDR")
    if bit_depth != 8:
        raise ValueError(f"{path} uses unsupported bit depth {bit_depth}")
    if interlace != 0:
        raise ValueError(f"{path} uses unsupported interlacing")

    channels_by_type = {
        0: 1,
        2: 3,
        4: 2,
        6: 4,
    }
    if color_type not in channels_by_type:
        raise ValueError(f"{path} uses unsupported color type {color_type}")

    channels = channels_by_type[color_type]
    stride = width * channels
    raw = zlib.decompress(bytes(compressed))
    rows = undo_png_filters(path, raw, height, stride, channels)
    return width, height, rows_to_rgba(rows, width, color_type, channels)


def undo_png_filters(
    path: Path, raw: bytes, height: int, stride: int, channels: int
) -> list[bytes]:
    rows: list[bytes] = []
    src = 0
    prev = bytes(stride)

    for _ in range(height):
        filter_type = raw[src]
        src += 1
        scanline = bytearray(raw[src : src + stride])
        src += stride

        for i in range(stride):
            left = scanline[i - channels] if i >= channels else 0
            up = prev[i]
            upper_left = prev[i - channels] if i >= channels else 0

            if filter_type == 0:
                value = scanline[i]
            elif filter_type == 1:
                value = scanline[i] + left
            elif filter_type == 2:
                value = scanline[i] + up
            elif filter_type == 3:
                value = scanline[i] + ((left + up) // 2)
            elif filter_type == 4:
                value = scanline[i] + paeth_predictor(left, up, upper_left)
            else:
                raise ValueError(f"{path} uses unknown PNG filter {filter_type}")

            scanline[i] = value & 0xFF

        rows.append(bytes(scanline))
        prev = rows[-1]

    return rows


def rows_to_rgba(
    rows: list[bytes], width: int, color_type: int, channels: int
) -> list[tuple[int, int, int, int]]:
    pixels: list[tuple[int, int, int, int]] = []
    for row in rows:
        for x in range(width):
            i = x * channels
            if color_type == 0:
                g = row[i]
                pixels.append((g, g, g, 255))
            elif color_type == 2:
                pixels.append((row[i], row[i + 1], row[i + 2], 255))
            elif color_type == 4:
                g = row[i]
                pixels.append((g, g, g, row[i + 1]))
            else:
                pixels.append((row[i], row[i + 1], row[i + 2], row[i + 3]))
    return pixels


def png_to_mask(path: Path, threshold: int = 180) -> tuple[int, int, set[tuple[int, int]]]:
    width, height, pixels = read_png(path)
    foreground: set[tuple[int, int]] = set()
    for y in range(height):
        row_offset = y * width
        for x in range(width):
            r, g, b, a = pixels[row_offset + x]
            luminance = (299 * r + 587 * g + 114 * b) // 1000
            if a > 0 and luminance < threshold:
                foreground.add((x, y))
    return width, height, foreground
