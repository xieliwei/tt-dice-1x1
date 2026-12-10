# SPDX-License-Identifier: Apache-2.0
"""Build datasheet.html from datasheet_src.html.

Embeds the die-face drawings and fills the animation rates and the
post-route slack table. Same layout as the QR sheet
(docs/datasheet/datasheet_src.html + build.py -> datasheet.html).
--pdf also writes datasheet.pdf with headless Chrome or Edge, the same
print-to-pdf step the DPD product sheet uses.

Run from the repo root:  python docs/datasheet/build.py
                         python docs/datasheet/build.py --pdf
Run from this directory: python build.py
"""

import argparse
import base64
import json
import os
import pathlib
import shutil
import subprocess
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
PERIOD_NS = 100.0

# Filled from docs/datasheet/sta.json after a GDS run. Each row is
# (corner, setup WNS ns, setup TNS ns, setup violation count, hold WNS ns).
# Optional keys on the file: run, commit, note, impl.
STA_PATH = HERE / "sta.json"

FIGS = [
    ("@@TILE@@", DOCS / "dice_metal_preview.png"),
    ("@@SRC@@", DOCS / "dice_two_on_tile.png"),
]


def signed(value, digits):
    mark = "+" if value >= 0 else "−"
    return f"{mark}{abs(value):.{digits}f}"


def load_sta():
    if not STA_PATH.is_file():
        return [], {}
    data = json.loads(STA_PATH.read_text(encoding="utf-8"))
    rows = [tuple(row) for row in data["rows"]]
    meta = {k: data[k] for k in data if k != "rows"}
    return rows, meta


def sta_rows(rows):
    if not rows:
        return '<tr><td colspan="7">No post-route slack in sta.json yet.</td></tr>'
    out = []
    for name, setup, tns, vio, hold in rows:
        setup = float(setup)
        tns = float(tns)
        hold = float(hold)
        fmax = 1e3 / (PERIOD_NS - setup)
        result = "MET" if setup >= 0 else "VIOLATED"
        tns_txt = f"{tns:.2f}" if tns == 0 else signed(tns, 2)
        out.append(
            f"<tr><td><code>{name}</code></td>"
            f"<td class=n>{signed(setup, 2)}</td>"
            f"<td class=n>{tns_txt}</td>"
            f"<td class=n>{fmax:.2f}</td>"
            f"<td class=n>{int(vio)}</td>"
            f"<td class=n>{signed(hold, 2)}</td>"
            f"<td>{result}</td></tr>"
        )
    return "\n".join(out)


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


def find_browser():
    candidates = [
        os.environ.get("CHROME"),
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "google-chrome",
        "chromium",
        "chrome",
        "msedge",
    ]
    for candidate in candidates:
        if not candidate:
            continue
        if pathlib.Path(candidate).is_file() or shutil.which(candidate):
            return candidate
    return None


def render_pdf(html_path, pdf_path):
    browser = find_browser()
    if browser is None:
        sys.exit("could not find Chrome or Edge; set CHROME to the browser path")
    if pdf_path.exists():
        pdf_path.unlink()
    # No --user-data-dir: with --print-to-pdf that profile makes the browser hang.
    cmd = [
        browser,
        "--headless=new",
        "--disable-gpu",
        "--no-pdf-header-footer",
        f"--print-to-pdf={pdf_path}",
        html_path.resolve().as_uri(),
    ]
    print(f"pdf via {browser}")
    try:
        subprocess.run(cmd, check=True, capture_output=True, timeout=120)
    except subprocess.TimeoutExpired:
        if not pdf_path.is_file() or pdf_path.stat().st_size < 1000:
            sys.exit("browser timed out before writing the PDF")
        print("browser timed out after writing the PDF")
    except subprocess.CalledProcessError as exc:
        err = exc.stderr.decode("utf-8", "replace")[-500:]
        sys.exit(f"browser failed: {err}")
    if not pdf_path.is_file() or pdf_path.stat().st_size < 1000:
        sys.exit(f"PDF missing or empty: {pdf_path}")
    print(f"wrote {pdf_path} ({pdf_path.stat().st_size} bytes)")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--pdf", action="store_true", help="also write datasheet.pdf next to the HTML"
    )
    args = parser.parse_args()
    rows, meta = load_sta()
    blobs = embed_images()
    step_ms = ANIM_CLOCKS / F_DOC_HZ * 1e3
    step_hz = F_DOC_HZ / ANIM_CLOCKS
    cycle_ms = 6 * step_ms
    if rows:
        worst = min(rows, key=lambda row: float(row[1]))
        slack = float(worst[1])
        path_ns = f"{PERIOD_NS - slack:.2f} ns"
        run = meta.get("run", "")
        commit = meta.get("commit", "")
        sta_src = (
            f"Corner <code>{worst[0]}</code>, Actions run {run}, commit <code>{commit}</code>. "
            f"Positive slack meets 100 ns. See Table 4."
        )
        sta_note = meta.get("note", "Every corner in Table 4 is from that GDS run.")
        impl = meta.get("impl", "")
    else:
        path_ns = "see Table 4"
        sta_src = "Filled from the GDS metrics for this revision."
        sta_note = "Table 4 is empty until <code>docs/datasheet/sta.json</code> is written from that run."
        impl = ""
    hard = DOCS / "dice_hardened.png"
    if hard.is_file():
        hard_cap = ' Render of the hardened GDS: <code>docs/dice_hardened.png</code>.'
    else:
        hard_cap = ""

    html = (HERE / "datasheet_src.html").read_text(encoding="utf-8")
    repl = {
        "@@STA@@": sta_rows(rows),
        "@@PATH_NS@@": path_ns,
        "@@STA_SRC@@": sta_src,
        "@@STA_NOTE@@": sta_note,
        "@@ANIM_MS@@": f"{step_ms:.4f}",
        "@@ANIM_HZ@@": f"{step_hz:.2f}",
        "@@CYCLE_MS@@": f"{cycle_ms:.4f}",
        "@@HARD_CAP@@": hard_cap,
        "@@IMPL@@": impl,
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
    if args.pdf:
        render_pdf(out, HERE / "datasheet.pdf")


if __name__ == "__main__":
    main()
