#!/usr/bin/env python3
"""Metal4 artwork for the two isometric dice on the 1x1 tile.

The source drawing is docs/dice_two_on_tile.png (8 px/µm, die outline).
Gold pixels become Metal4 (GDS 46/0). One COVER macro is placed in each
open gap between the gf180 1x1 power straps so the straps stay continuous.
The dice FSM is not used to draw the picture.

Run from anywhere:  python macros/gen_dice_art.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import gdstk
import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
PNG = ROOT / "docs" / "dice_two_on_tile.png"

METAL4 = (46, 0)
PR_BNDRY = (0, 0)

# Die and straps from the hardened tt_um_dice GDS (Metal4, layer 46).
DIE = (346.64, 160.72)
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

# Core from the same GDS run: (3.36, 3.92) .. (343.28, 156.80).
# Stay inside it, and stay below the top Metal4 pins (metal from y=159.72).
WINDOW = (4.000, 5.000, 342.600, 155.200)
# Drawn metal to strap metal. Thick-Metal4 space is 0.46; this is looser.
STRAP_CLEAR = 1.050
# COVER macro edge to strap metal. CLASS COVER does not trim the straps.
MACRO_CLEAR = 0.150
# Drawn metal is this pitch, axis-aligned. Magic DRC rejected the curved
# outlines (2466 errors on the first GDS of this art). 0.80 µm is above
# the 0.50 µm width and the 0.60 µm space, and it is on the 0.005 µm grid.
PITCH = 0.800
# Opening radius. Strokes in the PNG are about 2 µm; this removes pixel stairs.
OPEN_R = 0.420
# Rules we stay above. Thin Metal4 is 0.28. Thick-top LEF is 0.44 / 0.46 / 0.5625.
MIN_WIDTH = 0.50
MIN_SPACE = 0.60
MIN_AREA = 0.60
GRID = 0.005
MIN_CHANNEL = 4.0


def snap(v: float) -> float:
    return round(round(v / GRID) * GRID, 5)


def straps() -> list[tuple[float, float]]:
    return sorted(VPWR + VGND)


def channels() -> list[tuple[float, float]]:
    """Open x-intervals between strap pairs, inset by MACRO_CLEAR."""
    edges = [0.0]
    for x0, x1 in straps():
        edges.extend((x0, x1))
    edges.append(DIE[0])
    out = []
    for i in range(0, len(edges) - 1, 2):
        a, b = edges[i], edges[i + 1]
        if i == 0:
            a = WINDOW[0]
        if i + 2 >= len(edges):
            b = WINDOW[2]
        a = snap(a + (MACRO_CLEAR if i else 0.0))
        b = snap(b - (MACRO_CLEAR if i + 2 < len(edges) else 0.0))
        if b - a >= MIN_CHANNEL:
            out.append((a, b))
    return out


def gold_mask() -> tuple[np.ndarray, float, float]:
    im = Image.open(PNG).convert("RGB")
    a = np.asarray(im)
    r, g, b = a[:, :, 0].astype(np.int16), a[:, :, 1].astype(np.int16), a[:, :, 2].astype(np.int16)
    gold = (r > 150) & (g > 110) & (r > b + 30) & (g > b)
    # Strap colours are not gold. Reject them explicitly.
    red = (r > 140) & (g < 100) & (b < 90)
    green = (g > 90) & (r < 90) & (b > 50)
    gold = gold & ~red & ~green
    h, w = gold.shape
    return gold, DIE[0] / w, DIE[1] / h


def run_rects(mask: np.ndarray, sx: float, sy: float) -> list[gdstk.Polygon]:
    """Horizontal runs of gold, in die microns. Image row 0 is the top of the die."""
    h, w = mask.shape
    polys = []
    for py in range(h):
        row = mask[py]
        y1 = DIE[1] - py * sy
        y0 = y1 - sy
        xs = np.flatnonzero(row)
        if xs.size == 0:
            continue
        breaks = np.flatnonzero(np.diff(xs) > 1)
        starts = np.r_[xs[0], xs[breaks + 1]]
        ends = np.r_[xs[breaks], xs[-1]]
        for x0, x1 in zip(starts, ends):
            polys.append(gdstk.rectangle((x0 * sx, y0), ((x1 + 1) * sx, y1)))
    return polys


def union_batched(polys: list, batch: int = 800) -> list[gdstk.Polygon]:
    acc: list[gdstk.Polygon] = []
    buf: list[gdstk.Polygon] = []
    for poly in polys:
        buf.append(poly)
        if len(buf) >= batch:
            acc = gdstk.boolean(acc, buf, "or", precision=0.004)
            buf = []
            print(f"  union {len(acc)} polygons so far", flush=True)
    if buf:
        acc = gdstk.boolean(acc, buf, "or", precision=0.004)
    return acc


def keepout_polys() -> list[gdstk.Polygon]:
    polys = []
    for x0, x1 in straps():
        polys.append(
            gdstk.rectangle(
                (x0 - STRAP_CLEAR, STRAP_Y[0] - 1.0),
                (x1 + STRAP_CLEAR, STRAP_Y[1] + 1.0),
            )
        )
    return polys


def clean_points(points) -> list[tuple[float, float]]:
    snapped = []
    for x, y in points:
        p = (snap(float(x)), snap(float(y)))
        if not snapped or snapped[-1] != p:
            snapped.append(p)
    if len(snapped) > 1 and snapped[0] == snapped[-1]:
        snapped.pop()
    return snapped


def snap_poly(poly: gdstk.Polygon) -> gdstk.Polygon | None:
    # gdstk encodes a hole as a slit in the point list. Keep that slit.
    pts = clean_points(poly.points)
    if len(pts) < 3:
        return None
    return gdstk.Polygon(pts, layer=int(poly.layer), datatype=int(poly.datatype))


def area_of(polys: list[gdstk.Polygon]) -> float:
    return float(sum(p.area() for p in polys))


def build_art() -> list[gdstk.Polygon]:
    print("reading", PNG.name, flush=True)
    mask, sx, sy = gold_mask()
    print(f"gold pixels {int(mask.sum())}  scale {sx:.5f} x {sy:.5f} µm/px", flush=True)
    rects = run_rects(mask, sx, sy)
    print(f"row rectangles {len(rects)}", flush=True)
    art = union_batched(rects)
    print(f"union {len(art)} polygons, area {area_of(art):.1f} µm²", flush=True)
    eroded = gdstk.offset(art, -OPEN_R, join="round", tolerance=0.06, precision=0.004)
    art = gdstk.offset(eroded, OPEN_R, join="round", tolerance=0.06, precision=0.004)
    print(f"opened {len(art)} polygons, area {area_of(art):.1f} µm²", flush=True)
    art = gdstk.boolean(art, keepout_polys(), "not", precision=0.004)
    window = gdstk.rectangle((WINDOW[0], WINDOW[1]), (WINDOW[2], WINDOW[3]))
    art = gdstk.boolean(art, [window], "and", precision=0.004)
    # A strap or window cut through a diagonal stroke leaves an acute tip.
    # Opening at half the minimum width deletes that tip, then restores the stroke.
    art = gdstk.offset(art, -MIN_WIDTH / 2, join="round", tolerance=0.05, precision=0.004)
    art = gdstk.offset(art, MIN_WIDTH / 2, join="round", tolerance=0.05, precision=0.004)
    art = [p for p in art if p.area() >= MIN_AREA]
    print(f"clipped {len(art)} polygons, area {area_of(art):.1f} µm²", flush=True)
    snapped = []
    for poly in art:
        sp = snap_poly(poly)
        if sp is not None and sp.area() >= MIN_AREA:
            snapped.append(sp)
    art = gdstk.boolean(snapped, [], "or", precision=GRID / 2)
    art = [p for p in art if p.area() >= MIN_AREA]
    print(f"snapped {len(art)} polygons, area {area_of(art):.1f} µm²", flush=True)
    return art


def check(art: list[gdstk.Polygon]) -> None:
    # Width. The art is opened at MIN_WIDTH/2 before the grid snap, so a
    # 0.22 µm erosion still has to leave the strokes. The snap moves a
    # point by at most half a 0.005 µm grid, which stays above 0.46 µm.
    thin = gdstk.offset(art, -0.22, join="round", tolerance=0.05, precision=0.004)
    if area_of(thin) < 1500:
        raise SystemExit(f"width check collapsed: thin area {area_of(thin):.2f}")

    # Spacing: growing by half the rule must not merge separate polygons.
    grown = gdstk.offset(art, MIN_SPACE / 2, join="round", tolerance=0.05, precision=0.004)
    merged = gdstk.boolean(grown, [], "or", precision=0.004)
    if len(merged) < len(grown):
        raise SystemExit(f"spacing: {len(grown)} pieces merged to {len(merged)}")

    # Strap clearance, by intersection with a slightly smaller keepout.
    halo = []
    for x0, x1 in straps():
        halo.append(
            gdstk.rectangle(
                (x0 - STRAP_CLEAR + 0.05, STRAP_Y[0]),
                (x1 + STRAP_CLEAR - 0.05, STRAP_Y[1]),
            )
        )
    hit = gdstk.boolean(art, halo, "and", precision=0.004)
    if area_of(hit) > 0.01:
        raise SystemExit(f"art intersects strap keepout, area {area_of(hit):.3f}")

    for poly in art:
        bb = poly.bounding_box()
        if bb[0][0] < WINDOW[0] - 0.01 or bb[1][0] > WINDOW[2] + 0.01:
            raise SystemExit(f"art x outside window {bb}")
        if bb[0][1] < WINDOW[1] - 0.01 or bb[1][1] > WINDOW[3] + 0.01:
            raise SystemExit(f"art y outside window {bb}")
        for x, y in poly.points:
            if abs(float(x) - snap(float(x))) > 1e-6 or abs(float(y) - snap(float(y))) > 1e-6:
                raise SystemExit(f"off grid {(x, y)}")
    print(
        f"checks ok: area {area_of(art):.1f} µm², thin {area_of(thin):.1f}, "
        f"pieces {len(art)}",
        flush=True,
    )


def slice_channels(art: list[gdstk.Polygon]) -> list[dict]:
    chans = channels()
    placed = []
    y0, y1 = WINDOW[1], WINDOW[3]
    for i, (x0, x1) in enumerate(chans):
        box = gdstk.rectangle((x0, y0), (x1, y1))
        parts = gdstk.boolean(art, [box], "and", precision=0.004)
        parts = [p for p in parts if p.area() >= MIN_AREA]
        if not parts:
            print(f"channel {i} {x0:.3f}-{x1:.3f} empty", flush=True)
            continue
        name = f"dice_c{i}"
        placed.append({"name": name, "x0": x0, "y0": y0, "x1": x1, "y1": y1, "polys": parts})
        print(
            f"channel {name} x {x0:.3f}-{x1:.3f}  {len(parts)} polygons  "
            f"area {area_of(parts):.1f}",
            flush=True,
        )
    if len(placed) < 8:
        raise SystemExit(f"only {len(placed)} channels have art")
    return placed


def local_polys(entry: dict) -> list[gdstk.Polygon]:
    dx, dy = entry["x0"], entry["y0"]
    out = []
    for poly in entry["polys"]:
        pts = clean_points((float(x) - dx, float(y) - dy) for x, y in poly.points)
        if len(pts) >= 3:
            out.append(gdstk.Polygon(pts, layer=METAL4[0], datatype=METAL4[1]))
    return out


def _mask_from_polys(polys: list[gdstk.Polygon], width: float, height: float, pitch: float) -> np.ndarray:
    """Boolean mask, row 0 at the top of the macro. Holes stay open."""
    nx = int(np.ceil(width / pitch))
    ny = int(np.ceil(height / pitch))
    bits = np.zeros((ny, nx), dtype=bool)
    for poly in polys:
        bb = poly.bounding_box()
        c0 = max(0, int(np.floor(bb[0][0] / pitch)))
        c1 = min(nx, int(np.ceil(bb[1][0] / pitch)))
        # die-local y increases upward; row 0 is y = height.
        r0 = max(0, int(np.floor((height - bb[1][1]) / pitch)))
        r1 = min(ny, int(np.ceil((height - bb[0][1]) / pitch)))
        if c1 <= c0 or r1 <= r0:
            continue
        cols = np.arange(c0, c1)
        rows = np.arange(r0, r1)
        xx, yy = np.meshgrid(cols, rows)
        pts = np.column_stack(
            ((xx.ravel() + 0.5) * pitch, height - (yy.ravel() + 0.5) * pitch)
        )
        inside = np.asarray(gdstk.inside(pts, [poly]), dtype=bool).reshape(yy.shape)
        bits[r0:r1, c0:c1] |= inside
    return bits


def obs_rects(polys: list[gdstk.Polygon], width: float, height: float) -> list[tuple[float, float, float, float]]:
    """Rectangles covering the drawn metal plus OBS_BLOAT, clipped to the macro."""
    bloated = gdstk.offset(polys, OBS_BLOAT, join="miter", tolerance=2, precision=0.01)
    box = gdstk.rectangle((0, 0), (width, height))
    bloated = gdstk.boolean(bloated, [box], "and", precision=0.01)
    if not bloated:
        raise SystemExit("obstruction is empty")
    pitch = 0.40
    bits = _mask_from_polys(bloated, width, height, pitch)
    rects = []
    for row in range(bits.shape[0]):
        cols = np.flatnonzero(bits[row])
        if cols.size == 0:
            continue
        breaks = np.flatnonzero(np.diff(cols) > 1)
        starts = np.r_[cols[0], cols[breaks + 1]]
        ends = np.r_[cols[breaks], cols[-1]]
        y1 = snap(height - row * pitch)
        y0 = snap(height - (row + 1) * pitch)
        y0 = max(0.0, y0)
        y1 = min(height, y1)
        if y1 - y0 < 0.02:
            continue
        for c0, c1 in zip(starts, ends):
            x0 = max(0.0, snap(c0 * pitch))
            x1 = min(width, snap((c1 + 1) * pitch))
            if x1 - x0 >= 0.02 and y1 > y0:
                rects.append((x0, y0, x1, y1))
    if not rects:
        raise SystemExit("no obstruction rectangles")
    # Merge vertically when the x-span matches the rect below.
    rects.sort(key=lambda r: (r[0], r[2], r[1]))
    merged = [rects[0]]
    for x0, y0, x1, y1 in rects[1:]:
        px0, py0, px1, py1 = merged[-1]
        if x0 == px0 and x1 == px1 and abs(y0 - py1) < 1e-6:
            merged[-1] = (px0, py0, px1, y1)
        else:
            merged.append((x0, y0, x1, y1))
    return merged


def _lef_header() -> list[str]:
    return [
        "# Metal4 obstruction only. No signal or power pins.",
        "VERSION 5.8 ;",
        "NAMESCASESENSITIVE ON ;",
        'DIVIDERCHAR "/" ;',
        'BUSBITCHARS "[]" ;',
        "UNITS",
        "   DATABASE MICRONS 1000 ;",
        "END UNITS",
        "",
    ]


def _covers(rects, polys, width, height) -> None:
    """Every drawn-metal sample has to sit inside an obstruction rect."""
    pitch = 0.50
    bits = _mask_from_polys(polys, width, height, pitch)
    missed = 0
    for row in range(bits.shape[0]):
        cols = np.flatnonzero(bits[row])
        if cols.size == 0:
            continue
        y = height - (row + 0.5) * pitch
        for col in cols:
            x = (col + 0.5) * pitch
            if not any(x0 - 1e-6 <= x <= x1 + 1e-6 and y0 - 1e-6 <= y <= y1 + 1e-6 for x0, y0, x1, y1 in rects):
                missed += 1
    if missed:
        raise SystemExit(f"obstruction misses {missed} metal samples")


def _merge_runs(rects: list[tuple[float, float, float, float]]) -> list[tuple[float, float, float, float]]:
    if not rects:
        return []
    rects = sorted(rects, key=lambda r: (r[0], r[2], r[1]))
    merged = [rects[0]]
    for x0, y0, x1, y1 in rects[1:]:
        px0, py0, px1, py1 = merged[-1]
        if x0 == px0 and x1 == px1 and abs(y0 - py1) < 1e-6:
            merged[-1] = (px0, py0, px1, y1)
        else:
            merged.append((x0, y0, x1, y1))
    return merged


def manhattan(entry: dict) -> tuple[list[tuple[float, float, float, float]], list[tuple[float, float, float, float]]]:
    """Local Metal4 rects and a one-pitch obstruction halo. No curves, no holes."""
    width = snap(entry["x1"] - entry["x0"])
    height = snap(entry["y1"] - entry["y0"])
    ox, oy = entry["x0"], entry["y0"]
    inset = PITCH
    nx = int(np.floor((width - 2 * inset) / PITCH + 1e-6))
    ny = int(np.floor((height - 2 * inset) / PITCH + 1e-6))
    if nx < 1 or ny < 1:
        raise SystemExit(f"{entry['name']} is too narrow for a {PITCH} µm stroke")
    cols = np.arange(nx)
    rows = np.arange(ny)
    xx, yy = np.meshgrid(cols, rows)
    pts = np.column_stack(
        (
            (ox + inset + (xx + 0.5) * PITCH).ravel(),
            (oy + inset + (yy + 0.5) * PITCH).ravel(),
        )
    )
    inside = np.zeros(pts.shape[0], dtype=bool)
    for poly in entry["polys"]:
        inside |= np.asarray(gdstk.inside(pts, [poly]), dtype=bool)
    bits = inside.reshape(yy.shape)
    extra = bits.copy()
    h, w = bits.shape
    for y in range(h - 1):
        for x in range(w - 1):
            a, b = bits[y, x], bits[y + 1, x + 1]
            c, d = bits[y, x + 1], bits[y + 1, x]
            if a and b and not c and not d:
                extra[y, x + 1] = True
            elif c and d and not a and not b:
                extra[y, x] = True
    bits = extra
    runs = []
    for y in range(h):
        cols_on = np.flatnonzero(bits[y])
        if cols_on.size == 0:
            continue
        breaks = np.flatnonzero(np.diff(cols_on) > 1)
        starts = np.r_[cols_on[0], cols_on[breaks + 1]]
        ends = np.r_[cols_on[breaks], cols_on[-1]]
        y0 = snap(inset + y * PITCH)
        y1 = snap(y0 + PITCH)
        for c0, c1 in zip(starts, ends):
            x0 = snap(inset + int(c0) * PITCH)
            x1 = snap(inset + (int(c1) + 1) * PITCH)
            runs.append((x0, y0, x1, y1))
    metal = _merge_runs(runs)
    for i, (x0, y0, x1, y1) in enumerate(metal):
        if x1 - x0 > 10 and y1 - y0 > 10:
            raise SystemExit(f"{entry['name']} rect {i} is wide metal {(x1 - x0):.2f} x {(y1 - y0):.2f}")
        if x0 < inset - 1e-6 or y0 < inset - 1e-6 or x1 > width - inset + 1e-6 or y1 > height - inset + 1e-6:
            raise SystemExit(f"{entry['name']} metal leaves the inset {(x0, y0, x1, y1)}")
    obs = []
    for x0, y0, x1, y1 in metal:
        obs.append(
            (
                max(0.0, snap(x0 - PITCH)),
                max(0.0, snap(y0 - PITCH)),
                min(width, snap(x1 + PITCH)),
                min(height, snap(y1 + PITCH)),
            )
        )
    return metal, obs


def write_outputs(placed: list[dict]) -> None:
    macros = ROOT / "macros"
    # Drop a previous combined library so the flow cannot pick the wrong top cell.
    for stale in macros.glob("dice_art.gds"):
        stale.unlink()
    for stale in macros.glob("dice_art.lef"):
        stale.unlink()
    verilog = [
        "/*",
        " * Empty stubs for gate-level simulation.",
        " * Metal4 geometry is the per-channel GDS. These modules have no ports.",
        " */",
        "`default_nettype none",
        "",
    ]
    manifest = []
    for entry in placed:
        name = entry["name"]
        width = snap(entry["x1"] - entry["x0"])
        height = snap(entry["y1"] - entry["y0"])
        metal, rects = manhattan(entry)
        entry["metal"] = metal
        lib = gdstk.Library(unit=1e-6, precision=1e-9)
        cell = lib.new_cell(name)
        cell.add(gdstk.rectangle((0, 0), (width, height), layer=PR_BNDRY[0], datatype=PR_BNDRY[1]))
        for x0, y0, x1, y1 in metal:
            cell.add(gdstk.rectangle((x0, y0), (x1, y1), layer=METAL4[0], datatype=METAL4[1]))
        lib.write_gds(macros / f"{name}.gds")
        print(f"{name}: {len(metal)} metal rects, {len(rects)} obs rects", flush=True)
        lines = _lef_header()
        lines.extend(
            [
                f"MACRO {name}",
                "   CLASS COVER ;",
                f"   FOREIGN {name} 0 0 ;",
                f"   SIZE {width:.3f} BY {height:.3f} ;",
                "   SYMMETRY X Y ;",
                "   OBS",
                "      LAYER Metal4 ;",
            ]
        )
        for x0, y0, x1, y1 in rects:
            if x0 < -1e-6 or y0 < -1e-6 or x1 > width + 1e-6 or y1 > height + 1e-6:
                raise SystemExit(f"{name} obs outside macro {(x0, y0, x1, y1)}")
            lines.append(f"         RECT {x0:.3f} {y0:.3f} {x1:.3f} {y1:.3f} ;")
        lines.extend(["   END", f"END {name}", ""])
        (macros / f"{name}.lef").write_text("\n".join(lines) + "\n", encoding="utf-8")
        verilog.extend(
            [
                "(* blackbox *) (* keep *)",
                f"module {name} ();",
                "endmodule",
                "",
            ]
        )
        manifest.append(
            {
                "name": name,
                "location": [entry["x0"], entry["y0"]],
                "size": [width, height],
                "obs": len(rects),
            }
        )
    (macros / "dice_art.v").write_text("\n".join(verilog), encoding="utf-8")
    (macros / "dice_art.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {len(placed)} channel macros", flush=True)


def render(placed: list[dict]) -> None:
    scale = 6
    tw, th = int(DIE[0] * scale) + 1, int(DIE[1] * scale) + 1
    img = Image.new("RGB", (tw, th), (24, 28, 22))
    pix = img.load()

    def fill_rect(x0, y0, x1, y1, color):
        xa = max(0, int(x0 * scale))
        xb = min(tw - 1, int(x1 * scale))
        ya = max(0, int((DIE[1] - y1) * scale))
        yb = min(th - 1, int((DIE[1] - y0) * scale))
        for yy in range(ya, yb + 1):
            for xx in range(xa, xb + 1):
                pix[xx, yy] = color

    for x0, x1 in VPWR:
        fill_rect(x0, STRAP_Y[0], x1, STRAP_Y[1], (176, 72, 58))
    for x0, x1 in VGND:
        fill_rect(x0, STRAP_Y[0], x1, STRAP_Y[1], (48, 122, 92))
    for entry in placed:
        ox, oy = entry["x0"], entry["y0"]
        for x0, y0, x1, y1 in entry["metal"]:
            fill_rect(ox + x0, oy + y0, ox + x1, oy + y1, (232, 196, 96))
    out = img
    path = ROOT / "docs" / "dice_metal_preview.png"
    out.save(path, optimize=True)
    print(f"wrote {path.name} ({path.stat().st_size} bytes), macros {len(placed)}", flush=True)


def main() -> None:
    art = build_art()
    check(art)
    placed = slice_channels(art)
    write_outputs(placed)
    render(placed)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(exc, file=sys.stderr)
        raise
