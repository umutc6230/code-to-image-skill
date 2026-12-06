#!/usr/bin/env python3
"""Deterministic JSON -> Editorial Comparison / Infographic Card (2x Retina PNG).

Urun sahibi: Umut Celik - https://x.com/umutc6230 - https://github.com/umutc6230

Usage:
    python render_infographic.py spec.json [output.png]

Spec JSON format:
{
  "title": "Local LLM vs Cloud API",
  "subtitle": "Choosing the right AI runtime",
  "badge": "RUNTIME GUIDE",
  "footer": "Optional bottom note",
  "cards": [
    {
      "badge": "PRIVACY FIRST",
      "title": "Local / Colab LLM",
      "color": "#38BDF8",
      "items": ["Full Data Privacy", "Zero Per-Token Cost"]
    }
  ]
}
"""

from __future__ import annotations

import html
import json
import re
import subprocess
import sys
from pathlib import Path

RENDER_PY = Path(__file__).resolve().parent / "render.py"
DEFAULT_COLORS = ["#38BDF8", "#A78BFA", "#34D399", "#FB923C"]


def _esc(s: str) -> str:
    return html.escape(str(s), quote=True)


def _with_alpha(color: str, alpha: float) -> str:
    """Convert #RGB, #RRGGBB, or rgb(r,g,b) into rgba(r,g,b,alpha)."""
    s = str(color).strip()
    m3 = re.fullmatch(r"#([0-9a-fA-F]{3})", s)
    if m3:
        r, g, b = (int(c * 2, 16) for c in m3.group(1))
        return f"rgba({r},{g},{b},{alpha:.2f})"
    m6 = re.fullmatch(r"#([0-9a-fA-F]{6})", s)
    if m6:
        h = m6.group(1)
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        return f"rgba({r},{g},{b},{alpha:.2f})"
    mrgb = re.match(r"rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)", s, re.IGNORECASE)
    if mrgb:
        return f"rgba({mrgb.group(1)},{mrgb.group(2)},{mrgb.group(3)},{alpha:.2f})"
    return s


def build_html(spec: dict) -> tuple[str, int, int]:
    cards = spec.get("cards", [])
    n = max(1, len(cards))
    width = 960 if n <= 2 else 1120
    max_items = max((len(c.get("items", [])) for c in cards), default=4)
    height = 240 + max_items * 64 + 64

    title = _esc(spec.get("title", "Infographic"))
    subtitle = _esc(spec.get("subtitle", ""))
    badge = _esc(spec.get("badge", "INFOGRAPHIC"))
    footer = _esc(spec.get("footer", ""))

    card_blocks = []
    for i, c in enumerate(cards):
        raw_col = c.get("color", DEFAULT_COLORS[i % len(DEFAULT_COLORS)])
        col = _esc(raw_col)
        col_border = _esc(_with_alpha(raw_col, 0.35))
        col_bg = _esc(_with_alpha(raw_col, 0.12))
        cbadge = _esc(c.get("badge", ""))
        ctitle = _esc(c.get("title", ""))
        rows = "".join(
            f'<div class="row"><span class="bullet" style="background:{col};box-shadow:0 0 10px {col}"></span>'
            f"<span>{_esc(item)}</span></div>"
            for item in c.get("items", [])
        )
        card_blocks.append(
            f'<div class="card" style="border-color:{col_border}">'
            f'<div class="accent" style="background:{col}"></div>'
            + (
                f'<div class="cbadge" style="color:{col};border-color:{col_border};background:{col_bg}">{cbadge}</div>'
                if cbadge
                else ""
            )
            + f'<h2>{ctitle}</h2><div class="rows">{rows}</div></div>'
        )

    doc = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8"><title>{title}</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: {width}px; height: {height}px; overflow: hidden;
    background: radial-gradient(circle at 50% 0%, #1E293B 0%, #0B1120 70%);
    font-family: "Segoe UI", system-ui, -apple-system, sans-serif; color: #F8FAFC;
  }}
  .wrap {{ padding: 40px 44px 32px; height: 100%; display: flex; flex-direction: column; }}
  .head {{ display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 28px; }}
  h1 {{ font-size: 32px; font-weight: 800; letter-spacing: -0.02em; color: #FFFFFF; }}
  .sub {{ font-size: 15px; color: #94A3B8; margin-top: 6px; }}
  .top-badge {{
    padding: 8px 16px; border-radius: 999px; font-size: 12px; font-weight: 700;
    letter-spacing: 0.14em; color: #CBD5E1; background: rgba(30,41,59,0.75);
    border: 1px solid rgba(148,163,184,0.28);
  }}
  .grid {{ display: grid; grid-template-columns: repeat({n}, 1fr); gap: 26px; flex: 1; }}
  .card {{
    position: relative; overflow: hidden; border-radius: 16px; padding: 26px 26px 22px;
    background: rgba(17, 24, 39, 0.85); border: 1.4px solid rgba(148,163,184,0.25);
    display: flex; flex-direction: column;
  }}
  .accent {{ position: absolute; top: 0; left: 0; right: 0; height: 5px; }}
  .cbadge {{
    align-self: flex-start; padding: 5px 12px; border-radius: 999px; font-size: 11px;
    font-weight: 700; letter-spacing: 0.12em; border: 1px solid; margin-bottom: 14px;
  }}
  h2 {{ font-size: 22px; font-weight: 700; color: #F8FAFC; margin-bottom: 18px; }}
  .rows {{ display: flex; flex-direction: column; gap: 12px; }}
  .row {{
    display: flex; align-items: center; gap: 12px; padding: 13px 16px; border-radius: 10px;
    background: rgba(30, 41, 59, 0.78); font-size: 15px; font-weight: 500; color: #E2E8F0;
  }}
  .bullet {{ width: 8px; height: 8px; border-radius: 50%; flex-shrink: 0; }}
  .foot {{ margin-top: 18px; font-size: 12px; color: #64748B; }}
</style></head>
<body><div class="wrap">
  <div class="head">
    <div><h1>{title}</h1><div class="sub">{subtitle}</div></div>
    <div class="top-badge">{badge}</div>
  </div>
  <div class="grid">{"".join(card_blocks)}</div>
  {f'<div class="foot">{footer}</div>' if footer else ""}
</div></body></html>"""
    return doc, width, height


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit("Usage: python render_infographic.py <spec.json> [output.png]")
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
