#!/usr/bin/env python3
"""Render the Kabalos artwork (wallpapers, boot menu, boot splash) with rsvg-convert.

    python3 branding/make-artwork.py <output-dir>

Output layout (copied into the installed system by build.sh):
    wallpapers/KabalosDark/…, wallpapers/KabalosLight/…   Plasma wallpaper packages
    backgrounds/kabalos-dark.png, kabalos-light.png         for other desktops
    boot/background.png                                     rEFInd, Limine and GRUB
    boot/refind/*.png                                       rEFInd selection and icons
    plymouth/watermark.png                                  boot splash logo
    lookandfeel/{dark,light}/{preview.png,fullscreenpreview.jpg (.png without PIL)}
"""
import json
import pathlib
import subprocess
import sys
import tempfile

OPEN_HEX = "M178 40.5 L228 70 L228 186 L128 244 L28 186 L28 70 L128 12"
TOWER = ('<g transform="translate(128 130) scale(0.95) translate(-128 -144)">'
         '<path d="M80 92 h20 v16 h18 v-16 h20 v16 h18 v-16 h20 v44 l-10 8 v52 h-76 v-52 l-10 -8 Z" fill="url(#g)"/>'
         '<path d="M118 196 v-28 a10 10 0 0 1 20 0 v28 Z" fill="{door}"/></g>')
GRAD = ('<linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0" stop-color="#3ef2c8"/><stop offset="1" stop-color="#1f8fff"/></linearGradient>')


def logo(door="#0b1418", stroke=16):
    return (f'<path d="{OPEN_HEX}" fill="none" stroke="url(#g)" stroke-width="{stroke}" '
            f'stroke-linecap="round" stroke-linejoin="round"/>' + TOWER.format(door=door))


def hex_grid(color, opacity, size=96):
    w = size * 3 ** 0.5
    h = size * 3
    s = size
    # two offset hexagons per tile
    hexa = lambda cx, cy: "M" + " L".join(
        f"{cx + s * c:.1f} {cy + s * d:.1f}" for c, d in
        [(0, -1), (0.866, -0.5), (0.866, 0.5), (0, 1), (-0.866, 0.5), (-0.866, -0.5)]) + " Z"
    return (f'<pattern id="hex" width="{w:.1f}" height="{h:.1f}" patternUnits="userSpaceOnUse">'
            f'<path d="{hexa(w / 2, s)} {hexa(0, s * 2.5)} {hexa(w, s * 2.5)}" fill="none" '
            f'stroke="{color}" stroke-opacity="{opacity}" stroke-width="2"/></pattern>')


def wallpaper(dark, W=3840, H=2160, logo_scale=2.4, logo_y=0.44):
    if dark:
        bg = '<stop offset="0" stop-color="#04090b"/><stop offset="0.55" stop-color="#08161b"/><stop offset="1" stop-color="#0b1f27"/>'
        glow1, glow2, gridc, grido, door, halo = "#3ef2c8", "#1f8fff", "#3ef2c8", 0.045, "#06100f", 0.35
        g1o, g2o = 0.20, 0.16
    else:
        bg = '<stop offset="0" stop-color="#f6fbfa"/><stop offset="0.6" stop-color="#e6f3f3"/><stop offset="1" stop-color="#d6eaf0"/>'
        glow1, glow2, gridc, grido, door, halo = "#3ef2c8", "#1f8fff", "#127f8f", 0.06, "#f2faf9", 0.25
        g1o, g2o = 0.30, 0.20
    size = 256 * logo_scale * H / 2160
    x = (W - size) / 2
    y = H * logo_y - size / 2
    sc = size / 256
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
<defs>{GRAD}
<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">{bg}</linearGradient>
<radialGradient id="r1" cx="0.72" cy="0.28" r="0.55"><stop offset="0" stop-color="{glow1}" stop-opacity="{g1o}"/><stop offset="1" stop-color="{glow1}" stop-opacity="0"/></radialGradient>
<radialGradient id="r2" cx="0.2" cy="0.85" r="0.6"><stop offset="0" stop-color="{glow2}" stop-opacity="{g2o}"/><stop offset="1" stop-color="{glow2}" stop-opacity="0"/></radialGradient>
<radialGradient id="fade" cx="0.5" cy="0.45" r="0.7"><stop offset="0" stop-color="#fff" stop-opacity="1"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>
<mask id="m"><rect width="{W}" height="{H}" fill="url(#fade)"/></mask>
{hex_grid(gridc, grido, size=H / 22)}
<filter id="blur" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="{H / 90:.1f}"/></filter>
</defs>
<rect width="{W}" height="{H}" fill="url(#bg)"/>
<rect width="{W}" height="{H}" fill="url(#r1)"/>
<rect width="{W}" height="{H}" fill="url(#r2)"/>
<rect width="{W}" height="{H}" fill="url(#hex)" mask="url(#m)"/>
<g transform="translate({x:.1f} {y:.1f}) scale({sc:.4f})" opacity="{halo}" filter="url(#blur)">{logo(door)}</g>
<g transform="translate({x:.1f} {y:.1f}) scale({sc:.4f})">{logo(door)}</g>
</svg>'''


def boot_background(W=1920, H=1080):
    # logo high up, so boot menus (centre) don't cover it
    return wallpaper(True, W, H, logo_scale=0.9, logo_y=0.17)


def selection(size, radius):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}">
<rect x="2" y="2" width="{size - 4}" height="{size - 4}" rx="{radius}" fill="#3ef2c8" fill-opacity="0.16"
 stroke="#3ef2c8" stroke-opacity="0.75" stroke-width="3"/></svg>'''


def icon_logo(size):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="-16 -16 288 288">
<defs>{GRAD}</defs>{logo()}</svg>'''


def icon_undo(size):
    # a round "go back" arrow in the Kabalos colours
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 256 256">
<defs>{GRAD}</defs>
<path d="M78 74 A76 76 0 1 1 52 140" fill="none" stroke="url(#g)" stroke-width="22" stroke-linecap="round"/>
<path d="M40 44 L86 70 L52 112 Z" fill="#3ef2c8" stroke="#3ef2c8" stroke-width="10" stroke-linejoin="round"/>
</svg>'''


def render(svg, out, w=None, h=None):
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", suffix=".svg", delete=False) as f:
        f.write(svg)
    cmd = ["rsvg-convert", f.name, "-o", str(out)]
    if w:
        cmd[1:1] = ["-w", str(w)]
    if h:
        cmd[1:1] = ["-h", str(h)]
    subprocess.run(cmd, check=True)
    pathlib.Path(f.name).unlink()


def jpeg(png, out, quality=88):
    # rsvg-convert has no JPEG output; use Python's PIL when available, else keep PNG
    try:
        from PIL import Image
        Image.open(png).convert("RGB").save(out, quality=quality)
        return out
    except ImportError:
        return None


def main(dest):
    d = pathlib.Path(dest)
    for kind, dark in (("Dark", True), ("Light", False)):
        pkg = d / "wallpapers" / f"Kabalos{kind}"
        render(wallpaper(dark), pkg / "contents/images/3840x2160.png")
        render(wallpaper(dark, 1920, 1080), pkg / "contents/images/1920x1080.png")
        render(wallpaper(dark, 1920, 1080), pkg / "contents/screenshot.png", w=400, h=225)
        (pkg / "metadata.json").write_text(json.dumps({"KPlugin": {
            "Id": f"Kabalos{kind}", "Name": f"Kabalos {kind}", "License": "CC-BY-SA-4.0",
            "Authors": [{"Name": "Kabalos OS"}]}}, indent=2) + "\n")
        bg = d / "backgrounds" / f"kabalos-{kind.lower()}.png"
        render(wallpaper(dark), bg)
        lf = d / "lookandfeel" / kind.lower()
        render(wallpaper(dark, 1920, 1080), lf / "fullscreenpreview.png")
        if jpeg(lf / "fullscreenpreview.png", lf / "fullscreenpreview.jpg"):
            (lf / "fullscreenpreview.png").unlink()
        render(wallpaper(dark, 1920, 1080), lf / "preview.png", w=600, h=338)
    render(boot_background(), d / "boot/background.png")
    render(selection(144, 28), d / "boot/refind/selection_big.png")
    render(selection(64, 14), d / "boot/refind/selection_small.png")
    render(icon_logo(128), d / "boot/refind/os_kabalos.png")
    render(icon_undo(128), d / "boot/refind/os_undo.png")
    render(icon_logo(220), d / "plymouth/watermark.png")
    print("artwork written to", d)


if __name__ == "__main__":
    main(sys.argv[1])
