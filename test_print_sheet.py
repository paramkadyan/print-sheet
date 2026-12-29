"""Tests for print_sheet.py - real pixel measurements, no network."""

import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import print_sheet  # noqa: E402
from PIL import Image  # noqa: E402


def make_photo(path, size=(600, 800), colour=(200, 120, 90)):
    Image.new("RGB", size, colour).save(path)


class GeometryTest(unittest.TestCase):
    def test_a4_at_300_dpi_is_2480_by_3508(self):
        layout = print_sheet.Layout((210.0, 297.0), (35.0, 45.0), 300, 3.0, 10.0)
        self.assertEqual(layout.page, (2480, 3508))
        self.assertEqual(layout.cell, (413, 531))

    def test_4x6_at_300_dpi_is_1200_by_1800(self):
        layout = print_sheet.Layout(print_sheet.SHEETS["4x6"], (50.8, 50.8), 300, 3.0, 5.0)
        self.assertEqual(layout.page, (1200, 1800))
        self.assertEqual(layout.cell, (600, 600))

    def test_passport_grid_on_a4(self):
        layout = print_sheet.Layout((210.0, 297.0), (35.0, 45.0), 300, 3.0, 10.0)
        self.assertEqual((layout.cols, layout.rows), (5, 5))
        self.assertEqual(layout.capacity, 25)

    def test_parse_sizes(self):
        self.assertEqual(print_sheet.parse_size("35x45mm"), (35.0, 45.0))
        self.assertAlmostEqual(print_sheet.parse_size("2x2in")[0], 50.8)
        self.assertAlmostEqual(print_sheet.parse_size("3.5x4.5cm"), (35.0, 45.0))

    def test_cells_do_not_overlap(self):
        layout = print_sheet.Layout((210.0, 297.0), (35.0, 45.0), 300, 3.0, 10.0)
        first = layout.cell_box(0)
        second = layout.cell_box(1)
        self.assertLessEqual(first[2], second[0])


class OutputTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.photo_a = self.dir / "a.jpg"
        self.photo_b = self.dir / "b.jpg"
        make_photo(self.photo_a)
        make_photo(self.photo_b, colour=(90, 140, 200))

    def tearDown(self):
        self.tmp.cleanup()

    def test_png_is_exact_a4_size(self):
        out = self.dir / "sheet.png"
        code = print_sheet.main([str(self.photo_a), str(self.photo_b),
                                 "--sheet", "a4", "--out", str(out)])
        self.assertEqual(code, 0)
        with Image.open(out) as image:
            self.assertEqual(image.size, (2480, 3508))
            self.assertEqual(tuple(round(v) for v in image.info["dpi"]), (300, 300))

    def test_pdf_page_is_a4(self):
        out = self.dir / "sheet.pdf"
        print_sheet.main([str(self.photo_a), "--sheet", "a4", "--out", str(out)])
        box = re.search(rb"/MediaBox\s*\[\s*0\s+0\s+([\d.]+)\s+([\d.]+)\s*\]",
                        out.read_bytes())
        self.assertIsNotNone(box)
        width, height = (float(v) for v in box.groups())
        self.assertAlmostEqual(width, 595.3, delta=1.0)
        self.assertAlmostEqual(height, 841.9, delta=1.0)

    def test_4x6_sheet_and_fill(self):
        out = self.dir / "six.png"
        print_sheet.main([str(self.photo_a), "--size", "passport-us", "--sheet", "4x6",
                          "--margin", "5", "--out", str(out), "--fill-sheet"])
        with Image.open(out) as image:
            self.assertEqual(image.size, (1200, 1800))

    def test_crop_makes_every_cell_the_same_size(self):
        with Image.open(self.photo_a) as source:
            cell = print_sheet.load_cell(self.photo_a, (413, 531))
            self.assertEqual(cell.size, (413, 531))
            self.assertEqual(source.size, (600, 800))

    def test_cli_reports_missing_file(self):
        result = subprocess.run(
            [sys.executable, str(Path(print_sheet.__file__)), str(self.dir / "nope.jpg")],
            capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn("no such image", result.stderr)


if __name__ == "__main__":
    unittest.main()
