# print-sheet

Lay passport photos, ID cards and stamp-size photos out on an A4 or 4x6 inch
sheet at exact physical size, so the print comes out at the right measurements
instead of "about that big".

You give it one or more images and a photo size. It crops each image to that
size, fills a grid on the sheet, adds light cut marks, and writes a PNG or PDF
whose page is the real sheet size at the chosen DPI.

## Install

Needs Python 3.8 or newer and Pillow:

```bash
pip install pillow
```

Then clone or download this folder. Nothing else is required.

## Usage

```bash
# 35x45 mm passport photos, as many as fit on A4, as a PDF at 300 DPI
python3 print_sheet.py photo1.jpg photo2.jpg --size passport --sheet a4 --out sheet.pdf

# ID cards on a 4x6 inch sheet, 600 DPI, PNG instead of PDF
python3 print_sheet.py front.jpg back.jpg --size id-card --sheet 4x6 --margin 5 --dpi 600 --out cards.png

# One photo repeated to fill the whole sheet
python3 print_sheet.py face.jpg --size passport --fill-sheet --out faces.pdf
```

Options:

| Option | Default | Meaning |
| --- | --- | --- |
| `-s`, `--size` | `passport` | Photo size: a name from the table below, or `WxH` such as `35x45mm`, `2x2in`, `3.5x4.5cm` |
| `-p`, `--sheet` | `a4` | Sheet size: `a4`, `a5`, `letter`, `4x6`, `5x7`, or `WxH` |
| `-d`, `--dpi` | `300` | Print resolution. 300 is normal, 600 for very fine detail |
| `-g`, `--gap` | `3` | Space between photos, in mm |
| `-m`, `--margin` | `10` | Sheet margin, in mm |
| `-o`, `--out` | `sheet.pdf` | Output file. `.pdf` gives a PDF, anything else a PNG |
| `--no-crop-marks` | off | Do not draw the light cut marks |
| `--fill-sheet` | off | Repeat the given images until the sheet is full |

Each image is centre-cropped to the photo size, so the middle of the picture is
what stays. Nothing is stretched.

## Supported sizes

Photo sizes (width x height):

| Name | Size |
| --- | --- |
| `passport` | 35 x 45 mm (India, UK, most of Europe) |
| `passport-us` | 50.8 x 50.8 mm (2 x 2 in) |
| `stamp` | 20 x 25 mm |
| `id-card` | 85.6 x 54 mm (card size, landscape) |
| `id-card-portrait` | 54 x 85.6 mm |
| `visa` | 35 x 45 mm |

Sheets: `a4` (210 x 297 mm), `a5` (148 x 210 mm), `letter` (215.9 x 279.4 mm),
`4x6` (101.6 x 152.4 mm), `5x7` (127 x 177.8 mm). Any other `WxH` works too.

## Why the sizes come out right

A photo at 35 x 45 mm on a 300 DPI sheet is 413 x 531 pixels, and an A4 page at
300 DPI is 2480 x 3508 pixels. The tool does that arithmetic for you and writes
the DPI into the file, so a print at 100% (not "fit to page") measures the size
you asked for. In a print dialog, choose A4, 100% or actual size, and turn off
"scale to fit".

## Tests

The tests check the real pixel sizes rather than trusting the code:

```bash
python3 -m unittest -v test_print_sheet
```

## License

MIT, see [LICENSE](LICENSE).
