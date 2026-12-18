#!/usr/bin/env python3
"""Make the Kabalos KDE color schemes from KDE's Breeze schemes.

    python3 branding/make-colorschemes.py BreezeDark.colors BreezeLight.colors

Writes the KabalosDark and KabalosLight schemes (Breeze with teal-tinted greys
and the Kabalos teal accent) into the installed system's color-schemes folder,
and /etc/xdg/kdeglobals with the dark colors as the system default.
"""
import colorsys
import pathlib
import re
import sys

TARGET = pathlib.Path(__file__).resolve().parent.parent / "iso/airootfs/usr/share/kabalos/target"
OUT = TARGET / "usr/share/color-schemes"

ACCENTS = {
    "dark": {
        "61,174,233": "32,178,200",   # accent / focus / selection
        "30,87,116": "18,78,90",      # alternate selection
        "29,153,243": "62,242,200",   # links
        "253,188,75": "62,242,200",
    },
    "light": {
        "61,174,233": "20,150,170",
        "30,87,116": "160,215,222",
        "29,153,243": "16,130,150",
        "41,128,185": "16,130,150",
    },
}


def tint(rgb, dark):
    r, g, b = (int(x) for x in rgb.split(","))
    if max(r, g, b) - min(r, g, b) > 18:      # a real colour: keep it
        return rgb
    h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    if dark:
        s = 0.20 if l < 0.5 else 0.06
        l = l * 0.9 if l < 0.5 else l
    else:
        s = 0.12 if l > 0.5 else 0.08
    nr, ng, nb = colorsys.hls_to_rgb(190 / 360, l, s)
    return f"{round(nr * 255)},{round(ng * 255)},{round(nb * 255)}"


def convert(src, kind):
    dark = kind == "dark"
    text = pathlib.Path(src).read_text()
    out = []
    for line in text.splitlines():
        m = re.match(r"^([A-Za-z]+)=(\d+,\d+,\d+)$", line)
        if m:
            key, val = m.groups()
            val = ACCENTS[kind].get(val, tint(val, dark))
            line = f"{key}={val}"
        elif line.startswith("Name=") or line.startswith("Name["):
            if not line.startswith("Name="):
                continue
            line = "Name=Kabalos " + ("Dark" if dark else "Light")
        elif line.startswith("ColorScheme="):
            line = "ColorScheme=Kabalos" + ("Dark" if dark else "Light")
        out.append(line)
    name = "KabalosDark" if dark else "KabalosLight"
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{name}.colors").write_text("\n".join(out) + "\n")
    print("wrote", OUT / f"{name}.colors")
    if dark:   # system-wide defaults for new users: colours, Kabalos icons, Kabalos global theme
        body = "\n".join(out)
        groups = re.split(r"(?m)^(?=\[)", body)
        keep = [g for g in groups if g.startswith("[Colors:") or g.startswith("[WM]")]
        kdeglobals = ("# Kabalos OS defaults (made by branding/make-colorschemes.py)\n"
                      "[General]\nColorScheme=KabalosDark\n\n"
                      "[Icons]\nTheme=kabalos\n\n"
                      "[KDE]\nLookAndFeelPackage=org.kabalos.dark\nwidgetStyle=Breeze\n\n"
                      + "".join(keep).rstrip() + "\n")
        kg = TARGET / "etc/xdg/kdeglobals"
        kg.write_text(kdeglobals)
        print("wrote", kg)


if __name__ == "__main__":
    convert(sys.argv[1], "dark")
    convert(sys.argv[2], "light")
