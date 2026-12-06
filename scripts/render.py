#!/usr/bin/env python3
"""Render code-drawn images to PNG.

Usage:
    python render.py <input.svg|.html|.mmd|.dot> [output.png] [--width 1200] [--height 800] [--no-full-page] [--no-icon-lint]

Backends (install what you need):
    SVG  : pip install cairosvg (or system rsvg-convert, or playwright fallback)
    HTML : pip install playwright && playwright install chromium
    MMD  : npm i -g @mermaid-js/mermaid-cli   (mmdc)
    DOT  : system graphviz (dot)
"""

import argparse
import shutil
import subprocess
import sys
from pathlib import Path


# In-page checks. Text-only models cannot look at the PNG, so every visual mistake we
# can detect from code is reported as a [LINT] line instead.
LINT_JS = """(icon) => {
    const out = [];
    const pct = (v) => Math.round(v * 100);

    // 1) Canvas: rows/columns that nothing was painted on (e.g. water drawn below the canvas)
    for (const cv of document.querySelectorAll('canvas')) {
        let data;
        try { data = cv.getContext('2d').getImageData(0, 0, cv.width, cv.height).data; }
        catch { continue; }
        const W = cv.width, H = cv.height;
        const rowEmpty = new Array(H).fill(0), colEmpty = new Array(W).fill(0);
        for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
            if (data[(y * W + x) * 4 + 3] === 0) { rowEmpty[y]++; colEmpty[x]++; }
        }
        const band = (arr, size, total, axis) => {
            let best = [0, -1, -1], start = -1;
            for (let i = 0; i <= total; i++) {
                const empty = i < total && arr[i] / size > 0.95;
                if (empty && start < 0) start = i;
                if (!empty && start >= 0) {
                    if (i - start > best[0]) best = [i - start, start, i - 1];
                    start = -1;
                }
            }
            if (best[0] / total >= 0.03) {
                out.push(`EMPTY_REGION: canvas ${axis}=${best[1]}..${best[2]} (${pct(best[0] / total)}% of the ` +
                    `${axis === 'y' ? 'height' : 'width'}) is unpainted and shows the page background. ` +
                    `Check waterline/ground/size arguments (Y values must be < ${H}, X values < ${W}).`);
            }
        };
        const before = out.length;
        band(rowEmpty, W, H, 'y');
        band(colEmpty, H, W, 'x');
        // Smaller holes (gaps between layers) that are not whole empty rows/columns
        if (out.length === before) {
            let holes = 0, x1 = W, y1 = H, x2 = -1, y2 = -1;
            for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
                if (data[(y * W + x) * 4 + 3] === 0) {
                    holes++;
                    if (x < x1) x1 = x; if (x > x2) x2 = x; if (y < y1) y1 = y; if (y > y2) y2 = y;
                }
            }
            if (holes / (W * H) > 0.002) {
                out.push(`HOLES: ${(100 * holes / (W * H)).toFixed(1)}% of the canvas is unpainted ` +
                    `inside x=${x1}..${x2}, y=${y1}..${y2} (gaps between layers show the page ` +
                    `background). Extend the layer above/below to cover that box.`);
            }
        }
    }

    const svg = document.querySelector('svg');
    if (!svg) return out;

    // 2) SVG text overflow
    const vb = svg.viewBox && svg.viewBox.baseVal && svg.viewBox.baseVal.width
        ? svg.viewBox.baseVal : { x: 0, y: 0, width: svg.clientWidth || 1000, height: svg.clientHeight || 600 };
    for (const t of svg.querySelectorAll('text')) {
        const txt = (t.textContent || '').trim();
        if (!txt) continue;
        try {
            const b = t.getBBox();
            if (b.x < vb.x - 2 || b.x + b.width > vb.x + vb.width + 2) {
                out.push(`OVERFLOW_CANVAS: "${txt.slice(0, 40)}"`);
            }
        } catch {}
    }
    if (!icon) return out;

    // 3) Icon composition: motif size, centring, overlapping translucent shapes
    const sr = svg.getBoundingClientRect(), area = sr.width * sr.height;
    const all = [...svg.querySelectorAll('path,circle,ellipse,rect,polygon,polyline,line')]
        .filter((e) => !e.closest('defs,clipPath,mask,symbol,marker,pattern'))
        .map((e) => ({ e, r: e.getBoundingClientRect() }))
        .filter((b) => b.r.width * b.r.height > 0);
    // Background = the large shapes drawn first (full-bleed or inset tile), not the motif.
    let nBg = 0;
    while (nBg < all.length && all[nBg].r.width * all[nBg].r.height >= area * 0.5) nBg++;
    const shapes = all.slice(nBg);
    if (!shapes.length) return out;
    const x1 = Math.min(...shapes.map((b) => b.r.left)), x2 = Math.max(...shapes.map((b) => b.r.right));
    const y1 = Math.min(...shapes.map((b) => b.r.top)), y2 = Math.max(...shapes.map((b) => b.r.bottom));
    const k = vb.width / sr.width;  // screen px -> viewBox units, so the advice is copy-pasteable
    const u = (v) => Math.round(v * k);
    const box = `x=${u(x1 - sr.left)}..${u(x2 - sr.left)}, y=${u(y1 - sr.top)}..${u(y2 - sr.top)}`;
    const over = Math.max(sr.left - x1, x2 - sr.right, sr.top - y1, y2 - sr.bottom);
    if (over > 2) {
        out.push(`CLIPPED: the motif (${box}) runs ${u(over)} units past the icon edge and is cut off. ` +
            `Keep everything inside ${Math.round(vb.width * 0.1)}..${Math.round(vb.width * 0.9)}.`);
    }
    const wP = (x2 - x1) / sr.width, hP = (y2 - y1) / sr.height;
    if (Math.max(wP, hP) < 0.55) {
        const f = (0.68 / Math.max(wP, hP)).toFixed(2);
        out.push(`MOTIF_TOO_SMALL: the motif (${box}) spans only ${pct(wP)}% x ${pct(hP)}% of the icon; ` +
            `scale it by about x${f} around its centre (target 60-80%) so it reads at 32px.`);
    }
    const dx = ((x1 + x2) / 2 - (sr.left + sr.width / 2)) / sr.width;
    const dy = ((y1 + y2) / 2 - (sr.top + sr.height / 2)) / sr.height;
    if (Math.abs(dx) > 0.12 || Math.abs(dy) > 0.12) {
        out.push(`OFF_CENTER: motif (${box}) centre is ${pct(dx)}% right / ${pct(dy)}% down of the icon ` +
            `centre. Shift the WHOLE motif by translate(${-u(dx * sr.width)} ${-u(dy * sr.height)}) ` +
            `(wrap it in <g transform="translate(...)">).`);
    }
    const translucent = shapes.filter((b) => {
        const cs = getComputedStyle(b.e);
        return parseFloat(cs.opacity) < 1 || parseFloat(cs.fillOpacity) < 1;
    });
    let overlaps = 0;
    for (let i = 0; i < translucent.length; i++) for (let j = i + 1; j < translucent.length; j++) {
        const a = translucent[i].r, b = translucent[j].r;
        if (a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom) overlaps++;
    }
    if (overlaps) {
        out.push(`TRANSLUCENT_OVERLAP: ${overlaps} pair(s) of semi-transparent shapes overlap, so darker seams ` +
            `show where they meet. Merge them into ONE opaque <path> (or put the opacity on a parent <g>).`);
    }
    return out;
}"""


def _luminance(rgb: tuple) -> float:
    def ch(v: int) -> float:
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4

    r, g, b = rgb[:3]
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def icon_contrast_lint(png: Path) -> list[str]:
    """Tile colour vs the dominant colour of the icon's centre: pale-on-pale vanishes at 32px."""
    try:
        from PIL import Image
    except ImportError:
        return []
    im = Image.open(png).convert("RGBA")
    w, h = im.size
    top = next((y for y in range(h // 2) if im.getpixel((w // 2, y))[3] > 200), None)
    if top is None:
        return []
    y0 = top + int(h * 0.01)
    box = (int(w * 0.45), y0, int(w * 0.55), y0 + int(h * 0.025))
    bg = im.crop(box).convert("RGB").resize((1, 1), Image.BOX).getpixel((0, 0))
    centre = im.crop((int(w * 0.3), int(h * 0.3), int(w * 0.7), int(h * 0.7))).convert("RGB")
    colours = centre.resize((32, 32), Image.BOX).quantize(8).convert("RGB").getcolors(4096)
    # Most common colour that is NOT the tile itself (thin-stroke icons leave lots of tile visible).
    motif = [(n, c) for n, c in colours if sum((a - b) ** 2 for a, b in zip(c, bg)) ** 0.5 > 12]
    # A hollow motif exposes the tile gradient and shadow in its centre.
    # Consider each colour occupying at least 3% of the sample.
    candidates = [c for n, c in motif if n >= 32]
    fg = max(
        candidates,
        key=lambda c: (
            (max(_luminance(c), _luminance(bg)) + 0.05)
            / (min(_luminance(c), _luminance(bg)) + 0.05)
        ),
        default=bg,
    )
    lo, hi = sorted([_luminance(bg), _luminance(fg)])
    ratio = (hi + 0.05) / (lo + 0.05)
    if ratio >= 1.3:
        return []
    hexc = "#{:02X}{:02X}{:02X}".format
    return [
        f"LOW_CONTRAST: main motif colour {hexc(*fg)} vs tile {hexc(*bg)} is only {ratio:.2f}:1, "
        "so the icon turns into a blank square at 32px. Use a saturated/dark tile behind a light "
        "motif (or the reverse), aim for >= 1.8:1."
    ]


def scene_foreground_lint(png: Path) -> list[str]:
    """A scene whose bottom ~22% is a near-flat fill reads as unfinished (no foreground framing).

    Calibrated on good/bad renders: real foregrounds (even dark or painted ones) have a luminance
    std >= ~7/255; empty ones (flat fill, unpainted page) are below 4. Subtler composition problems
    (rows of objects, repeated peaks) are NOT detectable from pixels - the vision critic judges them.
    """
    try:
        from PIL import Image, ImageFilter, ImageStat
    except ImportError:
        return []
    im = Image.open(png).convert("L")
    w, h = im.size
    fg = im.crop((0, int(h * 0.78), w, h)).resize((200, 44))
    std = ImageStat.Stat(fg).stddev[0]
    edges = ImageStat.Stat(fg.filter(ImageFilter.FIND_EDGES)).mean[0]
    if std < 4 and edges < 2:
        return [
            "EMPTY_FOREGROUND: the bottom 22% of the scene is a flat, empty fill. Frame the view "
            "with a foreground element (snow bank, rocks, reeds, a tree trunk from a corner, a "
            "curving shoreline) - see drawing-techniques.md rule 0b.1."
        ]
    return []


def render_svg(src: Path, out: Path, width: int, height: int, icon: bool = True) -> None:
    # Browser first: it runs the icon lint (when icon=True) and keeps the background transparent.
    try:
        import playwright  # noqa: F401

        render_html(src, out, width, height, full_page=False, icon=icon)
        if icon:
            for w in icon_contrast_lint(out):
                print(f"[LINT] {w}", file=sys.stderr)
        return
    except ImportError:
        pass

    try:
        import cairosvg

        cairosvg.svg2png(url=str(src), write_to=str(out), output_width=width)
        return
    except (ImportError, OSError):
        pass

    if shutil.which("rsvg-convert"):
        subprocess.run(["rsvg-convert", "-w", str(width), str(src), "-o", str(out)], check=True)
        return
    sys.exit("Install playwright (pip), cairosvg, or rsvg-convert to render SVG.")


def render_html(
    src: Path, out: Path, width: int, height: int, full_page: bool = True, icon: bool = False
) -> None:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        sys.exit("Install playwright: pip install playwright && playwright install chromium")
    with sync_playwright() as p:
        browser = None
        last_err: Exception | None = None
        for kwargs in ({}, {"channel": "msedge"}, {"channel": "chrome"}):
            try:
                browser = p.chromium.launch(**kwargs)
                break
            except Exception as exc:
                last_err = exc
        if browser is None:
            raise last_err or RuntimeError("Chromium/Edge/Chrome launch failed")
        page = browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=2)
        js_errors: list[str] = []
        page.on("pageerror", lambda err: js_errors.append(str(err)))
        console: list[str] = []
        page.on(
            "console",
            lambda m: console.append(m.text) if m.type in ("warning", "error") else None,
        )
        page.goto(src.resolve().as_uri())
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(500)  # let canvas / animations draw a frame
        if js_errors:
            browser.close()
            sys.exit("JS pageerror during render:\n" + "\n".join(js_errors))
        console = [
            c for c in console if "willReadFrequently" not in c
        ]  # Chrome perf hint, not a bug
        warnings = [c if c.startswith("[KIT]") else f"CONSOLE: {c}" for c in console]
        warnings += page.evaluate(LINT_JS, icon)
        for w in warnings:
            print(f"[LINT] {w}", file=sys.stderr)
        if warnings:
            print(
                f"[LINT] {len(warnings)} issue(s): fix them in code and re-render.", file=sys.stderr
            )
        scene = not icon and page.evaluate(
            "() => { const c = document.querySelector('canvas'); if (!c) return false;"
            " const r = c.getBoundingClientRect();"
            " return r.width * r.height >= innerWidth * innerHeight * 0.9; }"
        )
        page.screenshot(path=str(out), full_page=full_page, omit_background=icon)
        browser.close()
    if scene:  # full-canvas illustration: also check the foreground
        for w in scene_foreground_lint(out):
            print(f"[LINT] {w}", file=sys.stderr)


def render_cli(cmd: list[str], tool: str) -> None:
    if not shutil.which(tool):
        sys.exit(f"'{tool}' not found on PATH.")
    subprocess.run(cmd, check=True)


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("input", type=Path)
    ap.add_argument("output", type=Path, nargs="?")
    ap.add_argument("--width", type=int, default=1200)
    ap.add_argument("--height", type=int, default=800)
    ap.add_argument(
        "--no-full-page", action="store_true", help="Clip HTML screenshot to viewport size"
    )
    ap.add_argument(
        "--no-icon-lint",
        action="store_true",
        help="Disable icon-specific composition/contrast lints for non-icon SVGs",
    )
    args = ap.parse_args()

    src: Path = args.input
    if not src.exists():
        sys.exit(f"Input file not found: {src}")

    out: Path = args.output or src.with_suffix(".png")
    ext = src.suffix.lower()

    if ext == ".svg":
        render_svg(src, out, args.width, args.height, icon=not args.no_icon_lint)
    elif ext in (".html", ".htm"):
        render_html(src, out, args.width, args.height, full_page=not args.no_full_page)
    elif ext == ".mmd":
        render_cli(["mmdc", "-i", str(src), "-o", str(out), "-w", str(args.width)], "mmdc")
    elif ext in (".dot", ".gv"):
        render_cli(["dot", "-Tpng", "-Gdpi=150", str(src), "-o", str(out)], "dot")
    else:
        sys.exit(f"Unsupported input type: {ext}")

    print(out)


if __name__ == "__main__":
    main()
