# SPDX-License-Identifier: Apache-2.0
"""Build datasheet.html from datasheet_src.html.

Embeds the die-face drawings and fills the animation rates and the
post-route slack table. Same layout as the QR sheet
(docs/datasheet/datasheet_src.html + build.py -> datasheet.html).

Run from the repo root:  python docs/datasheet/build.py
Run from this directory: python build.py
"""

import base64
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
DOCS = HERE.parent
ROOT = DOCS.parent

# docs/info.md: each project-page image under 512 kb, all of them under 1 MB.
# 512 * 1024 is the stricter reading that still treats "kb" as a file size.
# QR's builder does not check; its frame PNG is a few kilobytes. These
# drawings are larger, so this script refuses a file that would not pass
# that page limit.
MAX_EACH = 512 * 1024
MAX_ALL = 1024 * 1024

# Default build steps a face every ANIM_DIV+1 clocks (compare is >=).
ANIM_CLOCKS = 65535 + 1
F_DOC_HZ = 10_000_000
PERIOD_NS = 20.0
F_STA_HZ = 1e9 / PERIOD_NS

# Post-PnR slack from Actions run 48614244572, commit 800e360.
# setup WNS ns, setup TNS ns, setup violation count, hold WNS ns.
STA = [
    ("nom_tt_025C_3v30", 8.060529361014451, 0.0, 0, 0.8157241779603182),
    ("nom_ss_125C_3v00", -1.0326637615089886, -5.203974287678112, 9, 1.9375290809051737),
    ("nom_ff_n40C_3v60", 11.42307525347225, 0.0, 0, 0.34889669918472993),
    ("min_tt_025C_3v30", 8.148288496790178, 0.0, 0, 0.8144749549776795),
    ("min_ss_125C_3v00", -0.820357138773108, -3.2933070536134483, 8, 1.9349924432667691),
    ("min_ff_n40C_3v60", 11.475714037182925, 0.0, 0, 0.3481073305918965),
    ("max_tt_025C_3v30", 7.954992445487215, 0.0, 0, 0.8174126051839201),
    ("max_ss_125C_3v00", -1.289366871987618, -7.970476060315754, 13, 1.9409199241628834),
    ("max_ff_n40C_3v60", 11.359921325153358, 0.0, 0, 0.3499537980675235),
]

FIGS = [
    ("@@FACE@@", DOCS / "die_face.png"),
    ("@@TILE@@", DOCS / "die_on_tile.png"),
    ("@@ISO@@", DOCS / "dice_iso.png"),
]


def signed(value, digits):
    mark = "+" if value >= 0 else "−"
    return f"{mark}{abs(value):.{digits}f}"


def sta_rows():
    rows = []
    for name, setup, tns, vio, hold in STA:
        fmax = 1e3 / (PERIOD_NS - setup)
        result = "MET" if setup >= 0 else "VIOLATED"
        tns_txt = f"{tns:.2f}" if tns == 0 else signed(tns, 2)
        rows.append(
            f"<tr><td><code>{name}</code></td>"
            f"<td class=n>{signed(setup, 2)}</td>"
            f"<td class=n>{tns_txt}</td>"
            f"<td class=n>{fmax:.2f}</td>"
            f"<td class=n>{vio}</td>"
            f"<td class=n>{signed(hold, 2)}</td>"
            f"<td>{result}</td></tr>"
        )
    return "\n".join(rows)


def check_metrics():
    path = ROOT / "_ci_art" / "sub_cover" / "tt_submission" / "stats" / "metrics.csv"
    if not path.is_file():
        print(f"note: {path.name} not in the tree; using the slack copied into this script")
        return
    found = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line or "," not in line:
            continue
        key, val = line.split(",", 1)
        found[key] = val
    for name, setup, tns, vio, hold in STA:
        pairs = {
            f"timing__setup__ws__corner:{name}": setup,
            f"timing__setup__tns__corner:{name}": tns,
            f"timing__setup_vio__count__corner:{name}": vio,
            f"timing__hold__ws__corner:{name}": hold,
        }
        for key, expect in pairs.items():
            if key not in found:
                sys.exit(f"metrics.csv has no {key}")
            got = float(found[key])
            if abs(got - float(expect)) > 1e-9:
                sys.exit(f"{key}: csv {got} != script {expect}")
    print(f"slack matches {path}")


def embed_images():
    blobs = {}
    total = 0
    for token, path in FIGS:
        if not path.is_file():
            sys.exit(f"missing image: {path}")
        data = path.read_bytes()
        if data[:8] != b"\x89PNG\r\n\x1a\n":
            sys.exit(f"{path.name} is not a PNG")
        total += len(data)
        print(f"{path.name}: {len(data)} bytes")
        if len(data) >= MAX_EACH:
            sys.exit(
                f"{path.name} is {len(data)} bytes, limit is {MAX_EACH} "
                "(docs/info.md, 512 kb per image)"
            )
        blobs[token] = base64.b64encode(data).decode()
    if total >= MAX_ALL:
        sys.exit(f"images total {total} bytes, limit is {MAX_ALL}")
    print(f"images total: {total} bytes")
    return blobs


def main():
    check_metrics()
    blobs = embed_images()
    worst = min(STA, key=lambda row: row[1])
    path_ns = PERIOD_NS - worst[1]
    fmax = 1e3 / path_ns
    step_ms = ANIM_CLOCKS / F_DOC_HZ * 1e3
    step_hz = F_DOC_HZ / ANIM_CLOCKS
    cycle_ms = 6 * step_ms
    fast_ms = ANIM_CLOCKS / F_STA_HZ * 1e3
    fast_hz = F_STA_HZ / ANIM_CLOCKS

    html = (HERE / "datasheet_src.html").read_text(encoding="utf-8")
    repl = {
        "@@STA@@": sta_rows(),
        "@@PATH_NS@@": f"{path_ns:.2f}",
        "@@FMAX@@": f"{fmax:.2f}",
        "@@ANIM_MS@@": f"{step_ms:.4f}",
        "@@ANIM_HZ@@": f"{step_hz:.2f}",
        "@@CYCLE_MS@@": f"{cycle_ms:.4f}",
        "@@FAST_MS@@": f"{fast_ms:.5f}",
        "@@FAST_HZ@@": f"{fast_hz:.2f}",
        **blobs,
    }
    for token, value in repl.items():
        if token not in html:
            sys.exit(f"source has no {token}")
        html = html.replace(token, value)
    if "@@" in html:
        sys.exit("unreplaced @@ token left in datasheet.html")
    out = HERE / "datasheet.html"
    out.write_text(html, encoding="utf-8")
    print(f"wrote {out} ({out.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
