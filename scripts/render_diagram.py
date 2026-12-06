#!/usr/bin/env python3
"""Deterministic JSON -> Editorial Architecture Diagram (2x Retina PNG).

Urun sahibi: Umut Celik - https://x.com/umutc6230 - https://github.com/umutc6230

Usage:
    python render_diagram.py spec.json [output.png]

Spec JSON format:
{
  "title": "Diagram Title",
  "subtitle": "Short subtitle",
  "badge": "Optional top-right badge",
  "footer": "Optional bottom note",
  "columns": [
    {"step": "01", "tag": "CLIENTS", "title": "Any API Platform", "color": "#38BDF8", "items": ["A", "B"]}
  ],
  "arrows": [
    {"from": 0, "to": 1, "label": "POST", "color": "#38BDF8"}
  ],
  "return_arrow": {"from": 2, "to": 3, "label": "20m Idle -> Stop", "color": "#F87171"}
}
"""

from __future__ import annotations

import html
import json
import subprocess
import sys
from pathlib import Path

RENDER_PY = Path(__file__).resolve().parent / "render.py"
DEFAULT_COLORS = ["#38BDF8", "#A78BFA", "#34D399", "#FB923C", "#F472B6"]


def _esc(s: str) -> str:
    return html.escape(str(s), quote=True)


def build_html(spec: dict) -> tuple[str, int, int]:
    cols = spec.get("columns", [])
    n = max(1, len(cols))
    pad_x = 44
    gap_x = 46
    col_w = max(190, min(230, (1040 - pad_x * 2 - gap_x * (n - 1)) // n))
    width = max(1000, pad_x * 2 + n * col_w + (n - 1) * gap_x)

    max_items = max((len(c.get("items", [])) for c in cols), default=3)
    col_h = 92 + max_items * 54 + 16
    arrows = spec.get("arrows", [])
    skip_arrows = [
        a
        for a in arrows
        if 0 <= int(a["from"]) < n
        and 0 <= int(a["to"]) < n
        and (int(a["to"]) - int(a["from"]) != 1)
    ]
    top_y = 124 + (38 * len(skip_arrows) if skip_arrows else 0)
    has_ret = bool(spec.get("return_arrow"))
    height = top_y + col_h + (108 if has_ret else 64)

    title = _esc(spec.get("title", "Architecture Diagram"))
    subtitle = _esc(spec.get("subtitle", ""))
    badge_raw = str(spec.get("badge", "2x Retina · Auto-Layout"))
    badge = _esc(badge_raw)
    badge_w = max(140, int(len(badge_raw) * 7.2 + 44))
    footer = _esc(spec.get("footer", ""))

    markers = []
    used_colors = set()
    for i, c in enumerate(cols):
        used_colors.add(c.get("color", DEFAULT_COLORS[i % len(DEFAULT_COLORS)]))
    for a in spec.get("arrows", []):
        if a.get("color"):
            used_colors.add(a["color"])
    if has_ret:
        used_colors.add(spec["return_arrow"].get("color", "#F87171"))

    color_ids: dict[str, str] = {}
    for idx, col in enumerate(sorted(used_colors)):
        mid = f"arr{idx}"
        color_ids[col] = mid
        markers.append(
            f'<marker id="{mid}" viewBox="0 0 10 10" refX="8" refY="5" '
            f'markerWidth="7" markerHeight="7" orient="auto">'
            f'<path d="M0,1 L9,5 L0,9 z" fill="{_esc(col)}"/></marker>'
        )

    col_svgs = []
    col_rects: list[tuple[int, int, int, int]] = []
    for i, c in enumerate(cols):
        x = pad_x + i * (col_w + gap_x)
        y = top_y
        col_rects.append((x, y, col_w, col_h))
        accent = c.get("color", DEFAULT_COLORS[i % len(DEFAULT_COLORS)])
        step = _esc(c.get("step", f"{i + 1:02d}"))
        tag = _esc(c.get("tag", "").upper())
        ctitle = _esc(c.get("title", ""))
        items_svg = []
        for j, item in enumerate(c.get("items", [])):
            iy = 78 + j * 54
            text_val = str(item)
            fsize = 13.5 if len(text_val) <= 20 else (12.0 if len(text_val) <= 26 else 11.0)
            tcol = "#F8FAFC" if j == 0 else "#E2E8F0"
            items_svg.append(
                f'<rect x="14" y="{iy}" width="{col_w - 28}" height="42" rx="9" fill="#1E293B"/>'
                f'<text x="{col_w / 2:.1f}" y="{iy + 25.5:.1f}" fill="{tcol}" font-size="{fsize}" '
                f'font-weight="{"700" if j == 0 else "500"}" text-anchor="middle">{_esc(text_val)}</text>'
            )
        tfsize = 16 if len(c.get("title", "")) <= 18 else 14
        col_svgs.append(
            f'<g transform="translate({x}, {y})">'
            f'<rect width="{col_w}" height="{col_h}" rx="14" fill="#111827" '
            f'stroke="{_esc(accent)}" stroke-opacity="0.48" stroke-width="1.4"/>'
            f'<rect width="{col_w}" height="5" rx="2.5" fill="{_esc(accent)}"/>'
            f'<text x="16" y="33" fill="{_esc(accent)}" font-size="11" font-weight="700" '
            f'letter-spacing="1.1">{step}{" · " + tag if tag else ""}</text>'
            f'<text x="16" y="56" fill="#F8FAFC" font-size="{tfsize}" font-weight="700">{ctitle}</text>'
            + "".join(items_svg)
            + "</g>"
        )

    arrow_svgs = []
    skip_idx = 0
    for a in arrows:
        fi, ti = int(a["from"]), int(a["to"])
        if 0 <= fi < n and 0 <= ti < n:
            fx, fy, fw, fh = col_rects[fi]
            tx, ty, tw, th = col_rects[ti]
            ac = a.get("color", cols[fi].get("color", "#38BDF8"))
            mid = color_ids[ac]
            lbl = _esc(a.get("label", ""))
            if ti == fi + 1:
                y_mid = fy + fh / 2
                x1, x2 = fx + fw + 2, tx - 6
                arrow_svgs.append(
                    f'<path d="M {x1} {y_mid:.1f} L {x2} {y_mid:.1f}" stroke="{_esc(ac)}" '
                    f'stroke-width="2.2" fill="none" marker-end="url(#{mid})"/>'
                    + (
                        f'<text x="{(x1 + x2) / 2:.1f}" y="{y_mid - 10:.1f}" fill="{_esc(ac)}" '
                        f'font-size="10.5" font-weight="600" text-anchor="middle">{lbl}</text>'
                        if lbl
                        else ""
                    )
                )
            else:
                # Route non-adjacent or reverse arrows cleanly above the columns
                x1 = fx + fw / 2
                x2 = tx + tw / 2
                y_arc = top_y - 22 - skip_idx * 34
                skip_idx += 1
                mx = (x1 + x2) / 2
                pill_w = max(84, len(str(a.get("label", ""))) * 6.8 + 22)
                arrow_svgs.append(
                    f'<path d="M {x1:.1f} {fy} L {x1:.1f} {y_arc:.1f} L {x2:.1f} {y_arc:.1f} '
                    f'L {x2:.1f} {ty - 8}" stroke="{_esc(ac)}" stroke-width="1.9" '
                    f'stroke-dasharray="5 3" fill="none" marker-end="url(#{mid})"/>'
                    + (
                        f'<rect x="{mx - pill_w / 2:.1f}" y="{y_arc - 12:.1f}" '
                        f'width="{pill_w:.1f}" height="22" rx="11" fill="#0F172A" '
                        f'stroke="{_esc(ac)}" stroke-opacity="0.6"/>'
                        f'<text x="{mx:.1f}" y="{y_arc + 3:.1f}" fill="{_esc(ac)}" '
                        f'font-size="10.5" font-weight="600" text-anchor="middle">{lbl}</text>'
                        if lbl
                        else ""
                    )
                )

    ret_svg = ""
    if has_ret:
        ra = spec["return_arrow"]
        fi, ti = int(ra["from"]), int(ra["to"])
        if 0 <= fi < n and 0 <= ti < n:
            fx, fy, fw, fh = col_rects[fi]
            tx, ty, tw, th = col_rects[ti]
            rc = ra.get("color", "#F87171")
            mid = color_ids[rc]
            x1 = fx + fw / 2
            x2 = tx + tw / 2
            y_bot = fy + fh
            y_line = y_bot + 46
            lbl = _esc(ra.get("label", ""))
            pill_w = max(126, len(ra.get("label", "")) * 7.4 + 28)
            mx = (x1 + x2) / 2
            ret_svg = (
                f'<path d="M {x1:.1f} {y_bot} L {x1:.1f} {y_line} L {x2:.1f} {y_line} L {x2:.1f} {y_bot + 8}" '
                f'stroke="{_esc(rc)}" stroke-width="1.8" stroke-dasharray="6 4" fill="none" marker-end="url(#{mid})"/>'
                f'<rect x="{mx - pill_w / 2:.1f}" y="{y_line - 13}" width="{pill_w:.1f}" height="26" '
                f'rx="13" fill="#1F1218" stroke="{_esc(rc)}" stroke-opacity="0.55"/>'
                f'<text x="{mx:.1f}" y="{y_line + 4}" fill="#FCA5A5" font-size="11.5" '
                f'font-weight="600" text-anchor="middle">{lbl}</text>'
            )

    doc = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8"><title>{title}</title>
<style>html,body{{margin:0;padding:0;width:{width}px;height:{height}px;overflow:hidden;background:#0B1120}}</style>
</head><body>
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" font-family="Segoe UI, system-ui, sans-serif">
  <defs>
    <radialGradient id="bgGlow" cx="50%" cy="12%" r="72%">
      <stop offset="0%" stop-color="#1E293B" stop-opacity="0.65"/>
      <stop offset="100%" stop-color="#0B1120" stop-opacity="1"/>
    </radialGradient>
    {"".join(markers)}
  </defs>
  <rect width="{width}" height="{height}" fill="url(#bgGlow)"/>
  <text x="{pad_x}" y="52" fill="#F8FAFC" font-size="24" font-weight="700" letter-spacing="-0.3">{title}</text>
  <text x="{pad_x}" y="76" fill="#94A3B8" font-size="13.5" font-weight="500">{subtitle}</text>
  <rect x="{width - pad_x - badge_w}" y="36" width="{badge_w}" height="28" rx="14" fill="#1E293B" stroke="#334155"/>
  <circle cx="{width - pad_x - badge_w + 18}" cy="50" r="4" fill="#34D399"/>
  <text x="{width - pad_x - badge_w + 31}" y="54.5" fill="#E2E8F0" font-size="12" font-weight="600">{badge}</text>
  {"".join(col_svgs)}
  {"".join(arrow_svgs)}
  {ret_svg}
  {f'<text x="{pad_x}" y="{height - 26}" fill="#64748B" font-size="12">{footer}</text>' if footer else ""}
</svg></body></html>"""
    return doc, width, height


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit("Usage: python render_diagram.py <spec.json> [output.png]")
    spec_path = Path(sys.argv[1])
    out_png = Path(sys.argv[2]) if len(sys.argv) > 2 else spec_path.with_suffix(".png")
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    html_text, w, h = build_html(spec)
    html_path = out_png.with_suffix(".html")
    html_path.write_text(html_text, encoding="utf-8")
    subprocess.run(
        [
            sys.executable,
            str(RENDER_PY),
            str(html_path),
            str(out_png),
            "--width",
            str(w),
            "--height",
            str(h),
            "--no-full-page",
        ],
        check=True,
    )


if __name__ == "__main__":
    main()
