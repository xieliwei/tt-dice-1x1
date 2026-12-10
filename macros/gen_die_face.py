#!/usr/bin/env python3
"""Metal4 five-pip die face for the Tiny Tapeout gf180mcuD 1x1 tile.

Official silicon-art macro (GDS + LEF). Art is only on Metal4 (GDS 46/0),
which is the TT logo layer for this PDK. The macro sits in the open gap
between the first VGND strap and the next VPWR strap so it cannot short
the power rails. Rectangles only; every feature is above the Metal4
minimum width, spacing, and area.

Run from anywhere:  python macros/gen_die_face.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import gdstk
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]

CELL = "die_face"
# TT gf180mcuD: tech.py logo_layer / prboundary_layer.
METAL4 = (46, 0)
PR_BNDRY = (0, 0)

# Macro size (µm). Inset keeps routed Metal4 at least 1 µm from the art.
MACRO = 28.0
INSET = 1.0
# Die coordinates of the macro origin. Gap is VGND 23.780 .. VPWR 57.750.
ORIGIN = (26.765, 66.360)

# Straps measured from the hardened tt_um_dice.lef (Metal4, full height).
VPWR = [
    (18.880, 20.480),
    (57.750, 59.350),
    (96.620, 98.220),
    (135.490, 137.090),
    (174.360, 175.960),
    (213.230, 214.830),
    (252.100, 253.700),
    (290.970, 292.570),
    (329.840, 331.440),
]
VGND = [
    (22.180, 23.780),
    (61.050, 62.650),
    (99.920, 101.520),
    (138.790, 140.390),
    (177.660, 179.260),
    (216.530, 218.130),
    (255.400, 257.000),
    (294.270, 295.870),
    (333.140, 334.740),
]
STRAP_Y = (3.620, 157.100)
DIE = (346.64, 160.72)
# Keep the macro this far from any strap so a later halo cannot notch it.
PDN_HALO = 1.5

# Metal4 rules we stay above (thin Metal4 is 0.28/0.28/0.1444;
# the thick-top LEF interpretation is 0.44/0.46/0.5625). Wide-metal
# spacing (both sides > 10 µm) is avoided by keeping thickness <= 10.
MIN_WIDTH = 0.46
MIN_SPACE = 0.60
MIN_AREA = 0.5625
GRID = 0.005


def snap(v: float) -> float:
    n = round(v / GRID)
    snapped = n * GRID
    if abs(snapped - v) > 1e-9:
        raise SystemExit(f"{v} is not on the {GRID} µm grid")
    return round(snapped, 5)


def art_rects() -> list[tuple[float, float, float, float]]:
    """Local rectangles: square frame plus the five pips of face 5."""
    x0, y0 = INSET, INSET
    x1, y1 = MACRO - INSET, MACRO - INSET
    t = 2.0
    # Frame. Corners meet on an edge (same layer, touching is legal).
    frame = [
        (x0, y0, x1, y0 + t),
        (x0, y1 - t, x1, y1),
        (x0, y0 + t, x0 + t, y1 - t),
        (x1 - t, y0 + t, x1, y1 - t),
    ]
    # 4.5 µm pips. Centers are symmetric about the macro center.
    s = 4.5
    left, bot = 5.2, 5.2
    right, top = 18.3, 18.3
    c = 11.75
    pips = [
        (left, bot, left + s, bot + s),
        (right, bot, right + s, bot + s),
        (c, c, c + s, c + s),
        (left, top, left + s, top + s),
        (right, top, right + s, top + s),
    ]
    rects = frame + pips
    for r in rects:
        for v in r:
            snap(v)
    return rects


def gap(a, b) -> float:
    """Edge gap between two rects. 0 if they touch or overlap."""
    ax0, ay0, ax1, ay1 = a
    bx0, by0, bx1, by1 = b
    if ax1 < bx0:
        dx = bx0 - ax1
    elif bx1 < ax0:
        dx = ax0 - bx1
    else:
        dx = 0.0
    if ay1 < by0:
        dy = by0 - ay1
    elif by1 < ay0:
        dy = ay0 - by1
    else:
        dy = 0.0
    if dx == 0.0 and dy == 0.0:
        return 0.0
    if dx == 0.0:
        return dy
    if dy == 0.0:
        return dx
    return (dx * dx + dy * dy) ** 0.5


def check(rects: list[tuple[float, float, float, float]]) -> None:
    for i, (x0, y0, x1, y1) in enumerate(rects):
        w, h = x1 - x0, y1 - y0
        if w < MIN_WIDTH or h < MIN_WIDTH:
            raise SystemExit(f"rect {i} width {w} x {h} < {MIN_WIDTH}")
        if w * h < MIN_AREA:
            raise SystemExit(f"rect {i} area {w * h} < {MIN_AREA}")
        if w > 10 and h > 10:
            raise SystemExit(f"rect {i} is wide metal on both axes")
        if x0 < 0 or y0 < 0 or x1 > MACRO or y1 > MACRO:
            raise SystemExit(f"rect {i} is outside the macro")
    for i in range(len(rects)):
        for j in range(i + 1, len(rects)):
            g = gap(rects[i], rects[j])
            if 0 < g < MIN_SPACE:
                raise SystemExit(f"spacing {g:.3f} between rects {i} and {j}")

    mx, my = ORIGIN
    metal_box = (mx + INSET, my + INSET, mx + MACRO - INSET, my + MACRO - INSET)
    macro_box = (mx, my, mx + MACRO, my + MACRO)
    for name, straps in (("VPWR", VPWR), ("VGND", VGND)):
        for x0, x1 in straps:
            strap = (x0, STRAP_Y[0], x1, STRAP_Y[1])
            g_metal = gap(metal_box, strap)
            g_macro = gap(macro_box, strap)
            if g_metal < 2.0:
                raise SystemExit(f"art is {g_metal:.3f} µm from {name} {x0}-{x1}")
            if g_macro <= PDN_HALO:
                raise SystemExit(
                    f"macro is {g_macro:.3f} µm from {name}, halo is {PDN_HALO}"
                )
    if macro_box[2] > DIE[0] or macro_box[3] > DIE[1]:
        raise SystemExit("macro is outside the die")
    # Top-edge pins live at y ~= 159.7. Stay well below them.
    if macro_box[3] > 150:
        raise SystemExit("macro is too close to the top pin row")


def write_lef(path: Path) -> None:
    path.write_text(
        "\n".join(
            [
                "# Metal4 obstruction only. No signal or power pins.",
                "VERSION 5.8 ;",
                "NAMESCASESENSITIVE ON ;",
                'DIVIDERCHAR "/" ;',
                'BUSBITCHARS "[]" ;',
                "UNITS",
                "   DATABASE MICRONS 1000 ;",
                "END UNITS",
                "",
                f"MACRO {CELL}",
                "   CLASS COVER ;",
                f"   FOREIGN {CELL} 0 0 ;",
                f"   SIZE {MACRO:.3f} BY {MACRO:.3f} ;",
                "   SYMMETRY X Y ;",
                "   OBS",
                "      LAYER Metal4 ;",
                f"         RECT 0.000 0.000 {MACRO:.3f} {MACRO:.3f} ;",
                "   END",
                f"END {CELL}",
                "",
            ]
        ),
        encoding="utf-8",
    )


def write_gds(path: Path, rects) -> None:
    lib = gdstk.Library(unit=1e-6, precision=1e-9)
    cell = lib.new_cell(CELL)
    cell.add(
        gdstk.rectangle((0, 0), (MACRO, MACRO), layer=PR_BNDRY[0], datatype=PR_BNDRY[1])
    )
    for x0, y0, x1, y1 in rects:
        cell.add(
            gdstk.rectangle((x0, y0), (x1, y1), layer=METAL4[0], datatype=METAL4[1])
        )
    lib.write_gds(path)
    svg = path.with_suffix(".svg")
    cell.write_svg(svg)


def render(rects) -> None:
    docs = ROOT / "docs"
    docs.mkdir(exist_ok=True)

    # Zoomed face. 24 px/µm, then left as a crisp image.
    ppm = 24
    pad = 12
    n = int(MACRO * ppm) + 2 * pad
    face = Image.new("RGB", (n, n), (18, 16, 14))
    draw = ImageDraw.Draw(face)
    draw.rectangle([pad - 1, pad - 1, n - pad, n - pad], outline=(90, 70, 40))

    def pix(x, y, x2, y2):
        return [
            pad + x * ppm,
            n - pad - y2 * ppm,
            pad + x2 * ppm,
            n - pad - y * ppm,
        ]

    for x0, y0, x1, y1 in rects:
        draw.rectangle(pix(x0, y0, x1, y1), fill=(232, 196, 96))
    face.save(docs / "die_face.png", optimize=True)

    # Whole tile, straps dim, art bright, with a zoom box.
    scale = 3
    tw, th = int(DIE[0] * scale) + 1, int(DIE[1] * scale) + 1
    tile = Image.new("RGB", (tw, th), (32, 36, 28))
    td = ImageDraw.Draw(tile)

    def tpix(x0, y0, x1, y1, fill):
        td.rectangle(
            [x0 * scale, th - y1 * scale, x1 * scale, th - y0 * scale],
            fill=fill,
        )

    for x0, x1 in VPWR:
        tpix(x0, STRAP_Y[0], x1, STRAP_Y[1], (150, 64, 52))
    for x0, x1 in VGND:
        tpix(x0, STRAP_Y[0], x1, STRAP_Y[1], (52, 110, 86))
    mx, my = ORIGIN
    for x0, y0, x1, y1 in rects:
        tpix(mx + x0, my + y0, mx + x1, my + y1, (240, 206, 110))
    tile.save(docs / "die_on_tile.png", optimize=True)


def main() -> None:
    rects = art_rects()
    check(rects)
    macros = ROOT / "macros"
    write_gds(macros / "die_face.gds", rects)
    write_lef(macros / "die_face.lef")
    render(rects)

    # Read back the GDS so the file we ship matches the checker.
    lib = gdstk.read_gds(macros / "die_face.gds")
    cells = {c.name: c for c in lib.cells}
    if CELL not in cells:
        raise SystemExit(f"GDS is missing {CELL}")
    polys = cells[CELL].polygons
    metal = [p for p in polys if (p.layer, p.datatype) == METAL4]
    bound = [p for p in polys if (p.layer, p.datatype) == PR_BNDRY]
    if len(metal) != len(rects) or len(bound) != 1:
        raise SystemExit(f"unexpected geometry: {len(metal)} metal, {len(bound)} boundary")
    print(f"wrote {CELL}: {len(rects)} Metal4 rects, macro {MACRO} µm at {ORIGIN}")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(exc, file=sys.stderr)
        raise
