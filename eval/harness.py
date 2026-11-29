#!/usr/bin/env python3
"""Evaluate the skill with any OpenRouter model (text-only coders included).

Loop per task: SKILL.md (+ references) as system prompt -> model writes the file (it may call the
icon tools) -> render.py -> [LINT] fed back -> when clean, critic.py (vision) verdict fed back ->
up to --rounds renders. The coder never sees the image; feedback is text with line numbers.

Usage:
    python eval/harness.py --model qwen/qwen3-coder --out runs/qwen [--tasks scene,icon]
                           [--critic google/gemini-3.1-flash-lite] [--rounds 4]
Writes <out>/<task>_r<N>.(html|svg|png), <out>/log.json and prints a summary.
"""

import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path

import httpx

SKILL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL / "scripts"))
import critic  # noqa: E402
import icons  # noqa: E402

KIT_URL = (SKILL / "scripts" / "canvas_kit.js").as_uri()
SCENE = (
    f'Load the kit with <script src="{KIT_URL}"></script>. Body margin 0, canvas exactly 800x600.'
)
TASKS = {
    "scene": {
        "kind": "scene",
        "ext": "html",
        "refs": ["procedural-recipes.md"],
        "size": (800, 600),
        "request": "An 800x600 night illustration of the Istanbul Bosphorus: crescent moon, "
        "stars, a lit suspension bridge, a city skyline with a historic stone tower on the hill, "
        "water with reflections and mist, and one illuminated ferry.",
    },
    "icon": {
        "kind": "icon",
        "ext": "svg",
        "refs": ["icons.md", "palettes.md"],
        "size": (512, 512),
        "request": "A modern app icon (512x512 SVG) for a weather app called 'Bulut': "
        "rounded-square background, a soft cloud partially covering a sun. Readable at 32px.",
    },
    "scene2": {
        "kind": "scene",
        "ext": "html",
        "refs": ["procedural-recipes.md"],
        "size": (800, 600),
        "request": "An 800x600 dusk illustration of a calm mountain lake: layered mountain "
        "ridges, a pine forest on the shore, a small lit stone watchtower on a hill, soft clouds, "
        "stars appearing, the lake with reflections and mist, one small boat.",
    },
    "icon2": {
        "kind": "icon",
        "ext": "svg",
        "refs": ["icons.md", "palettes.md"],
        "size": (512, 512),
        "request": "A modern app icon (512x512 SVG) for a note-taking app called 'Notlar': "
        "rounded-square background, a notepad sheet with a few text lines and a pencil lying "
        "diagonally across it. Readable at 32px.",
    },
}
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "icon_search",
            "description": "Search open-source icon glyphs (lucide/tabler/ph). Returns prefix:name ids.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                    "prefix": {"type": "string", "enum": ["lucide", "tabler", "ph"]},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "icon_get",
            "description": "Get a <g> SVG snippet of an icon for a 512x512 canvas. Prefer filled glyphs (ph:*-fill, tabler:*-filled) for app-icon motifs.",
            "parameters": {
                "type": "object",
                "properties": {
                    "icon": {"type": "string", "description": "prefix:name"},
                    "size": {"type": "number", "description": "px, default 380"},
                    "cx": {"type": "number", "description": "glyph CENTRE x, default 256"},
                    "cy": {"type": "number", "description": "glyph CENTRE y, default 256"},
                    "color": {"type": "string"},
                    "stroke_width": {"type": "number"},
                },
                "required": ["icon"],
            },
        },
    },
]


def system_prompt(refs: list[str]) -> str:
    parts = [(SKILL / "SKILL.md").read_text(encoding="utf-8")]
    parts += [(SKILL / "references" / r).read_text(encoding="utf-8") for r in refs]
    parts.append(
        "You cannot run shell commands or see images; the harness renders your file, runs the "
        "checks and the vision critic, and reports back. You MAY call the icon_search / icon_get "
        "tools. Reply with exactly ONE fenced code block containing the complete file."
    )
    return "\n\n---\n".join(parts)


def run_tool(name: str, args: dict) -> str:
    try:
        if name == "icon_search":
            return json.dumps(icons.search(args["query"], args.get("prefix", "lucide")))
        if name == "icon_get":
            return icons.snippet(
                args["icon"],
                args.get("size", 380),
                args.get("cx"),
                args.get("cy"),
                args.get("color", "#FFFFFF"),
                args.get("stroke_width"),
            )
    except (icons.IconError, KeyError) as exc:
        return f"error: {exc}"
    return f"error: unknown tool {name}"


def chat(model: str, msgs: list[dict], key: str, use_tools: bool, log: dict) -> str:
    for _ in range(8):  # tool-call turns
        body = {"model": model, "messages": msgs, "max_tokens": 9000, "temperature": 0.3}
        body["usage"] = {"include": True}
        if use_tools:
            body["tools"] = TOOLS
        r = httpx.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={"Authorization": f"Bearer {key}", "X-Title": "code-to-image eval"},
            json=body,
            timeout=300,
        )
        if r.status_code != 200:
            raise RuntimeError(critic.mask(f"coder API {r.status_code}: {r.text[:300]}", key))
        d = r.json()
        log["coder_cost"] += (d.get("usage") or {}).get("cost") or 0
        msg = d["choices"][0]["message"]
        calls = msg.get("tool_calls") or []
        if not calls:
            return msg.get("content") or ""
        msgs.append({"role": "assistant", "content": msg.get("content") or "", "tool_calls": calls})
        for c in calls:
            args = json.loads(c["function"].get("arguments") or "{}")
            out = run_tool(c["function"]["name"], args)
            log["tool_calls"].append(f"{c['function']['name']}({args})")
            msgs.append({"role": "tool", "tool_call_id": c["id"], "content": out})
    return ""


def extract(text: str) -> str | None:
    blocks = re.findall(r"```[a-zA-Z]*\n(.*?)```", text, re.S)
    return max(blocks, key=len) if blocks else None


def numbered(code: str) -> str:
    return "\n".join(f"{i:4d} | {ln}" for i, ln in enumerate(code.splitlines(), 1))


def render(src: Path, w: int, h: int) -> tuple[bool, list[str], str]:
    cmd = [sys.executable, str(SKILL / "scripts" / "render.py"), str(src), "--width", str(w)]
    cmd += ["--height", str(h), "--no-full-page"]
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    out = (p.stderr + p.stdout).strip()
    lint = [ln for ln in out.splitlines() if ln.startswith("[LINT]") and "issue(s)" not in ln]
    return p.returncode == 0, lint, out


def run_task(name: str, t: dict, a: argparse.Namespace, key: str) -> dict:
    request = t["request"] + (" " + SCENE if t["ext"] == "html" else "")
    msgs = [
        {"role": "system", "content": system_prompt(t["refs"])},
        {"role": "user", "content": request},
    ]
    log = {"task": name, "model": a.model, "rounds": [], "coder_cost": 0.0, "critic_cost": 0.0}
    log["tool_calls"] = []
    t0 = time.time()
    for rnd in range(1, a.rounds + 1):
        reply = chat(a.model, msgs, key, t["kind"] == "icon", log)
        code = extract(reply)
        msgs.append({"role": "assistant", "content": reply})
        if not code:
            log["rounds"].append({"round": rnd, "result": "no code block"})
            msgs.append({"role": "user", "content": "No fenced code block. Send the full file."})
            continue
        src = a.out / f"{name}_r{rnd}.{t['ext']}"
        src.write_text(code, encoding="utf-8")
        ok, lint, out = render(src, *t["size"])
        entry = {"round": rnd, "render_ok": ok, "lint": lint, "lines": code.count("\n") + 1}
        log["rounds"].append(entry)
        if not ok or lint:
            problems = out if not ok else "\n".join(lint)
            feedback = f"render.py reported:\n{problems}"
        elif a.critic:
            try:
                v = critic.critique(
                    src.with_suffix(".png"), t["request"], code, t["kind"], a.critic, key=key
                )
            except critic.CriticError as exc:
                entry["critic_error"] = str(exc)
                break
            log["critic_cost"] += v.get("cost_usd") or 0
            entry["score"], entry["verdict"] = v["score"], v["verdict"]
            entry["issues"] = v["issues"]
            if v["verdict"] == "pass":
                break
            feedback = "Vision critic verdict (you cannot see the image; trust it):\n" + json.dumps(
                {k: v[k] for k in ("score", "summary", "missing", "issues")}, indent=1
            )
        else:
            break
        msgs.append(
            {
                "role": "user",
                "content": f"{feedback}\n\nYour current file with line numbers:\n{numbered(code)}"
                "\n\nFix ONLY the reported problems (change only the named lines and what they "
                "require; keep every other line identical). Send the complete corrected file.",
            }
        )
    scored = [r for r in log["rounds"] if "score" in r]
    # final = best critic score (later round wins ties); without critic: last clean render
    best = max(scored, key=lambda r: (r["score"], r["round"])) if scored else None
    clean = [r for r in log["rounds"] if r.get("render_ok") and not r.get("lint")]
    log["best_round"] = (best or (clean[-1] if clean else {})).get("round")
    log["seconds"] = round(time.time() - t0, 1)
    return log


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--model", required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--tasks", default=",".join(TASKS))
    ap.add_argument("--critic", help="vision critic model (omit to skip the critic)")
    ap.add_argument("--rounds", type=int, default=4)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    key = critic.api_key()
    results = [run_task(n, TASKS[n], a, key) for n in a.tasks.split(",")]
    (a.out / "log.json").write_text(
        json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    for r in results:
        rounds = " | ".join(
            f"r{x['round']}:{'ok' if x.get('render_ok') else 'ERR'}"
            + (f" lint{len(x['lint'])}" if x.get("lint") else "")
            + (f" score{x['score']}" if "score" in x else "")
            for x in r["rounds"]
        )
        cost = r["coder_cost"] + r["critic_cost"]
        print(
            f"{r['task']:7} ${cost:.4f} {r['seconds']}s tools={len(r['tool_calls'])} "
            f"best=r{r['best_round']} :: {rounds}"
        )


if __name__ == "__main__":
    main()
