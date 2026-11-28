#!/usr/bin/env python3
"""Render code-drawn images to PNG.

Usage:
    python render.py <input.svg|.html|.mmd|.dot> [output.png] [--width 1200] [--height 800] [--no-full-page]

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


def render_svg(src: Path, out: Path, width: int, height: int) -> None:
    try:
        import cairosvg

        cairosvg.svg2png(url=str(src), write_to=str(out), output_width=width)
        return
    except (ImportError, OSError):
        pass

    if shutil.which("rsvg-convert"):
        subprocess.run(["rsvg-convert", "-w", str(width), str(src), "-o", str(out)], check=True)
        return

    try:
        render_html(src, out, width, height, full_page=True)
    except SystemExit:
        sys.exit("Install cairosvg (pip), rsvg-convert, or playwright to render SVG.")


def render_html(src: Path, out: Path, width: int, height: int, full_page: bool = True) -> None:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        sys.exit("Install playwright: pip install playwright && playwright install chromium")
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": width, "height": height})
        page.goto(src.resolve().as_uri())
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(500)  # let canvas / animations draw a frame
        page.screenshot(path=str(out), full_page=full_page)
        browser.close()


def render_cli(cmd: list[str], tool: str) -> None:
    if not shutil.which(tool):
        sys.exit(f"'{tool}' not found on PATH.")
    subprocess.run(cmd, check=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input", type=Path)
    ap.add_argument("output", type=Path, nargs="?")
    ap.add_argument("--width", type=int, default=1200)
    ap.add_argument("--height", type=int, default=800)
    ap.add_argument("--no-full-page", action="store_true", help="Clip HTML screenshot to viewport size")
    args = ap.parse_args()

    src: Path = args.input
    if not src.exists():
        sys.exit(f"Input file not found: {src}")

    out: Path = args.output or src.with_suffix(".png")
    ext = src.suffix.lower()

    if ext == ".svg":
        render_svg(src, out, args.width, args.height)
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
