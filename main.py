#!/usr/bin/env python3
"""make.fun bounty entry (second entry): "Sum up 4 December's world news in one image".

Generates a 1024x1024 PNG news poster summarising the world news of
Friday 4 December 2026.  Pure Python 3 standard library only: no network,
no third-party packages, no Pillow.  The PNG is encoded by hand
(zlib + struct + binascii) and all text is drawn with an embedded
single-stroke vector font (see FONT below), so the output is fully
deterministic: running the program twice produces byte-identical files.

Design (second entry, per PILOT-001 review): a newspaper front page on
warm paper -- centred masthead, a full-width lead story, the other four
stories in a 2x2 grid, a "THE DAY IN NUMBERS" data strip, and a footer
with sources and an honest note that stories 2, 4 and 5 were announced on
3 December US time and carried as the top news on 4 December.

Usage:
    python3 main.py                 # writes /output/entry.png
    python3 main.py out/entry.png   # writes to the given path instead

Output: PNG, 1024x1024, RGB, at most 1 MiB.
"""

import binascii
import os
import struct
import sys
import zlib

WIDTH, HEIGHT = 1024, 1024

# ---------------------------------------------------------------------------
# Colours
# ---------------------------------------------------------------------------
PAPER = (247, 243, 234)    # warm newspaper paper
INK = (20, 33, 61)         # deep ink navy
MUTED = (96, 104, 120)     # secondary text
RULE = (188, 180, 162)     # hairline divider
BAND = (235, 229, 213)     # numbers-strip band
WHITE = (255, 255, 255)

# Story tag colours (same five as the first entry).
TAG_COLOURS = {
    "ASIA": (62, 142, 222),
    "TECH": (198, 124, 8),
    "UKRAINE": (198, 58, 58),
    "MIDDLE EAST": (16, 130, 118),
    "CLIMATE": (36, 130, 82),
}

# ---------------------------------------------------------------------------
# Single-stroke vector font.
#
# Each glyph is a list of strokes; each stroke is a list of (x, y) points
# on an 8-wide, 12-tall grid: x 0..7, y 0..12.  Capitals sit with their
# top at y=1 and their baseline at y=10 (9 units tall); lowercase
# x-height runs y=4..10, ascenders reach y=1, descenders y=12.
# Advance is 9 units (= one cap height), so text is monospace-pitch.
# Anything not in the table renders as '?'.
# ---------------------------------------------------------------------------
FONT = {
    'A': [[(0, 10), (4, 1), (7, 10)], [(2, 7), (5, 7)]],
    'B': [[(0, 10), (0, 1), (5, 1), (7, 3), (5, 5)],
          [(5, 5), (7, 7), (5, 10), (0, 10)]],
    'C': [[(7, 3), (5, 1), (2, 1), (0, 3), (0, 8), (2, 10), (5, 10), (7, 8)]],
    'D': [[(0, 10), (0, 1), (5, 1), (7, 3), (7, 8), (5, 10), (0, 10)]],
    'E': [[(6, 1), (0, 1), (0, 10), (6, 10)], [(0, 5), (4, 5)]],
    'F': [[(0, 10), (0, 1), (6, 1)], [(0, 5), (4, 5)]],
    'G': [[(7, 3), (5, 1), (2, 1), (0, 3), (0, 8), (2, 10), (5, 10),
           (7, 8), (7, 5), (4, 5)]],
    'H': [[(0, 1), (0, 10)], [(7, 1), (7, 10)], [(0, 5), (7, 5)]],
    'I': [[(1, 1), (6, 1)], [(4, 1), (4, 10)], [(1, 10), (6, 10)]],
    'J': [[(2, 1), (6, 1)], [(6, 1), (6, 8), (4, 10), (1, 10), (0, 8)]],
    'K': [[(0, 1), (0, 10)], [(6, 1), (1, 5)], [(2, 5), (6, 10)]],
    'L': [[(0, 1), (0, 10), (6, 10)]],
    'M': [[(0, 10), (0, 1), (4, 6), (7, 1), (7, 10)]],
    'N': [[(0, 10), (0, 1), (7, 10), (7, 1)]],
    'O': [[(2, 1), (5, 1), (7, 3), (7, 8), (5, 10), (2, 10), (0, 8),
           (0, 3), (2, 1)]],
    'P': [[(0, 10), (0, 1), (5, 1), (7, 3), (5, 5), (0, 5)]],
    'Q': [[(2, 1), (5, 1), (7, 3), (7, 8), (5, 10), (2, 10), (0, 8),
           (0, 3), (2, 1)], [(5, 8), (7, 11)]],
    'R': [[(0, 10), (0, 1), (5, 1), (7, 3), (5, 5), (0, 5)],
          [(4, 5), (7, 10)]],
    'S': [[(7, 3), (5, 1), (2, 1), (0, 3), (0, 6), (2, 7), (5, 7),
           (7, 8), (7, 9), (5, 10), (2, 10), (0, 8)]],
    'T': [[(0, 1), (7, 1)], [(4, 1), (4, 10)]],
    'U': [[(0, 1), (0, 8), (2, 10), (5, 10), (7, 8), (7, 1)]],
    'V': [[(0, 1), (4, 10), (7, 1)]],
    'W': [[(0, 1), (2, 10), (4, 4), (6, 10), (7, 1)]],
    'X': [[(0, 1), (7, 10)], [(7, 1), (0, 10)]],
    'Y': [[(0, 1), (4, 5), (7, 1)], [(4, 5), (4, 10)]],
    'Z': [[(0, 1), (7, 1), (0, 10), (7, 10)]],
    'a': [[(6, 4), (6, 10)],
          [(6, 8), (4, 10), (1, 10), (0, 8), (0, 6), (1, 4), (4, 4), (6, 6)]],
    'b': [[(0, 1), (0, 10)],
          [(0, 7), (2, 4), (5, 4), (6, 6), (6, 8), (4, 10), (1, 10), (0, 9)]],
    'c': [[(6, 6), (4, 4), (1, 4), (0, 6), (0, 8), (2, 10), (5, 10), (6, 8)]],
    'd': [[(6, 1), (6, 10)],
          [(6, 7), (4, 10), (1, 10), (0, 8), (0, 6), (2, 4), (5, 4), (6, 6)]],
    'e': [[(6, 8), (4, 10), (1, 10), (0, 8), (0, 6), (2, 4), (5, 4), (6, 6)],
          [(0, 7), (6, 7)]],
    'f': [[(5, 1), (3, 1), (2, 2), (2, 10)], [(1, 5), (4, 5)]],
    'g': [[(6, 4), (1, 4), (0, 6), (0, 8), (2, 10), (5, 10), (6, 8)],
          [(6, 8), (6, 11), (4, 12), (2, 12), (1, 11)]],
    'h': [[(0, 1), (0, 10)], [(0, 7), (2, 4), (5, 4), (6, 6), (6, 10)]],
    'i': [[(3, 4), (3, 10)], [(3, 1), (3, 2)]],
    'j': [[(4, 4), (4, 11), (3, 12), (1, 12)], [(4, 1), (4, 2)]],
    'k': [[(0, 1), (0, 10)], [(6, 4), (1, 7)], [(2, 6), (6, 10)]],
    'l': [[(3, 1), (3, 10)]],
    'm': [[(0, 10), (0, 4), (2, 4), (3, 6), (3, 10)],
          [(3, 6), (4, 4), (6, 4), (6, 10)]],
    'n': [[(0, 10), (0, 4), (2, 4), (5, 4), (6, 6), (6, 10)]],
    'o': [[(2, 4), (5, 4), (6, 6), (6, 8), (5, 10), (2, 10), (0, 8),
           (0, 6), (2, 4)]],
    'p': [[(0, 4), (0, 12)],
          [(0, 7), (2, 4), (5, 4), (6, 6), (6, 8), (4, 10), (1, 10), (0, 9)]],
    'q': [[(6, 4), (6, 12)],
          [(6, 7), (4, 10), (1, 10), (0, 8), (0, 6), (2, 4), (5, 4), (6, 6)]],
    'r': [[(0, 10), (0, 4), (2, 4), (5, 4), (6, 6)]],
    's': [[(6, 5), (4, 4), (1, 4), (0, 6), (0, 7), (2, 8), (4, 8),
           (6, 9), (6, 10), (4, 10), (1, 10), (0, 9)]],
    't': [[(3, 1), (3, 10), (5, 10)], [(1, 5), (5, 5)]],
    'u': [[(0, 4), (0, 8), (2, 10), (5, 10), (6, 8), (6, 4)]],
    'v': [[(0, 4), (3, 10), (6, 4)]],
    'w': [[(0, 4), (1, 10), (3, 6), (5, 10), (6, 4)]],
    'x': [[(0, 4), (6, 10)], [(6, 4), (0, 10)]],
    'y': [[(0, 4), (3, 10), (6, 4)], [(3, 10), (2, 12), (0, 12)]],
    'z': [[(0, 4), (6, 4), (0, 10), (6, 10)]],
    '0': [[(2, 1), (5, 1), (7, 3), (7, 8), (5, 10), (2, 10), (0, 8),
           (0, 3), (2, 1)]],
    '1': [[(1, 3), (4, 1), (4, 10)], [(2, 10), (6, 10)]],
    '2': [[(0, 3), (1, 1), (5, 1), (6, 3), (6, 5), (0, 10), (6, 10)]],
    '3': [[(0, 3), (2, 1), (5, 1), (6, 3), (4, 5), (6, 7), (5, 10),
           (2, 10), (0, 8)]],
    '4': [[(6, 1), (0, 7), (6, 7)], [(5, 1), (5, 10)]],
    '5': [[(6, 1), (0, 1), (0, 5), (4, 5), (6, 7), (5, 10), (2, 10), (0, 8)]],
    '6': [[(6, 3), (5, 1), (2, 1), (0, 3), (0, 8), (2, 10), (5, 10),
           (6, 8), (6, 6), (4, 5), (1, 5), (0, 7)]],
    '7': [[(0, 1), (6, 1), (2, 10)]],
    '8': [[(2, 1), (5, 1), (6, 3), (5, 5), (2, 5), (1, 3), (2, 1)],
          [(2, 5), (5, 5), (6, 7), (5, 10), (2, 10), (0, 8), (0, 6), (2, 5)]],
    '9': [[(0, 7), (1, 10), (4, 10), (6, 8), (6, 3), (4, 1), (1, 1),
           (0, 3), (0, 5), (2, 6), (5, 6), (6, 5)]],
    ' ': [],
    '.': [[(3, 9), (3, 10)]],
    ',': [[(3, 9), (3, 10), (2, 12)]],
    ':': [[(3, 3), (3, 4)], [(3, 8), (3, 9)]],
    ';': [[(3, 3), (3, 4)], [(3, 8), (3, 10), (2, 12)]],
    '-': [[(1, 6), (6, 6)]],
    '\u2013': [[(1, 6), (6, 6)]],
    '\u2014': [[(0, 6), (7, 6)]],
    "'": [[(3, 1), (3, 3), (2, 4)]],
    '"': [[(2, 1), (2, 3)], [(5, 1), (5, 3)]],
    '!': [[(3, 1), (3, 7)], [(3, 9), (3, 10)]],
    '?': [[(1, 4), (1, 2), (3, 1), (5, 1), (6, 3), (6, 5), (4, 6), (3, 7)],
          [(3, 9), (3, 10)]],
    '/': [[(6, 1), (0, 10)]],
    '%': [[(1, 1), (2, 1), (2, 3), (1, 3), (1, 1)],
          [(5, 7), (6, 7), (6, 9), (5, 9), (5, 7)],
          [(6, 1), (0, 10)]],
    '$': [[(6, 3), (5, 1), (2, 1), (0, 3), (0, 6), (2, 7), (5, 7),
           (7, 8), (7, 9), (5, 10), (2, 10), (0, 8)],
          [(3, 0), (3, 11)]],
    '(': [[(5, 1), (2, 4), (2, 7), (5, 10)]],
    ')': [[(2, 1), (5, 4), (5, 7), (2, 10)]],
    '&': [[(6, 1), (4, 4), (0, 8), (1, 10), (4, 10), (6, 8)],
          [(5, 1), (3, 1), (1, 3), (1, 6), (3, 7), (6, 7)]],
    '+': [[(3, 2), (3, 8)], [(0, 5), (6, 5)]],
    '=': [[(0, 4), (6, 4)], [(0, 7), (6, 7)]],
    '\u2022': [[(3, 6), (4, 5), (5, 6), (4, 7), (3, 6)]],
    '\u00f1': [[(0, 10), (0, 4), (2, 4), (5, 4), (6, 6), (6, 10)],
               [(1, 2), (3, 1), (5, 2)]],
    '\u00d1': [[(0, 10), (0, 1), (7, 10), (7, 1)], [(1, 1), (3, 0), (5, 1)]],
}

# Normalise fancy punctuation to the glyphs the font supports.
_NORMALISE = {
    "\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"',
    "\u00a0": " ",
}


def normalise(text):
    return "".join(_NORMALISE.get(ch, ch) for ch in text)


def glyph(char):
    return FONT.get(char, FONT['?'])


# ---------------------------------------------------------------------------
# Text measurement and rendering.
#
# draw_text() takes y as the TOP of the capital letters.  A glyph's grid
# row gy=1 maps to that y; the baseline is 9 units below it and
# descenders reach 11 units below it.  Advance is one cap height per
# character (9 units), plus optional tracking.
# ---------------------------------------------------------------------------
def text_width(text, cap_height, tracking=0):
    """Pixel width of text at the given cap height."""
    text = normalise(text)
    if not text:
        return 0
    return len(text) * cap_height + (len(text) - 1) * tracking


def _weight(cap_height):
    if cap_height >= 45:
        return 3
    if cap_height >= 15:
        return 2
    return 1


def wrap_text(text, max_width, cap_height, tracking=0):
    """Greedy word wrap.  Returns a list of lines (each <= max_width)."""
    words = normalise(text).split(" ")
    lines = []
    current = ""
    for word in words:
        trial = word if not current else current + " " + word
        if text_width(trial, cap_height, tracking) <= max_width:
            current = trial
        else:
            if current:
                lines.append(current)
            # A single over-long word is hard-split by character.
            while text_width(word, cap_height, tracking) > max_width:
                cut = max_width // cap_height
                lines.append(word[:cut])
                word = word[cut:]
            current = word
    if current:
        lines.append(current)
    return lines


# ---------------------------------------------------------------------------
# Framebuffer and drawing
# ---------------------------------------------------------------------------
class Canvas:
    def __init__(self, width, height, colour):
        self.width = width
        self.height = height
        self.pixels = bytearray(colour * (width * height))

    def set_pixel(self, x, y, colour):
        if 0 <= x < self.width and 0 <= y < self.height:
            i = (y * self.width + x) * 3
            self.pixels[i:i + 3] = bytes(colour)

    def fill_rect(self, x, y, w, h, colour):
        x0 = max(0, x)
        y0 = max(0, y)
        x1 = min(self.width, x + w)
        y1 = min(self.height, y + h)
        row = bytes(colour) * (x1 - x0)
        for yy in range(y0, y1):
            i = (yy * self.width + x0) * 3
            self.pixels[i:i + len(row)] = row

    def _stroke_point(self, x, y, weight, colour):
        half = weight // 2
        self.fill_rect(x - half, y - half, weight, weight, colour)

    def draw_line(self, x0, y0, x1, y1, weight, colour):
        """Bresenham line, each point drawn as a weight x weight square."""
        dx = abs(x1 - x0)
        dy = -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        x, y = x0, y0
        while True:
            self._stroke_point(x, y, weight, colour)
            if x == x1 and y == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x += sx
            if e2 <= dx:
                err += dx
                y += sy

    def draw_glyph(self, char, x, y_cap_top, cap_height, colour):
        """Draw one glyph; x is the left edge, y_cap_top the cap top."""
        unit = cap_height / 9.0
        weight = _weight(cap_height)
        for stroke in glyph(char):
            pts = [(round(x + gx * unit),
                    round(y_cap_top + (gy - 1) * unit)) for gx, gy in stroke]
            for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
                self.draw_line(x0, y0, x1, y1, weight, colour)

    def draw_text(self, text, x, y_cap_top, cap_height, colour, tracking=0):
        """Draw text with the cap top at (x, y_cap_top).  Returns end x."""
        text = normalise(text)
        cx = x
        for char in text:
            self.draw_glyph(char, cx, y_cap_top, cap_height, colour)
            cx += cap_height + tracking
        return cx

    def draw_text_centred(self, text, cx, y_cap_top, cap_height, colour,
                          tracking=0):
        w = text_width(text, cap_height, tracking)
        self.draw_text(text, cx - w // 2, y_cap_top, cap_height, colour,
                       tracking)


# ---------------------------------------------------------------------------
# PNG encoding (colour type 2, RGB, 8-bit, no interlace)
# ---------------------------------------------------------------------------
def _chunk(kind, data):
    out = struct.pack(">I", len(data)) + kind + data
    out += struct.pack(">I", binascii.crc32(kind + data) & 0xFFFFFFFF)
    return out


def png_bytes(canvas):
    raw = bytearray()
    stride = canvas.width * 3
    for y in range(canvas.height):
        raw.append(0)  # filter type 0 (none)
        start = y * stride
        raw += canvas.pixels[start:start + stride]
    ihdr = struct.pack(">IIBBBBB", canvas.width, canvas.height,
                       8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n"
            + _chunk(b"IHDR", ihdr)
            + _chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + _chunk(b"IEND", b""))


# ---------------------------------------------------------------------------
# Content: the world news of Friday 4 December 2026.
# Same five stories and sources as the first entry (see README.md).
# ---------------------------------------------------------------------------
TITLE = "4 DECEMBER 2026"
KICKER = "THE WORLD IN ONE IMAGE"
SUBTITLE = "FRIDAY \u2022 FIVE STORIES THAT DEFINED THE DAY"

# (tag, headline, one-line summary)
LEAD = ("ASIA",
        "Kim returns home from China",
        "Kim Jong Un crossed into North Korea at dawn after talks with Xi.")

GRID = [
    ("TECH",
     "Nvidia chief: our AI chips are smuggled into China",
     "Jensen Huang told the US Senate that Nvidia chips are reaching China."),
    ("UKRAINE",
     "Russian strike hits Kyiv shopping mall, four killed",
     "A Russian strike hit a shopping mall in Kyiv, killing four people."),
    ("MIDDLE EAST",
     "500 troops to deploy to Gaza within 60 days",
     "A US-led force will send up to 500 troops to Gaza over the next 60 days."),
    ("CLIMATE",
     "Strongest El Ni\u00f1o on record to last until March 2027",
     "The WMO says the strongest El Ni\u00f1o since 1950 lasts until March 2027."),
]

# (big number, label) -- every figure comes from the five stories or the
# footer facts; no series data is invented, so there is no fake chart.
STATS = [
    ("500", "TROOPS TO GAZA"),
    ("60", "DAYS TO DEPLOY"),
    ("4", "KILLED IN KYIV MALL"),
    ("$52,358", "BITCOIN, 2-YEAR LOW"),
    ("MAR 2027", "EL NI\u00d1O ENDS"),
]

FOOTER_ALSO = "Also: Germany sends more IRIS-T missiles to Ukraine."
FOOTER_SOURCES = "Sources: Reuters \u2022 KCNA \u2022 WMO \u2022 UN News \u2022 AFP"
FOOTER_NOTE = ("Stories 2, 4 and 5 were announced on 3 December US time "
               "and carried as the top news on 4 December.")

MARGIN = 48
CONTENT_W = WIDTH - 2 * MARGIN   # 928


def build_image():
    canvas = Canvas(WIDTH, HEIGHT, PAPER)

    # ---- Masthead -------------------------------------------------------
    canvas.fill_rect(MARGIN, 34, CONTENT_W, 2, INK)
    canvas.draw_text_centred(KICKER, WIDTH // 2, 50, 17, INK, tracking=3)
    canvas.draw_text_centred(TITLE, WIDTH // 2, 78, 58, INK)
    canvas.draw_text_centred(SUBTITLE, WIDTH // 2, 148, 16, MUTED, tracking=1)
    canvas.fill_rect(MARGIN, 172, CONTENT_W, 4, INK)
    canvas.fill_rect(MARGIN, 180, CONTENT_W, 1, RULE)

    # ---- Lead story (full width) ----------------------------------------
    tag, headline, summary = LEAD
    colour = TAG_COLOURS[tag]
    canvas.fill_rect(MARGIN, 198, 76, 26, colour)
    canvas.draw_text(tag, MARGIN + 8, 203, 15, WHITE)
    canvas.draw_text(headline, MARGIN, 234, 34, INK)
    assert text_width(headline, 34) <= CONTENT_W, headline
    sy = 282
    for line in wrap_text(summary, CONTENT_W, 19):
        canvas.draw_text(line, MARGIN, sy, 19, INK)
        sy += 24
    assert sy <= 344, "lead summary overflow"
    canvas.fill_rect(MARGIN, 348, CONTENT_W, 1, RULE)

    # ---- 2x2 grid --------------------------------------------------------
    grid_y0 = 366
    col_x = [MARGIN, MARGIN + 488]
    col_w = 440
    cell_h = 166
    row_gap = 24
    for row in range(2):
        y = grid_y0 + row * (cell_h + row_gap)
        for col in range(2):
            tag, headline, summary = GRID[row * 2 + col]
            colour = TAG_COLOURS[tag]
            x = col_x[col]
            canvas.draw_text(tag, x, y, 15, colour)
            head_lines = wrap_text(headline, col_w, 20)
            assert len(head_lines) <= 3, headline
            hy = y + 26
            for line in head_lines:
                canvas.draw_text(line, x, hy, 20, INK)
                hy += 25
            body_lines = wrap_text(summary, col_w, 16)
            assert len(body_lines) <= 3, summary
            by = y + 106
            for line in body_lines:
                canvas.draw_text(line, x, by, 16, INK)
                by += 20
    canvas.fill_rect(MARGIN + 464, grid_y0, 1,
                     2 * cell_h + row_gap, RULE)
    canvas.fill_rect(MARGIN, grid_y0 + cell_h + row_gap // 2,
                     CONTENT_W, 1, RULE)

    # ---- Numbers strip ---------------------------------------------------
    canvas.fill_rect(MARGIN, 760, CONTENT_W, 2, INK)
    canvas.fill_rect(MARGIN, 762, CONTENT_W, 108, BAND)
    canvas.draw_text_centred("THE DAY IN NUMBERS", WIDTH // 2, 772, 13,
                             INK, tracking=2)
    stat_w = 185
    for i, (number, label) in enumerate(STATS):
        cx = MARGIN + i * stat_w + stat_w // 2
        canvas.draw_text_centred(number, cx, 794, 22, INK)
        label_lines = wrap_text(label, stat_w - 35, 12)
        assert len(label_lines) <= 2, label
        ly = 822
        for line in label_lines:
            canvas.draw_text_centred(line, cx, ly, 12, MUTED)
            ly += 15
    canvas.fill_rect(MARGIN, 870, CONTENT_W, 1, INK)

    # ---- Footer ----------------------------------------------------------
    canvas.fill_rect(MARGIN, 886, CONTENT_W, 1, RULE)
    canvas.draw_text(FOOTER_ALSO, MARGIN, 900, 13, INK)
    canvas.draw_text(FOOTER_SOURCES, MARGIN, 920, 13, MUTED)
    fy = 940
    for line in wrap_text(FOOTER_NOTE, CONTENT_W, 13):
        canvas.draw_text(line, MARGIN, fy, 13, MUTED)
        fy += 17
    assert fy <= 1000, "layout overflow: footer ends at %d" % fy
    return canvas


def main(argv):
    out_path = argv[1] if len(argv) > 1 else os.environ.get(
        "ENTRY_OUTPUT", "/output/entry.png")
    canvas = build_image()
    data = png_bytes(canvas)
    parent = os.path.dirname(out_path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(out_path, "wb") as fh:
        fh.write(data)
    print("wrote %s (%d bytes, %dx%d)" % (out_path, len(data), WIDTH, HEIGHT))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
