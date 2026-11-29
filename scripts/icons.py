#!/usr/bin/env python3
"""Fetch open-source icons (Lucide / Tabler / Phosphor) as ready-to-embed SVG snippets.

Do not hand-draw common glyphs (pencil, bell, gear, cloud...): start from a proven icon and style it.

Usage:
    python icons.py search pencil [--prefix lucide] [--limit 12]
    python icons.py get ph:cloud-sun-fill [--size 380] [--cx 256] [--cy 256] [--color "#FFFFFF"]
                    [--stroke-width 2.2] [--svg out.svg]

`get` prints a <g transform=...> snippet for a 512x512 icon. --cx/--cy are the CENTRE of the glyph
(default 256,256 = centred). Icon data is fetched from the Iconify API once and cached in
scripts/.icon-cache/ (works offline afterwards). Glyphs have ~8% inner padding, so --size 380
gives a ~65% wide motif. App-icon main motif: prefer FILLED glyphs (ph:*-fill, tabler:*-filled);
outline glyphs (lucide, tabler) suit small UI icons.
Licences: lucide ISC, tabler MIT, ph (Phosphor) MIT - keep the licence note if you redistribute.
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path

import httpx

API = "https://api.iconify.design"
LICENSES = {"lucide": "ISC", "tabler": "MIT", "ph": "MIT"}
CACHE = Path(__file__).resolve().parent / ".icon-cache"
UNSAFE = re.compile(
    r"<script|<foreignObject|\son[a-z]+\s*=|javascript:|href\s*=\s*[\"']?http", re.I
)


class IconError(Exception):
    """User-facing (Turkish) icon failure."""


def _split(icon: str) -> tuple[str, str]:
    if ":" not in icon:
        raise IconError(f"Ikon adi 'onek:ad' biciminde olmali (or. lucide:pencil), gelen: {icon}")
    prefix, name = icon.split(":", 1)
    if prefix not in LICENSES:
        raise IconError(f"Izinli setler: {', '.join(LICENSES)} (gelen: {prefix})")
    if not re.fullmatch(r"[a-z0-9-]+", name):
        raise IconError(f"Gecersiz ikon adi: {name}")
    return prefix, name


def _load_cache(prefix: str) -> dict:
    f = CACHE / f"{prefix}.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def _save_cache(prefix: str, data: dict) -> None:
    CACHE.mkdir(exist_ok=True)
    tmp = CACHE / f"{prefix}.json.tmp"
    tmp.write_text(json.dumps(data), encoding="utf-8")
    os.replace(tmp, CACHE / f"{prefix}.json")


def _get_json(client: httpx.Client | None, url: str, params: dict) -> dict:
    own = client is None
    client = client or httpx.Client(timeout=20)
    try:
        r = client.get(url, params=params)
    except httpx.HTTPError as exc:
        raise IconError(f"Iconify API'ye ulasilamadi: {exc}") from exc
    finally:
        if own:
            client.close()
    if r.status_code != 200:
        raise IconError(f"Iconify API hatasi ({r.status_code}).")
    return r.json()


def fetch(icon: str, client: httpx.Client | None = None) -> dict:
    """Return {'body', 'width', 'height'} for prefix:name (cached)."""
    prefix, name = _split(icon)
    cache = _load_cache(prefix)
    if name not in cache:
        data = _get_json(client, f"{API}/{prefix}.json", {"icons": name})
        item = (data.get("icons") or {}).get(name)
        if item is None and name in (data.get("aliases") or {}):
            parent = data["aliases"][name]["parent"]
            item = (data.get("icons") or {}).get(parent)
        if item is None:
            raise IconError(f"Ikon bulunamadi: {icon}. Once 'search' ile ara.")
        body = item["body"]
        if UNSAFE.search(body):
            raise IconError(f"Ikon verisi guvenli degil, reddedildi: {icon}")
        cache[name] = {
            "body": body,
            "width": item.get("width", data.get("width", 24)),
            "height": item.get("height", data.get("height", 24)),
        }
        _save_cache(prefix, cache)
    return cache[name]


def search(query: str, prefix: str = "lucide", limit: int = 12, client=None) -> list[str]:
    if prefix not in LICENSES:
        raise IconError(f"Izinli setler: {', '.join(LICENSES)}")
    data = _get_json(
        client, f"{API}/search", {"query": query, "prefix": prefix, "limit": max(limit, 32)}
    )
    return data.get("icons", [])[:limit]


def snippet(
    icon: str,
    size: float = 380,
    cx: float | None = None,
    cy: float | None = None,
    color: str = "#FFFFFF",
    stroke_width: float | None = None,
    canvas: float = 512,
    client: httpx.Client | None = None,
) -> str:
    """cx/cy = centre of the glyph on the canvas (default: canvas centre)."""
    data = fetch(icon, client)
    s = size / max(data["width"], data["height"])
    x = (canvas / 2 if cx is None else cx) - size / 2
    y = (canvas / 2 if cy is None else cy) - size / 2
    body = data["body"].replace("currentColor", color)
    if stroke_width is not None:
        body = re.sub(r'stroke-width="[\d.]+"', f'stroke-width="{stroke_width}"', body)
    return (
        f"<!-- {icon} ({LICENSES[icon.split(':')[0]]}) -->\n"
        f'<g transform="translate({x:g} {y:g}) scale({s:.4g})">{body}</g>'
    )


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("search")
    s.add_argument("query")
    s.add_argument("--prefix", default="lucide", choices=sorted(LICENSES))
    s.add_argument("--limit", type=int, default=12)
    g = sub.add_parser("get")
    g.add_argument("icon", help="prefix:name, e.g. lucide:pencil")
    g.add_argument("--size", type=float, default=380)
    g.add_argument("--cx", type=float, help="glyph centre x (default 256)")
    g.add_argument("--cy", type=float, help="glyph centre y (default 256)")
    g.add_argument("--color", default="#FFFFFF")
    g.add_argument("--stroke-width", type=float)
    g.add_argument("--svg", type=Path, help="also write a standalone 512x512 preview SVG")
    a = ap.parse_args()
    try:
        if a.cmd == "search":
            print("\n".join(search(a.query, a.prefix, a.limit)) or "(sonuc yok)")
            return
        out = snippet(a.icon, a.size, a.cx, a.cy, a.color, a.stroke_width)
    except IconError as exc:
        print(f"[ICONS] {exc}", file=sys.stderr)
        sys.exit(2)
    print(out)
    if a.svg:
        a.svg.write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" '
            f'height="512"><rect width="512" height="512" rx="112" fill="#2563EB"/>{out}</svg>',
            encoding="utf-8",
        )


if __name__ == "__main__":
    main()
