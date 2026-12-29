#!/usr/bin/env python3
"""print-sheet - lay photos out on a page at exact physical size for printing.

Takes one or more images (passport photos, ID cards, stamps), crops each one to
the requested photo size, and places as many as fit in a grid on an A4 or 4x6
inch sheet. The output is a PNG or PDF whose page is the real sheet size at the
requested DPI, so a print at 100% comes out at the correct measurements.

Usage:
    python3 print_sheet.py photo1.jpg photo2.jpg --size passport --sheet a4
    python3 print_sheet.py card.png --size id-card --sheet 4x6 --out card.pdf
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

try:
    from PIL import Image, ImageDraw, ImageOps
except ImportError:  # pragma: no cover - depends on the environment
    sys.exit("Pillow is required: pip install pillow")

MM_PER_INCH = 25.4

# Sheet sizes in millimetres (width x height, portrait).
SHEETS = {
    "a4": (210.0, 297.0),
    "a5": (148.0, 210.0),
    "letter": (215.9, 279.4),
    "4x6": (101.6, 152.4),
    "5x7": (127.0, 177.8),
}

# Common photo sizes in millimetres (width x height).
PHOTO_SIZES = {
    "passport": (35.0, 45.0),       # India / UK / most of Europe
    "passport-us": (50.8, 50.8),    # 2 x 2 inch
    "stamp": (20.0, 25.0),
    "id-card": (85.6, 54.0),        # credit card / Aadhaar style, landscape
    "id-card-portrait": (54.0, 85.6),
    "visa": (35.0, 45.0),
}


def parse_length(text: str) -> float:
    """Parse a length such as '35mm', '2in' or '3.5cm' into millimetres."""
    raw = text.strip().lower().replace(" ", "")
    for unit, factor in (("mm", 1.0), ("cm", 10.0), ("in", MM_PER_INCH), ("inch", MM_PER_INCH)):
        if raw.endswith(unit):
            return float(raw[: -len(unit)]) * factor
    return float(raw)


def parse_size(text: str) -> tuple[float, float]:
    """Parse a size such as '35x45mm' or '4x6in' into millimetres."""
    for separator in ("x", "*", "×"):
        if separator in text:
            left, right = text.split(separator, 1)
            break
    else:
        raise ValueError(f"size needs two values, like 35x45mm: {text!r}")
    left = left.strip()
    right = right.strip()
    # A trailing unit on the second value applies to both: 35x45mm.
    for unit in ("mm", "cm", "in", "inch"):
        if right.lower().endswith(unit):
            return parse_length(left + unit), parse_length(right)
    return parse_length(left), parse_length(right)


def mm_to_px(mm: float, dpi: int) -> int:
    return int(round(mm / MM_PER_INCH * dpi))


def sheet_size_mm(name: str) -> tuple[float, float]:
    key = name.strip().lower()
    if key in SHEETS:
        return SHEETS[key]
    return parse_size(key)


def photo_size_mm(name: str) -> tuple[float, float]:
    key = name.strip().lower()
    if key in PHOTO_SIZES:
        return PHOTO_SIZES[key]
    return parse_size(key)


class Layout:
    """Grid geometry for one sheet, all values in pixels."""

    def __init__(self, page_mm, cell_mm, dpi, gap_mm, margin_mm):
        self.dpi = dpi
        self.page = (mm_to_px(page_mm[0], dpi), mm_to_px(page_mm[1], dpi))
        self.cell = (mm_to_px(cell_mm[0], dpi), mm_to_px(cell_mm[1], dpi))
        self.gap = mm_to_px(gap_mm, dpi)
        self.margin = mm_to_px(margin_mm, dpi)
        self.cols = self._fit(self.page[0], self.cell[0])
        self.rows = self._fit(self.page[1], self.cell[1])
        grid_w = self.cols * self.cell[0] + (self.cols - 1) * self.gap
        grid_h = self.rows * self.cell[1] + (self.rows - 1) * self.gap
        self.origin = ((self.page[0] - grid_w) // 2, (self.page[1] - grid_h) // 2)

    def _fit(self, page_px: int, cell_px: int) -> int:
        usable = page_px - 2 * self.margin
        if usable < cell_px:
            raise ValueError(
                f"a {page_px / self.dpi * MM_PER_INCH:.1f} mm side with a "
                f"{2 * self.margin / self.dpi * MM_PER_INCH:.1f} mm margin cannot hold a "
                f"{cell_px / self.dpi * MM_PER_INCH:.1f} mm photo: "
                "use a smaller --margin or a larger --sheet")
        count = (usable + self.gap) // (cell_px + self.gap)
        return max(1, int(count))

    @property
    def capacity(self) -> int:
        return self.cols * self.rows

    def cell_box(self, index: int) -> tuple[int, int, int, int]:
        row, col = divmod(index, self.cols)
        x = self.origin[0] + col * (self.cell[0] + self.gap)
        y = self.origin[1] + row * (self.cell[1] + self.gap)
        return x, y, x + self.cell[0], y + self.cell[1]


def load_cell(path: Path, cell: tuple[int, int]) -> Image.Image:
    """Open an image and crop it to exactly the cell size, keeping the middle."""
    with Image.open(path) as source:
        image = source.convert("RGB")
    return ImageOps.fit(image, cell, method=Image.LANCZOS, centering=(0.5, 0.45))


def draw_crop_marks(draw: ImageDraw.ImageDraw, box, gap: int, line: int) -> None:
    """Draw short corner marks outside each cell so the print can be cut square."""
    x0, y0, x1, y1 = box
    arm = max(gap, line * 4)
    colour = (150, 150, 150)
    for x in (x0, x1):
        draw.line([(x, y0 - arm), (x, y0 - line)], fill=colour, width=line)
        draw.line([(x, y1 + line), (x, y1 + arm)], fill=colour, width=line)
    for y in (y0, y1):
        draw.line([(x0 - arm, y), (x0 - line, y)], fill=colour, width=line)
        draw.line([(x1 + line, y), (x1 + arm, y)], fill=colour, width=line)


def build_sheet(images, size="passport", sheet="a4", dpi=300, gap_mm=3.0,
                margin_mm=10.0, crop_marks=True, fill_sheet=False):
    """Return a PIL image of the whole sheet with the photos laid out."""
    paths = [Path(p) for p in images]
    missing = [str(p) for p in paths if not p.is_file()]
    if missing:
        raise FileNotFoundError("no such image: " + ", ".join(missing))

    layout = Layout(sheet_size_mm(sheet), photo_size_mm(size), dpi, gap_mm, margin_mm)

    order = list(paths)
    if fill_sheet:
        # Repeat the given images until the sheet is full.
        while len(order) < layout.capacity:
            order.append(paths[len(order) % len(paths)])
    order = order[: layout.capacity]

    canvas = Image.new("RGB", layout.page, "white")
    draw = ImageDraw.Draw(canvas)
    line = max(1, dpi // 300)

    cache: dict[Path, Image.Image] = {}
    for index, path in enumerate(order):
        if path not in cache:
            cache[path] = load_cell(path, layout.cell)
        box = layout.cell_box(index)
        canvas.paste(cache[path], box[:2])
        if crop_marks:
            draw_crop_marks(draw, box, layout.gap, line)

    return canvas, layout, len(order)


def save_sheet(image: Image.Image, out: Path, dpi: int) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.suffix.lower() == ".pdf":
        image.save(out, "PDF", resolution=dpi)
    else:
        image.save(out, "PNG", dpi=(dpi, dpi))
    return out


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="print_sheet.py",
        description="Lay photos out on an A4 or 4x6 inch sheet at exact size for printing.",
    )
    parser.add_argument("images", nargs="+", help="image files to place on the sheet")
    parser.add_argument("-s", "--size", default="passport",
                        help="photo size: passport, passport-us, stamp, id-card, "
                             "id-card-portrait, or WxH such as 35x45mm (default: passport)")
    parser.add_argument("-p", "--sheet", default="a4",
                        help="sheet size: a4, a5, letter, 4x6, 5x7, or WxH (default: a4)")
    parser.add_argument("-d", "--dpi", type=int, default=300, help="print resolution (default: 300)")
    parser.add_argument("-g", "--gap", type=float, default=3.0, help="space between photos in mm (default: 3)")
    parser.add_argument("-m", "--margin", type=float, default=10.0, help="sheet margin in mm (default: 10)")
    parser.add_argument("-o", "--out", default="sheet.pdf", help="output file, .pdf or .png (default: sheet.pdf)")
    parser.add_argument("--no-crop-marks", action="store_true", help="do not draw cut marks")
    parser.add_argument("--fill-sheet", action="store_true", help="repeat the images to fill the sheet")
    args = parser.parse_args(argv)

    try:
        canvas, layout, placed = build_sheet(
            args.images,
            size=args.size,
            sheet=args.sheet,
            dpi=args.dpi,
            gap_mm=args.gap,
            margin_mm=args.margin,
            crop_marks=not args.no_crop_marks,
            fill_sheet=args.fill_sheet,
        )
    except (ValueError, FileNotFoundError) as error:
        parser.exit(2, f"error: {error}\n")

    out = save_sheet(canvas, Path(args.out), args.dpi)
    print(f"sheet {layout.page[0]}x{layout.page[1]} px at {args.dpi} dpi "
          f"({layout.cols}x{layout.rows} grid, {placed} photo(s)) -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
