#!/usr/bin/env python3
"""Evaluate the skill with any OpenRouter model: everything is drawn by the model's own code.

Loop per task: SKILL.md (+ references) as system prompt -> model writes the whole file -> render.py
-> [LINT] fed back -> when clean:
  --self-vision : the model gets its OWN rendered PNG and must judge and fix it itself
                  (the critic only scores, its notes are not shown to the model)
  otherwise     : the critic's verdict (score + issues with line numbers) is fed back as text
--drafts N: the first draft is made N times in parallel (different compositions) and the critic
picks the best by pairwise comparison. --blockout (scenes): stage 1 is a flat-shape blockout judged
on composition rules (revised once if < 8), stage 2 adds detail on the approved layout.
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
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image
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
ANIM_REFS = ["animations.md"]
ANIM_NOTE = (
    "Body margin 0, canvas exactly 640x400. Define window.renderFrame(t, i, total) for a seamless "
    "loop (t in [0, 1)). Start with a 4-line Beat Sheet comment (Primary, Secondary, Micro-details, Rig)."
)


def _task(kind: str, request: str) -> dict:
    if kind == "animation":
        return {
            "kind": kind,
            "ext": "html",
            "refs": ANIM_REFS,
            "size": (640, 400),
            "request": request,
        }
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
    "metal": _task(
        "icon", "A brushed metal compass app icon, original SVG, one red needle, legible at 32px."
    ),
    "glass": _task(
        "icon",
        "A translucent teal glass bottle app icon, original SVG, visible rim and thickness, legible at 32px.",
    ),
    "clay": _task(
        "icon",
        "A modern app icon (512x512 SVG) in soft 3D CLAY style for a music app called 'Ritim': "
        "headphones or a music note as the main motif. Readable at 32px.",
    ),
    "penguin_anim": _task(
        "animation",
        "A 640x400 seamless looping animation of a charming penguin wearing a red beanie and "
        "waving scarf riding a vintage bicycle along a snowy mountain road at sunrise: 2-bone IK "
        "legs with webbed orange feet locked to rotating pedals, spinning spoked wheels, parallax "
        "snow hills and pines, plus micro-details (eye blink, cold breath puff from beak, and "
        "wheel snow spray).",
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


def chat(
    model: str, msgs: list[dict], key: str, log: dict, reasoning: int = 6000, temp: float = 0.3
) -> str:
    # reasoning models spend max_tokens on thinking first: cap thinking, leave room for the file
    body = {"model": model, "messages": msgs, "max_tokens": 32000, "temperature": temp}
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


def render(src: Path, w: int, h: int, kind: str = "scene") -> tuple[bool, list[str], str]:
    if kind == "animation":
        cmd = [
            sys.executable,
            str(SKILL / "scripts" / "render_animation.py"),
            str(src),
            str(src.with_suffix(".gif")),
            "--width",
            str(w),
            "--height",
            str(h),
            "--fps",
            "18",
            "--duration",
            "2.5",
            "--sheet",
            str(src.with_suffix(".png")),
        ]
    else:
        cmd = [sys.executable, str(SKILL / "scripts" / "render.py"), str(src), "--width", str(w)]
        cmd += ["--height", str(h), "--no-full-page"]
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=240)
    out = (p.stderr + p.stdout).strip()
    lint = [ln for ln in out.splitlines() if ln.startswith("[LINT]") and "issue(s)" not in ln]
    return p.returncode == 0, lint, out


def image_part(png: Path) -> dict:
    return {"type": "image_url", "image_url": {"url": critic._image_data_url(png)}}


def feedback_views(png: Path, kind: str, issues: list[dict]) -> list[dict]:
    parts = [image_part(png)]
    with Image.open(png) as im:
        if kind == "icon":
            small = png.with_suffix(".32.png")
            im.resize((32, 32), Image.Resampling.LANCZOS).save(small)
            parts.extend(
                [
                    {"type": "text", "text": "Actual 32 px icon: check silhouette."},
                    image_part(small),
                ]
            )
        regions = [
            "top-left",
            "top-center",
            "top-right",
            "middle-left",
            "center",
            "middle-right",
            "bottom-left",
            "bottom-center",
            "bottom-right",
        ]
        region = next(
            (issue.get("region") for issue in issues if issue.get("region") in regions), None
        )
        if region:
            row, col = divmod(regions.index(region), 3)
            w, h = im.size
            x, y = col * w // 4, row * h // 4
            detail = png.with_suffix(".detail.png")
            im.crop((x, y, x + w // 2, y + h // 2)).save(detail)
            parts.extend(
                [
                    {
                        "type": "text",
                        "text": f"Detail from {region}: inspect lighting, edges and material.",
                    },
                    image_part(detail),
                ]
            )
    return parts


VARIANTS = [
    "",
    "Variant B: choose a clearly DIFFERENT composition from the obvious one (different focal "
    "placement, different foreground framing, different light position).",
    "Variant C: yet another distinct composition (e.g. a diagonal or S-curve layout, focal point "
    "on the other third, a different viewpoint height).",
    "Variant D: a bold, unusual but still faithful composition.",
]

BLOCKOUT = (
    "\n\nSTAGE 1 - BLOCKOUT. Write the file with the plan comment (sections 0 and 0b checklist) and "
    "ONLY flat single-colour shapes: the sky gradient, every mountain range / ground layer as its "
    "final silhouette, water, and every object as a simple flat silhouette at its FINAL position and "
    "size. No textures, no details, no effects, no kit.finish. It will be judged on composition only."
)
DETAIL = (
    "STAGE 2 - DETAIL. The blockout above is approved. Keep every position, size and silhouette "
    "exactly; now draw all detail with the techniques (textures, shading, reflections, glows), add "
    "the effects and the finish. Send the complete file."
)


def with_hint(msgs: list[dict], hint: str) -> list[dict]:
    if not hint:
        return msgs
    last = dict(msgs[-1])
    if isinstance(last["content"], str):
        last["content"] = last["content"] + "\n\n" + hint
    else:
        last["content"] = last["content"] + [{"type": "text", "text": hint}]
    return msgs[:-1] + [last]


def best_of(
    prefix: str, msgs: list[dict], t: dict, a: argparse.Namespace, key: str, log: dict, kind: str
) -> tuple[str, str, Path] | None:
    """Generate a.drafts variants in parallel, render them, keep the pairwise-best one."""
    n = max(1, a.drafts)
    temps = [0.3, 0.8, 0.9, 1.0]

    def one(i: int):
        reply = chat(
            a.model, with_hint(msgs, VARIANTS[i % 4]), key, log, a.reasoning_tokens, temps[i % 4]
        )
        code = extract(reply)
        if not code:
            return None
        src = a.out / f"{prefix}_d{i + 1}.{t['ext']}"
        src.write_text(code, encoding="utf-8")
        ok, lint, _ = render(src, *t["size"])
        log.setdefault("drafts", []).append(
            {"file": src.name, "render_ok": ok, "lint": lint, "stage": prefix}
        )
        return (reply, code, src.with_suffix(".png"), ok, lint) if ok else None

    with ThreadPoolExecutor(n) as ex:
        cands = [c for c in ex.map(one, range(n)) if c]
    if not cands:
        return None
    clean = [c for c in cands if not c[4]] or cands  # prefer drafts without lint
    champ = clean[0]
    for cand in clean[1:]:
        try:
            res = critic.compare(champ[2], cand[2], t["request"], kind, a.critic, key=key)
        except critic.CriticError as exc:
            log.setdefault("warnings", []).append(f"compare failed: {exc}")
            continue
        log["critic_cost"] += res["cost_usd"] or 0
        log.setdefault("picks", []).append(
            {"a": champ[2].name, "b": cand[2].name, "winner": res["winner"], "why": res["reasons"]}
        )
        if res["winner"] == "B":
            champ = cand
    return champ[0], champ[1], champ[2]


def blockout_stage(
    name: str, t: dict, a: argparse.Namespace, key: str, msgs: list[dict], log: dict
) -> None:
    """Composition first: pick the best blockout, check it against the rules, revise once,
    then hand the approved blockout to the detail stage (mutates msgs)."""
    msgs[-1] = {"role": "user", "content": msgs[-1]["content"] + BLOCKOUT}
    picked = best_of(f"{name}_blockout", msgs, t, a, key, log, "blockout")
    if not picked:
        msgs[-1] = {"role": "user", "content": msgs[-1]["content"].replace(BLOCKOUT, "")}
        log.setdefault("warnings", []).append("no usable blockout; skipped stage 1")
        return
    reply, code, png = picked
    v = critic.critique(png, t["request"], code, "blockout", a.critic, key=key)
    log["critic_cost"] += v.get("cost_usd") or 0
    log["blockout"] = [{"file": png.name, "score": v["score"], "issues": v["issues"]}]
    msgs.append({"role": "assistant", "content": reply})
    if v["score"] < 8:  # one composition revision before any detail is drawn
        note = (
            "Here is your blockout. Check it against the composition rules (0b) and fix what is "
            "wrong. Keep it a flat blockout."
            if a.self_vision
            else "Composition critic on your blockout:\n"
            + json.dumps({k: v[k] for k in ("score", "issues")}, indent=1)
        )
        text = f"{note}\n\n{numbered(code)}\n\nSend the complete corrected blockout."
        msgs.append(
            {
                "role": "user",
                "content": [{"type": "text", "text": text}, image_part(png)]
                if a.self_vision
                else text,
            }
        )
        reply2 = chat(a.model, msgs, key, log, a.reasoning_tokens)
        code2 = extract(reply2)
        if code2:
            src = a.out / f"{name}_blockout_rev.{t['ext']}"
            src.write_text(code2, encoding="utf-8")
            ok, lint, _ = render(src, *t["size"])
            if ok:
                v2 = critic.critique(
                    src.with_suffix(".png"), t["request"], code2, "blockout", a.critic, key=key
                )
                log["critic_cost"] += v2.get("cost_usd") or 0
                log["blockout"].append({"file": src.name, "score": v2["score"]})
                if v2["score"] >= v["score"]:
                    reply, code, png = reply2, code2, src.with_suffix(".png")
        msgs.append({"role": "assistant", "content": reply})
    text = f"{DETAIL}\n\nApproved blockout:\n{numbered(code)}"
    msgs.append(
        {
            "role": "user",
            "content": [{"type": "text", "text": text}, image_part(png)] if a.self_vision else text,
        }
    )


FIX = (
    "Fix ONLY what is wrong (change only the lines that cause it; keep every other line "
    "identical). Send the complete corrected file."
)


def run_task(name: str, t: dict, a: argparse.Namespace, key: str) -> dict:
    suffix = (
        (" " + ANIM_NOTE)
        if t["kind"] == "animation"
        else (" " + SCENE if t["ext"] == "html" else "")
    )
    request = t["request"] + suffix
    msgs = [
        {"role": "system", "content": system_prompt(t["refs"], a.self_vision)},
        {"role": "user", "content": request},
    ]
    log = {"task": name, "model": a.model, "rounds": [], "coder_cost": 0.0, "critic_cost": 0.0}
    t0 = time.time()
    best = {"score": -1, "code": None, "round": None, "verdict": None, "png": None}
    saw_render = False
    regions_by_png = {}
    staged = a.blockout and t["kind"] == "scene"
    if staged:
        blockout_stage(name, t, a, key, msgs, log)
    for rnd in range(1, a.rounds + 1):
        if rnd == 1 and a.drafts > 1 and not staged:
            picked = best_of(name, msgs, t, a, key, log, t["kind"])
            reply = picked[0] if picked else chat(a.model, msgs, key, log, a.reasoning_tokens)
        else:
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
        ok, lint, out = (
            render(src, *t["size"], t["kind"])
            if t["kind"] == "animation"
            else render(src, *t["size"])
        )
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
                regions_by_png[png] = v["issues"]
                if v["verdict"] == "pass" and (not a.self_vision or saw_render):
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
        if a.self_vision and image is not None and rnd < a.rounds:
            content.extend(feedback_views(image, t["kind"], regions_by_png.get(image, [])))
            saw_render = True
            entry["sent_to_next_round"] = True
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
    ap.add_argument(
        "--drafts", type=int, default=1, help="parallel first drafts, pairwise best (3 recommended)"
    )
    ap.add_argument(
        "--blockout",
        action="store_true",
        help="scenes: flat-shape composition stage first (experimental: no gain measured)",
    )
    a = ap.parse_args()
    if a.self_vision and a.rounds < 2:
        ap.error("--self-vision requires --rounds >= 2 to review a rendered image")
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
