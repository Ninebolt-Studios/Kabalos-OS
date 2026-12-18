#!/usr/bin/env python3
"""Turns the logo (a PNG with a transparent or dark background) into the
coloured block-character logo that fastfetch shows in the terminal.

    rsvg-convert -w 512 branding/logo.svg -o /tmp/logo.png
    python3 branding/make-fastfetch-logo.py /tmp/logo.png > branding/fastfetch-logo.txt

$1, $2 and $3 are fastfetch's logo colours (mint, teal, blue), set in
/etc/xdg/fastfetch/config.jsonc. Each character cell holds two "pixels"
(upper and lower half block), so the shape stays sharp.
"""
import sys
from PIL import Image

COLS, ROWS = 34, 17          # size in terminal cells (cells are about twice as tall as wide)
img = Image.open(sys.argv[1]).convert("RGBA")
sub = 6                      # samples per pixel side
W, H = COLS * sub, ROWS * 2 * sub
img = img.resize((W, H), Image.LANCZOS)
px = img.load()

def lit(x, y):               # the bright (logo-coloured) part, not the dark inner fill
    r, g, b, a = px[x, y]
    return a > 128 and (r + g + b) / 3 > 70

def on(cx, hy):              # is half-cell (cx, hy) mostly lit?
    n = sum(lit(cx * sub + i, hy * sub + j) for i in range(sub) for j in range(sub))
    return n * 2 > sub * sub

out = []
for row in range(ROWS):
    line, cur = "", None
    for col in range(COLS):
        top, bot = on(col, row * 2), on(col, row * 2 + 1)
        ch = "█" if top and bot else "▀" if top else "▄" if bot else " "
        if ch != " ":
            t = (col / COLS + row / ROWS) / 2
            c = "$1" if t < 0.36 else "$2" if t < 0.62 else "$3"
            if c != cur:
                line += c
                cur = c
        line += ch
    out.append(line.rstrip())
while out and not out[-1].strip():
    out.pop()
while out and not out[0].strip():
    out.pop(0)
print("\n".join(out))
