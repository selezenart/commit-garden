#!/usr/bin/env python3
"""Render docs/garden.gif from the real drawing code (offscreen Qt, no screen recording).

Usage: python _tools/make_gif.py [OUTPUT]      (default: docs/garden.gif)
Standard library plus commit_garden only. Deterministic: same code gives identical bytes.
"""
from __future__ import annotations

import os
import struct
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from PySide6.QtGui import QGuiApplication, QImage  # noqa: E402

from commit_garden.core import PlantView  # noqa: E402
from commit_garden.render import render  # noqa: E402

BG = 0x2B2236
SCALE = 4
PAD = 20  # background margin around the cropped plant, output pixels
SWAY = (0.15, 0.35, 0.55, 0.75, 0.9)


def source_rows(view: PlantView, phase: float):
    """48 rows of 48 RGB ints; transparent pixels become the background colour."""
    src = render(view, phase)
    return [[(src.pixel(x, y) & 0xFFFFFF) if (src.pixel(x, y) >> 24) & 0xFF else BG
             for x in range(48)] for y in range(48)]


def frame(rows48, top: int, left: int, width: int, height: int):
    """Crop the shared box (source pixels), scale 4x nearest neighbour, add the margin."""
    bgrow = [BG] * (width * SCALE + 2 * PAD)
    rows = [bgrow] * PAD
    for y in range(top, top + height):
        line = [BG] * PAD
        for x in range(left, left + width):
            line.extend([rows48[y][x]] * SCALE)
        line.extend([BG] * PAD)
        rows.extend([line] * SCALE)
    rows.extend([bgrow] * PAD)
    return [v for r in rows for v in r]


def sequence():
    """List of (PlantView, sway_phase, delay in 1/100 s)."""
    seq = []
    P = "sprout"
    seq.append((PlantView(P, 0, 0.0), 0.0, 70))
    for n in range(1, 21):  # growing, a sway on every new leaf
        for ph in SWAY:
            seq.append((PlantView(P, n, 0.0), ph, 6))
        seq.append((PlantView(P, n, 0.0), 0.0, 8 if n < 20 else 90))
    for i in range(1, 9):  # days without commits: wilt to crispy
        seq.append((PlantView(P, 20, i / 8), 0.0, 35))
    seq.append((PlantView(P, 20, 1.0), 0.0, 100))
    for wilt, n in ((0.5, 21), (0.0, 22)):  # a commit perks it up (wilt -0.5 each)
        for ph in SWAY:
            seq.append((PlantView(P, n, wilt), ph, 7))
        seq.append((PlantView(P, n, wilt), 0.0, 80))
    for plant in ("cactus", "sunflower", "fern"):
        for ph in SWAY:
            seq.append((PlantView(plant, 20, 0.0), ph, 7))
        seq.append((PlantView(plant, 20, 0.0), 0.0, 110))
    return seq


def lzw(indices, min_code: int) -> bytes:
    """GIF LZW: variable width codes, clear code when the 12-bit table fills."""
    clear, end = 1 << min_code, (1 << min_code) + 1
    out = bytearray()
    acc = nbits = 0

    def emit(code: int, width: int) -> None:
        nonlocal acc, nbits
        acc |= code << nbits
        nbits += width
        while nbits >= 8:
            out.append(acc & 0xFF)
            acc >>= 8
            nbits -= 8

    def fresh():
        return {(i,): i for i in range(clear)}

    table, nxt, width = fresh(), end + 1, min_code + 1
    emit(clear, width)
    cur = ()
    for px in indices:
        probe = cur + (px,)
        if probe in table:
            cur = probe
            continue
        emit(table[cur], width)
        table[probe] = nxt
        nxt += 1
        if nxt > (1 << width) and width < 12:
            width += 1
        if nxt >= 4096:
            emit(clear, width)
            table, nxt, width = fresh(), end + 1, min_code + 1
        cur = (px,)
    emit(table[cur], width)
    emit(end, width)
    if nbits:
        out.append(acc & 0xFF)
    return bytes(out)


def blocks(data: bytes) -> bytes:
    out = bytearray()
    for i in range(0, len(data), 255):
        chunk = data[i:i + 255]
        out.append(len(chunk))
        out += chunk
    out.append(0)
    return bytes(out)


def encode(frames, delays, width: int, height: int) -> bytes:
    colours = sorted({c for f in frames for c in set(f)})
    if len(colours) > 256:
        raise SystemExit("palette has %d colours, need <= 256" % len(colours))
    index = {c: i for i, c in enumerate(colours)}
    bits = max(1, (len(colours) - 1).bit_length())
    size = 1 << bits
    min_code = max(2, bits)
    out = bytearray(b"GIF89a")
    out += struct.pack("<HHBBB", width, height, 0x80 | 0x70 | (bits - 1), index[BG], 0)
    for c in colours + [0] * (size - len(colours)):
        out += bytes(((c >> 16) & 255, (c >> 8) & 255, c & 255))
    out += b"\x21\xFF\x0BNETSCAPE2.0\x03\x01\x00\x00\x00"  # loop forever
    for f, d in zip(frames, delays):
        out += b"\x21\xF9\x04" + struct.pack("<BHB", 0x04, d, 0) + b"\x00"  # keep, no transparency
        out += b"\x2C" + struct.pack("<HHHHB", 0, 0, width, height, 0)
        out += bytes([min_code]) + blocks(lzw([index[c] for c in f], min_code))
    out += b"\x3B"
    return bytes(out)


def main() -> None:
    dest = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs" / "garden.gif"
    app = QGuiApplication.instance() or QGuiApplication([])  # noqa: F841
    shots = [(source_rows(v, ph), d) for v, ph, d in sequence()]
    used = [(x, y) for rows, _ in shots for y in range(48) for x in range(48) if rows[y][x] != BG]
    left, right = min(x for x, _ in used), max(x for x, _ in used)
    top, bottom = min(y for _, y in used), max(y for _, y in used)
    # one square-ish box for every frame so nothing jumps; centred on the pot column
    half = max(24 - left, right - 24 + 1, 14)
    left, width = 24 - half, 2 * half
    height = bottom - top + 1
    frames, delays = [], []
    for rows, delay in shots:
        f = frame(rows, top, left, width, height)
        if frames and f == frames[-1]:  # identical neighbour: just show it longer
            delays[-1] += delay
            continue
        frames.append(f)
        delays.append(delay)
    data = encode(frames, delays, width * SCALE + 2 * PAD, height * SCALE + 2 * PAD)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    print("wrote %s: %d frames, %d bytes" % (dest.name, len(frames), len(data)))


if __name__ == "__main__":
    main()
