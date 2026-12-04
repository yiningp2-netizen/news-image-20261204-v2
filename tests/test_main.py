#!/usr/bin/env python3
"""Tests for the second-entry news poster generator (PILOT-001).

Standard library only.  Run from the repository root:

    python3 -m unittest discover -s tests -v
"""

import hashlib
import os
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import main  # noqa: E402


def _png_dimensions(path):
    with open(path, "rb") as fh:
        data = fh.read(33)
    assert data[:8] == b"\x89PNG\r\n\x1a\n", "not a PNG file"
    width, height = struct.unpack(">II", data[16:24])
    return width, height


class TestPoster(unittest.TestCase):
    def test_determinism_two_runs_identical_sha256(self):
        with tempfile.TemporaryDirectory() as tmp:
            first = os.path.join(tmp, "a.png")
            second = os.path.join(tmp, "b.png")
            self.assertEqual(main.main(["main.py", first]), 0)
            self.assertEqual(main.main(["main.py", second]), 0)
            with open(first, "rb") as fh:
                hash_first = hashlib.sha256(fh.read()).hexdigest()
            with open(second, "rb") as fh:
                hash_second = hashlib.sha256(fh.read()).hexdigest()
            self.assertEqual(hash_first, hash_second)

    def test_dimensions_and_size(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "entry.png")
            self.assertEqual(main.main(["main.py", out]), 0)
            width, height = _png_dimensions(out)
            self.assertEqual((width, height), (1024, 1024))
            self.assertLessEqual(os.path.getsize(out), 1024 * 1024)

    def test_font_covers_every_character_used(self):
        texts = [main.TITLE, main.KICKER, main.SUBTITLE,
                 main.FOOTER_ALSO, main.FOOTER_SOURCES, main.FOOTER_NOTE]
        texts.append(main.LEAD[1])
        texts.append(main.LEAD[2])
        for tag, headline, summary in main.GRID:
            texts.extend([tag, headline, summary])
        for number, label in main.STATS:
            texts.extend([number, label])
        texts.append("THE DAY IN NUMBERS")
        missing = sorted({ch for text in texts
                          for ch in main.normalise(text)
                          if ch not in main.FONT})
        self.assertEqual(missing, [], "characters missing from FONT: %r"
                         % (missing,))

    def test_wrap_lines_fit(self):
        for _tag, headline, summary in main.GRID:
            for line in main.wrap_text(headline, 440, 20):
                self.assertLessEqual(main.text_width(line, 20), 440)
            for line in main.wrap_text(summary, 440, 16):
                self.assertLessEqual(main.text_width(line, 16), 440)
        for line in main.wrap_text(main.LEAD[2], 928, 19):
            self.assertLessEqual(main.text_width(line, 19), 928)

    def test_build_image_runs_without_overflow(self):
        canvas = main.build_image()
        self.assertEqual((canvas.width, canvas.height), (1024, 1024))


if __name__ == "__main__":
    unittest.main()
