#!/usr/bin/env python3
"""Vision critic for code-drawn images (OpenRouter).

The model that WRITES the code can be text-only: render -> critic.py -> feed the JSON back.

Usage:
    python critic.py a.png --request "..." --compare b.png --kind blockout   # which is better?
    python critic.py out.png --request "night Bosphorus, bridge, ferry" [--code scene.html]
                     [--kind scene|icon|diagram|chart|auto] [--model google/gemini-3.6-flash]

Env:
    OPENROUTER_API_KEY   required
    C2I_CRITIC_MODEL     optional default model

Stdout: JSON {score, verdict, summary, missing, issues:[{severity, problem, fix, line}],
              model, cost_usd}. Exit 0 on a verdict, 2 on an API/config error (Turkish message).
"""

import argparse
import base64
import io
import json
import os
import sys
from pathlib import Path

import httpx

API = "https://openrouter.ai/api/v1/chat/completions"
DEFAULT_MODEL = (
    "google/gemini-3.6-flash"  # best agreement with human review; budget: gemini-3.1-flash-lite
)
MAX_CODE_LINES = 400

KIND_RULES = {
    "scene": (
        "Illustration/scene: depth layering (sky > far > mid > near > water > foreground), every "
        "object grounded (no floating towers/trees/boats), light sources glow and reflect, "
        "coherent palette and time of day, focal point and balanced composition, no empty/blank "
        "areas, no clip-art look (hard circles, flat fills)."
    ),
    "icon": (
        "App icon: one clear silhouette readable at 32px, motif fills 60-80% of the tile and is "
        "optically centred, strong tile/motif contrast, 2-3 cohesive colours, consistent light "
        "direction and shadow, details proportionate (e.g. a pencil looks like a pencil)."
    ),
    "diagram": (
        "Diagram: readable labels (no overlap/clipping), aligned grid, arrows that do not cross "
        "text, consistent colour coding, clear hierarchy."
    ),
    "chart": (
        "Chart: correct encoding, readable axes and labels, no overlap, one highlight colour, no "
        "chartjunk, title states the takeaway."
    ),
    "animation": (
        "Animation contact sheet (chronological keyframes t=0..1): clear character/subject "
        "silhouette and charm, physically connected mechanics (e.g. feet stay on rotating pedals, "
        "wheels/tires grounded on road, limbs attached at joints), readable smooth motion across "
        "frames, parallax/secondary motion (scarf, bobbing, particles, spokes), micro-details "
        "(eye blink, breath puff, wheel spray, expressive acting), cohesive palette and lighting, "
        "and seamless loop continuity."
    ),
}
KIND_RULES["auto"] = " / ".join(KIND_RULES.values())
KIND_RULES["blockout"] = (
    "BLOCKOUT (flat shapes only, no detail expected - do NOT ask for texture, shading or "
    "detail). Judge COMPOSITION only: (1) the bottom 20-30% holds a framing foreground element; "
    "(2) no ruler-straight horizontal line crosses the frame (shores/hill bases wiggle, have a "
    "cove); (3) peaks/ridges differ in height, spacing and slope; (4) objects sit in staggered "
    "clusters at different depths, never one row; (5) focal point on a third, light source in "
    "a gap, not on a summit; (6) clear value bands: light far, darker near; (7) every requested "
    "element is present with a sensible size."
)

SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["score", "verdict", "summary", "missing", "issues"],
    "properties": {
        "score": {"type": "integer", "description": "0-10 overall quality"},
        "verdict": {"type": "string", "enum": ["pass", "fix"]},
        "summary": {"type": "string", "description": "one sentence: what the image shows"},
        "missing": {
            "type": "array",
            "items": {"type": "string"},
            "description": "requested elements that are absent or unrecognisable",
        },
        "issues": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["severity", "problem", "fix", "line", "region"],
                "properties": {
                    "severity": {"type": "string", "enum": ["high", "medium", "low"]},
                    "problem": {"type": "string"},
                    "fix": {"type": "string", "description": "concrete code change"},
                    "region": {
                        "type": "string",
                        "enum": [
                            "whole",
                            "top-left",
                            "top-center",
                            "top-right",
                            "middle-left",
                            "center",
                            "middle-right",
                            "bottom-left",
                            "bottom-center",
                            "bottom-right",
                        ],
                        "description": "Location of the visible issue in the rendered image. Use whole for global issues.",
                    },
                    "line": {"type": "integer", "description": "code line to change, 0 if unknown"},
                },
            },
        },
    },
}


class CriticError(Exception):
    """User-facing (Turkish) critic failure."""


def _system_prompt(kind: str) -> str:
    return (
        "You are a strict art director reviewing an image that was drawn purely with code "
        "(SVG / HTML canvas). Judge ONLY what is visible in the rendered image.\n"
        f"Criteria: {KIND_RULES[kind]}\n"
        "Score anchors: 9-10 editorial/App-Store grade; 8 polished, only nits; 6-7 decent but "
        "visible flaws; 4-5 obvious flaws; 0-3 broken, blank areas or requested elements missing.\n"
        "verdict = 'pass' only if score >= 8 and there is no high-severity issue.\n"
        "List at most 6 issues, most important first. Each 'fix' must be a concrete code-level "
        "instruction (coordinates, sizes, colours, which function/element) and 'line' must point "
        "at the numbered source line to change when source is given (0 if unknown). Do not "
        "praise; do not invent problems that are not visible."
    )


def _image_data_url(png: Path) -> str:
    data = png.read_bytes()
    try:  # downscale big 2x renders: fewer image tokens, same judgement
        from PIL import Image

        im = Image.open(io.BytesIO(data))
        if max(im.size) > 1024:
            im.thumbnail((1024, 1024))
            buf = io.BytesIO()
            im.save(buf, format="PNG")
            data = buf.getvalue()
    except ImportError:
        pass
    return "data:image/png;base64," + base64.b64encode(data).decode()


def _numbered(code: str) -> str:
    lines = code.splitlines()[:MAX_CODE_LINES]
    return "\n".join(f"{i:4d} | {ln}" for i, ln in enumerate(lines, 1))


def api_key() -> str:
    key = os.environ.get("OPENROUTER_API_KEY", "").strip().strip("\"'")
    if not key:
        raise CriticError("OPENROUTER_API_KEY tanimli degil; elestirmen calistirilamadi.")
    return key


def mask(text: str, key: str) -> str:
    return text.replace(key, f"{key[:6]}...{key[-4:]}") if key else text


def _http_error(status: int, body: str) -> CriticError:
    msgs = {
        401: "API anahtari gecersiz (401). OPENROUTER_API_KEY'i kontrol et.",
        402: "OpenRouter kredisi yetersiz (402).",
        403: "Erisim reddedildi (403): model ya da moderasyon engeli.",
        404: (
            "Model ya da json_schema + data_collection=deny destekleyen saglayici bulunamadi "
            "(404); baska bir vision modeli sec (--model)."
        ),
        408: "Istek zaman asimina ugradi (408).",
        429: "Hiz siniri asildi (429); biraz bekleyip tekrar dene.",
    }
    msg = msgs.get(status) or (
        f"Saglayici hatasi ({status}); biraz sonra tekrar dene."
        if status >= 500
        else f"Beklenmeyen API yaniti ({status})."
    )
    return CriticError(f"{msg} Ayrinti: {body[:200]}")


def critique(
    png: Path,
    request: str,
    code: str | None = None,
    kind: str = "auto",
    model: str | None = None,
    client: httpx.Client | None = None,
    key: str | None = None,
) -> dict:
    key = key or api_key()
    model = model or os.environ.get("C2I_CRITIC_MODEL") or DEFAULT_MODEL
    text = f"Requested image: {request}"
    if code:
        text += f"\n\nSource code (numbered):\n{_numbered(code)}"
    body = {
        "model": model,
        "temperature": 0.2,
        "max_tokens": 6000,
        "messages": [
            {"role": "system", "content": _system_prompt(kind)},
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": text},
                    {"type": "image_url", "image_url": {"url": _image_data_url(png)}},
                ],
            },
        ],
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": "critique", "strict": True, "schema": SCHEMA},
        },
        "provider": {"require_parameters": True, "data_collection": "deny"},
        "usage": {"include": True},
    }
    result, cost = _post(body, key, client)
    result["model"] = model
    result["cost_usd"] = cost
    return result


def _post(body: dict, key: str, client: httpx.Client | None) -> tuple[dict, float | None]:
    """POST to OpenRouter, return (parsed JSON content, usage cost). Errors -> CriticError."""
    headers = {
        "Authorization": f"Bearer {key}",
        "HTTP-Referer": "https://github.com/umutc6230/code-to-image-skill",
        "X-Title": "code-to-image critic",
    }
    own = client is None
    client = client or httpx.Client(timeout=120)
    try:
        r = client.post(API, headers=headers, json=body)
    except httpx.TimeoutException as exc:
        raise CriticError("Elestirmen istegi zaman asimina ugradi.") from exc
    except httpx.HTTPError as exc:
        raise CriticError(mask(f"Ag hatasi: {exc}", key)) from exc
    finally:
        if own:
            client.close()
    if r.status_code != 200:
        raise _http_error(r.status_code, mask(r.text, key))
    data = r.json()
    choice = data["choices"][0]
    if choice.get("finish_reason") == "length":
        print("[CRITIC] uyari: yanit max_tokens'a takildi (finish_reason=length).", file=sys.stderr)
    content = choice["message"].get("content") or ""
    try:
        result = json.loads(content)
    except json.JSONDecodeError:
        start, end = content.find("{"), content.rfind("}")
        if start < 0 or end <= start:
            raise CriticError("Elestirmen gecerli JSON dondurmedi.") from None
        result = json.loads(content[start : end + 1])
    return result, (data.get("usage") or {}).get("cost")


COMPARE_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["winner", "reason"],
    "properties": {
        "winner": {"type": "string", "enum": ["A", "B"]},
        "reason": {"type": "string", "description": "one sentence: the decisive difference"},
    },
}


def compare(
    png_a: Path,
    png_b: Path,
    request: str,
    kind: str = "auto",
    model: str | None = None,
    client: httpx.Client | None = None,
    key: str | None = None,
) -> dict:
    """Pairwise judgement (more stable than two absolute scores). Asks twice with the images
    swapped to cancel position bias; returns {"winner": "A"|"B"|"tie", "reasons", "cost_usd"}."""
    key = key or api_key()
    model = model or os.environ.get("C2I_CRITIC_MODEL") or DEFAULT_MODEL
    system = (
        "You are a strict art director comparing two images drawn with code for the same request. "
        f"Criteria: {KIND_RULES[kind]}\nPick the image that better fulfils the request and the "
        "criteria. Ignore which one is shown first."
    )
    votes, reasons, cost = [], [], 0.0
    for first, second, label in ((png_a, png_b, "AB"), (png_b, png_a, "BA")):
        body = {
            "model": model,
            "temperature": 0,
            "max_tokens": 2000,
            "messages": [
                {"role": "system", "content": system},
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": f"Request: {request}\nImage A:"},
                        {"type": "image_url", "image_url": {"url": _image_data_url(first)}},
                        {"type": "text", "text": "Image B:"},
                        {"type": "image_url", "image_url": {"url": _image_data_url(second)}},
                    ],
                },
            ],
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": "compare", "strict": True, "schema": COMPARE_SCHEMA},
            },
            "provider": {"require_parameters": True, "data_collection": "deny"},
            "usage": {"include": True},
        }
        res, c = _post(body, key, client)
        cost += c or 0
        w = res["winner"] if label == "AB" else {"A": "B", "B": "A"}[res["winner"]]
        votes.append(w)
        reasons.append(res.get("reason", ""))
    winner = votes[0] if votes[0] == votes[1] else "tie"
    return {"winner": winner, "reasons": reasons, "cost_usd": cost, "model": model}


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("png", type=Path)
    ap.add_argument("--request", required=True, help="what the image was supposed to show")
    ap.add_argument("--code", type=Path, help="source file, sent with line numbers")
    ap.add_argument("--kind", default="auto", choices=sorted(KIND_RULES))
    ap.add_argument("--model", help=f"OpenRouter vision model (default {DEFAULT_MODEL})")
    ap.add_argument("--compare", type=Path, help="second PNG: pairwise A/B verdict instead")
    args = ap.parse_args()
    if not args.png.exists():
        sys.exit(f"PNG bulunamadi: {args.png}")
    code = args.code.read_text(encoding="utf-8") if args.code else None
    try:
        if args.compare:
            print(
                json.dumps(
                    compare(args.png, args.compare, args.request, args.kind, args.model),
                    indent=2,
                    ensure_ascii=False,
                )
            )
            return
        result = critique(args.png, args.request, code, args.kind, args.model)
    except CriticError as exc:
        print(f"[CRITIC] {exc}", file=sys.stderr)
        sys.exit(2)
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
