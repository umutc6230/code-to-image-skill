#!/usr/bin/env python3
"""Evaluate the skill with any OpenRouter model: everything is drawn by the model's own code.

Loop per task: SKILL.md (+ references) as system prompt -> model writes the whole file -> render.py
-> [LINT] fed back -> when clean:
  --self-vision : the model gets its OWN rendered PNG and must judge and fix it itself
                  (the critic only scores, its notes are not shown to the model)
  otherwise     : the critic's verdict (score + issues with line numbers) is fed back as text
Regressions (lower score or a broken render) are discarded: the next round restarts from the best
version. Up to --rounds renders per task; the best-scoring round is the result.

Usage:
    python eval/harness.py --model qwen/qwen3.8-27b --out runs/q38 --self-vision
                           [--tasks painted,clay] [--critic google/gemini-3.6-flash] [--rounds 4]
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

KIT_URL = (SKILL / "scripts" / "canvas_kit.js").as_uri()
SCENE = (
    f'The effects kit is at <script src="{KIT_URL}"></script> (effects only). '
    "Body margin 0, canvas exactly 800x600."
)
SCENE_REFS = ["drawing-techniques.md", "palettes.md"]
ICON_REFS = ["icons.md", "palettes.md", "icon-styles.md"]


def _task(kind: str, request: str) -> dict:
    scene = kind == "scene"
    return {
        "kind": kind,
        "ext": "html" if scene else "svg",
        "refs": SCENE_REFS if scene else ICON_REFS,
        "size": (800, 600) if scene else (512, 512),
        "request": request,
    }


TASKS = {
    "scene": _task(
        "scene",
        "An 800x600 night illustration of the Istanbul Bosphorus: crescent moon, stars, a lit "
        "suspension bridge, a city skyline with a historic stone tower on the hill, water with "
        "reflections and mist, and one illuminated ferry.",
    ),
    "scene2": _task(
        "scene",
        "An 800x600 dusk illustration of a calm mountain lake: layered mountain ridges, a pine "
        "forest on the shore, a small lit stone watchtower on a hill, soft clouds, stars "
        "appearing, the lake with reflections and mist, one small boat.",
    ),
    "icon": _task(
        "icon",
        "A modern app icon (512x512 SVG) for a weather app called 'Bulut': rounded-square "
        "background, a soft cloud partially covering a sun. Readable at 32px.",
    ),
    "icon2": _task(
        "icon",
        "A modern app icon (512x512 SVG) for a note-taking app called 'Notlar': rounded-square "
        "background, a notepad sheet with a few text lines and a pencil lying diagonally across "
        "it. Readable at 32px.",
    ),
    "painted": _task(
        "scene",
        "An 800x600 PAINTED (oil / gouache painting look) illustration of a snowy mountain "
        "village at golden hour: snow-capped peaks, a few lit wooden cabins, pine trees, a frozen "
        "lake, warm light shafts through the valley.",
    ),
    "cinematic": _task(
        "scene",
        "An 800x600 CINEMATIC, dramatic illustration of a desert at sunset: layered dunes, "
        "distant mountains, a small oasis with palm trees and a glowing tent, birds.",
    ),
    "pixel": _task(
        "scene",
        "An 800x600 PIXEL-ART (16-bit game style) harbour at night: a lighthouse with a beam, "
        "moored boats, town lights on a hill, moon and reflections.",
    ),
    "clay": _task(
        "icon",
        "A modern app icon (512x512 SVG) in soft 3D CLAY style for a music app called 'Ritim': "
        "headphones or a music note as the main motif. Readable at 32px.",
    ),
}


def system_prompt(refs: list[str], self_vision: bool) -> str:
    parts = [(SKILL / "SKILL.md").read_text(encoding="utf-8")]
    parts += [(SKILL / "references" / r).read_text(encoding="utf-8") for r in refs]
    see = (
        "After each render you will SEE your own image: judge it harshly against the request "
        "and the self-check list, then fix what you see."
        if self_vision
        else "You cannot see images; the harness reports lint results and a vision critic's verdict."
    )
    parts.append(
        "You cannot run shell commands; the harness renders your file and runs the checks. "
        f"{see} Draw every element with your own code (no ready-made objects exist). "
        "Reply with exactly ONE fenced code block containing the complete file."
    )
    return "\n\n---\n".join(parts)


def chat(model: str, msgs: list[dict], key: str, log: dict, reasoning: int = 6000) -> str:
    # reasoning models spend max_tokens on thinking first: cap thinking, leave room for the file
    body = {"model": model, "messages": msgs, "max_tokens": 32000, "temperature": 0.3}
    body["usage"] = {"include": True}
    if reasoning:
        body["reasoning"] = {"max_tokens": reasoning}
    r = httpx.post(
        "https://openrouter.ai/api/v1/chat/completions",
        headers={"Authorization": f"Bearer {key}", "X-Title": "code-to-image eval"},
        json=body,
        timeout=600,
    )
    if r.status_code != 200:
        raise RuntimeError(critic.mask(f"coder API {r.status_code}: {r.text[:300]}", key))
    d = r.json()
    log["coder_cost"] += (d.get("usage") or {}).get("cost") or 0
    choice = d["choices"][0]
    if choice.get("finish_reason") == "length":
        log.setdefault("warnings", []).append("coder hit max_tokens")
    return choice["message"].get("content") or ""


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


def image_part(png: Path) -> dict:
    return {"type": "image_url", "image_url": {"url": critic._image_data_url(png)}}


FIX = (
    "Fix ONLY what is wrong (change only the lines that cause it; keep every other line "
    "identical). Send the complete corrected file."
)


def run_task(name: str, t: dict, a: argparse.Namespace, key: str) -> dict:
    request = t["request"] + (" " + SCENE if t["ext"] == "html" else "")
    msgs = [
        {"role": "system", "content": system_prompt(t["refs"], a.self_vision)},
        {"role": "user", "content": request},
    ]
    log = {"task": name, "model": a.model, "rounds": [], "coder_cost": 0.0, "critic_cost": 0.0}
    t0 = time.time()
    best = {"score": -1, "code": None, "round": None, "verdict": None, "png": None}
    for rnd in range(1, a.rounds + 1):
        reply = chat(a.model, msgs, key, log, a.reasoning_tokens)
        code = extract(reply)
        msgs.append({"role": "assistant", "content": reply})
        if not code:
            cut = log.get("warnings") and log["warnings"][-1] == "coder hit max_tokens"
            log["rounds"].append({"round": rnd, "result": "truncated" if cut else "no code block"})
            msgs.append(
                {
                    "role": "user",
                    "content": "Your reply was cut off before the code. Think briefly and send ONLY the complete file in one fenced block."
                    if cut
                    else "No fenced code block. Send the full file.",
                }
            )
            continue
        src = a.out / f"{name}_r{rnd}.{t['ext']}"
        src.write_text(code, encoding="utf-8")
        png = src.with_suffix(".png")
        ok, lint, out = render(src, *t["size"])
        entry = {"round": rnd, "render_ok": ok, "lint": lint, "lines": code.count("\n") + 1}
        log["rounds"].append(entry)
        base, image = code, png if ok else None
        if not ok or lint:
            feedback = "render.py reported:\n" + (out if not ok else "\n".join(lint))
            if best["code"] and not ok:  # the fix broke the render: restart from the best version
                base, image = best["code"], best["png"]
                feedback += (
                    f"\n\nYour change BROKE the render. Discard it and start again from your best "
                    f"version (round {best['round']}, score {best['score']}) below; make a smaller, "
                    "safer change."
                )
        else:
            v = None
            if a.critic:
                try:
                    v = critic.critique(png, t["request"], code, t["kind"], a.critic, key=key)
                except critic.CriticError as exc:
                    entry["critic_error"] = str(exc)
            if v:
                log["critic_cost"] += v.get("cost_usd") or 0
                entry["score"], entry["verdict"] = v["score"], v["verdict"]
                entry["issues"] = v["issues"]
                if v["verdict"] == "pass":
                    break
            score = v["score"] if v else 0
            verdict = (
                json.dumps({k: v[k] for k in ("score", "summary", "missing", "issues")}, indent=1)
                if v
                else ""
            )
            if v and score < best["score"]:  # regression: go back to the best version
                base, image = best["code"], best["png"]
                feedback = (
                    f"That change made the image WORSE (score {best['score']} -> {score}). "
                    f"Discard it. Start again from your best version (round {best['round']}) and "
                    "try a DIFFERENT, smaller improvement."
                )
                if not a.self_vision:
                    feedback += "\nCritic notes for that best version:\n" + best["verdict"]
            else:
                best.update(score=score, code=code, round=rnd, verdict=verdict, png=png)
                feedback = (
                    "Here is your rendered image. Check it against the request, the composition "
                    "rules (section 0b: framed foreground, no straight horizontal lines, varied "
                    "peaks, no rows of objects, light between peaks) and the self-check list. First "
                    "list every visible problem, then fix them."
                    if a.self_vision
                    else "Vision critic verdict (you cannot see the image; trust it):\n" + verdict
                )
        text = f"{feedback}\n\nThe file to fix, with line numbers:\n{numbered(base)}\n\n{FIX}"
        content = [{"type": "text", "text": text}]
        if a.self_vision and image is not None:
            content.append(image_part(image))
        msgs.append({"role": "user", "content": content if a.self_vision else text})
    scored = [r for r in log["rounds"] if "score" in r]
    # final = best critic score (later round wins ties); without critic: last clean render
    top = max(scored, key=lambda r: (r["score"], r["round"])) if scored else None
    clean = [r for r in log["rounds"] if r.get("render_ok") and not r.get("lint")]
    log["best_round"] = (top or (clean[-1] if clean else {})).get("round")
    log["seconds"] = round(time.time() - t0, 1)
    return log


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--model", required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--tasks", default=",".join(TASKS))
    ap.add_argument("--critic", default=critic.DEFAULT_MODEL, help="scoring/feedback model")
    ap.add_argument("--self-vision", action="store_true", help="model sees its own renders")
    ap.add_argument("--rounds", type=int, default=4)
    ap.add_argument("--reasoning-tokens", type=int, default=6000, help="0 = do not send")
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
        print(f"{r['task']:9} ${cost:.4f} {r['seconds']}s best=r{r['best_round']} :: {rounds}")


if __name__ == "__main__":
    main()
