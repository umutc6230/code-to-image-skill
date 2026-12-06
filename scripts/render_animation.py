#!/usr/bin/env python3
"""Render deterministic code-driven animations to GIF/MP4 + a keyframe contact sheet.

Urun sahibi: Umut Celik - https://x.com/umutc6230 - https://github.com/umutc6230

Contract:
    The HTML file defines `window.renderFrame(t, frameIndex, totalFrames)` where
    `t` runs in [0, 1) (for seamless loops, t=0 and t=1 should match).

Usage:
    python render_animation.py anim.html [out.gif|out.mp4]
        [--width 640] [--height 400] [--fps 24] [--duration 3.0] [--loop]
        [--sheet anim_sheet.png] [--sheet-frames 6]

Outputs:
    - Animated GIF (via ffmpeg palettegen/paletteuse when available, else Pillow)
      or MP4 (H.264 yuv420p via ffmpeg)
    - Contact sheet PNG showing evenly spaced keyframes with t=... labels
      (used for visual inspection and `critic.py --kind animation`)
    - Automated [LINT] checks on stderr: NO_RENDER_FRAME, STATIC_ANIMATION,
      LOOP_SEAM, EMPTY_REGION, HOLES, JS pageerror, [KIT] warnings
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageStat

# Reuse canvas/SVG in-page lint from render.py
sys.path.insert(0, str(Path(__file__).resolve().parent))
import render as base_render  # noqa: E402


def _mean_diff(img_a: Image.Image, img_b: Image.Image) -> float:
    a = img_a.convert("RGB").resize((160, 100))
    b = img_b.convert("RGB").resize((160, 100))
    diff = ImageChops.difference(a, b)
    stat = ImageStat.Stat(diff)
    return sum(stat.mean) / 3.0


def _build_contact_sheet(
    frame_paths: list[Path],
    sheet_path: Path,
    count: int = 6,
) -> None:
    if not frame_paths:
        return
    n = len(frame_paths)
    count = max(2, min(count, n))
    indices = [round(i * (n - 1) / (count - 1)) for i in range(count)]
    # Keep evenly spaced unique indices (prefer t = 0, 1/k, ..., (k-1)/k for loops)
    if count <= n:
        indices = [int(i * n / count) for i in range(count)]
    thumbs: list[tuple[float, Image.Image]] = []
    for idx in indices:
        im = Image.open(frame_paths[idx]).convert("RGB")
        thumbs.append((idx / n, im))

    cols = 3 if count >= 6 else min(count, 3)
    rows = (len(thumbs) + cols - 1) // cols
    tw, th = thumbs[0][1].size
    # Scale each tile to a crisp readable size (~360px wide)
    scale = min(1.0, 360 / max(1, tw))
    cw, ch = int(tw * scale), int(th * scale)
    pad = 12
    bar_h = 24
    sheet_w = pad + cols * (cw + pad)
    sheet_h = pad + rows * (ch + bar_h + pad)

    sheet = Image.new("RGB", (sheet_w, sheet_h), (11, 17, 32))
    draw = ImageDraw.Draw(sheet)
    for k, (t_val, im) in enumerate(thumbs):
        r, c = divmod(k, cols)
        x = pad + c * (cw + pad)
        y = pad + r * (ch + bar_h + pad)
        tile = im.resize((cw, ch), Image.Resampling.LANCZOS)
        sheet.paste(tile, (x, y + bar_h))
        draw.rectangle([x, y, x + cw - 1, y + bar_h - 1], fill=(30, 41, 59))
        draw.text((x + 8, y + 6), f"Frame {indices[k]}/{n}  t={t_val:.2f}", fill=(226, 232, 240))
    sheet.save(sheet_path)


def _encode_gif_ffmpeg(frame_dir: Path, out: Path, fps: int) -> bool:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return False
    pattern = str(frame_dir / "frame_%05d.png")
    palette = frame_dir / "palette.png"
    p1 = subprocess.run(
        [
            ffmpeg,
            "-y",
            "-framerate",
            str(fps),
            "-i",
            pattern,
            "-vf",
            "palettegen=stats_mode=diff",
            str(palette),
        ],
        capture_output=True,
        text=True,
    )
    if p1.returncode != 0 or not palette.exists():
        return False
    p2 = subprocess.run(
        [
            ffmpeg,
            "-y",
            "-framerate",
            str(fps),
            "-i",
            pattern,
            "-i",
            str(palette),
            "-lavfi",
            "paletteuse=dither=bayer:bayer_scale=3",
            str(out),
        ],
        capture_output=True,
        text=True,
    )
    return p2.returncode == 0 and out.exists()


def _encode_gif_pillow(frame_paths: list[Path], out: Path, fps: int) -> None:
    imgs = [Image.open(p).convert("RGBA") for p in frame_paths]
    paletted = [im.convert("P", palette=Image.Palette.ADAPTIVE, colors=256) for im in imgs]
    duration_ms = max(20, int(round(1000 / max(1, fps))))
    paletted[0].save(
        out,
        save_all=True,
        append_images=paletted[1:],
        duration=duration_ms,
        loop=0,
        optimize=True,
    )


def _encode_mp4_ffmpeg(frame_dir: Path, out: Path, fps: int) -> None:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        sys.exit("ffmpeg is required on PATH to export .mp4 animations.")
    pattern = str(frame_dir / "frame_%05d.png")
    subprocess.run(
        [
            ffmpeg,
            "-y",
            "-framerate",
            str(fps),
            "-i",
            pattern,
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-crf",
            "18",
            "-movflags",
            "+faststart",
            str(out),
        ],
        check=True,
        capture_output=True,
    )


def render_animation(
    src: Path,
    out: Path,
    width: int = 640,
    height: int = 400,
    fps: int = 24,
    duration: float = 3.0,
    loop: bool = True,
    sheet_path: Path | None = None,
    sheet_frames: int = 6,
    scale: int = 1,
) -> Path:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        sys.exit("Install playwright: pip install playwright && playwright install chromium")

    total_frames = max(2, int(round(fps * duration)))
    sheet_out = sheet_path or out.with_name(f"{out.stem}_sheet.png")
    warnings: list[str] = []

    with tempfile.TemporaryDirectory(prefix="c2i_anim_") as tmp:
        frame_dir = Path(tmp)
        frame_paths: list[Path] = []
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

            page = browser.new_page(
                viewport={"width": width, "height": height},
                device_scale_factor=scale,
            )
            js_errors: list[str] = []
            page.on("pageerror", lambda err: js_errors.append(str(err)))
            console: list[str] = []
            page.on(
                "console",
                lambda m: console.append(m.text) if m.type in ("warning", "error") else None,
            )
            page.goto(src.resolve().as_uri())
            page.wait_for_load_state("networkidle")

            has_fn = page.evaluate("() => typeof window.renderFrame === 'function'")
            if not has_fn:
                browser.close()
                sys.exit(
                    "[LINT] NO_RENDER_FRAME: define `window.renderFrame = (t, i, total) => { ... }` "
                    "in your animation HTML (see references/animations.md)."
                )

            lint_check_frames = {0, total_frames // 2}
            for i in range(total_frames):
                t = i / total_frames if loop else (i / max(1, total_frames - 1))
                try:
                    page.evaluate(
                        "([t, i, n]) => window.renderFrame(t, i, n)", [t, i, total_frames]
                    )
                except Exception as exc:
                    browser.close()
                    sys.exit(f"JS error during renderFrame(t={t:.3f}):\n{exc}")
                if js_errors:
                    browser.close()
                    sys.exit("JS pageerror during animation render:\n" + "\n".join(js_errors))
                if i in lint_check_frames:
                    for w in page.evaluate(base_render.LINT_JS, False):
                        if w not in warnings:
                            warnings.append(w)
                fp = frame_dir / f"frame_{i:05d}.png"
                page.screenshot(path=str(fp), full_page=False)
                frame_paths.append(fp)

            browser.close()

        console = [c for c in console if "willReadFrequently" not in c]
        for c in console:
            w = c if c.startswith("[KIT]") else f"CONSOLE: {c}"
            if w not in warnings:
                warnings.append(w)

        # Motion & loop seam checks
        sample_ids = sorted({0, total_frames // 4, total_frames // 2, (3 * total_frames) // 4})
        sample_imgs = [Image.open(frame_paths[i]) for i in sample_ids]
        max_motion = max(
            (_mean_diff(sample_imgs[0], im) for im in sample_imgs[1:]),
            default=0.0,
        )
        if max_motion < 0.8:
            warnings.append(
                f"STATIC_ANIMATION: keyframes barely change (max diff={max_motion:.2f}). "
                "Ensure renderFrame(t) updates positions/angles/phases as a function of t."
            )

        if loop and total_frames >= 6:
            im0 = Image.open(frame_paths[0])
            im1 = Image.open(frame_paths[1])
            im_last = Image.open(frame_paths[-1])
            step_diff = max(0.5, _mean_diff(im0, im1))
            seam_diff = _mean_diff(im_last, im0)
            if seam_diff > max(12.0, step_diff * 4.5):
                warnings.append(
                    f"LOOP_SEAM: visible jump between last frame and frame 0 "
                    f"(seam_diff={seam_diff:.1f} vs step_diff={step_diff:.1f}). "
                    "Use periodic functions sin/cos(2*Math.PI*t*k) and modulo-wrapped parallax."
                )

        for w in warnings:
            print(f"[LINT] {w}", file=sys.stderr)
        if warnings:
            print(
                f"[LINT] {len(warnings)} issue(s): fix them in code and re-render.",
                file=sys.stderr,
            )

        _build_contact_sheet(frame_paths, sheet_out, count=sheet_frames)

        ext = out.suffix.lower()
        if ext == ".gif":
            if not _encode_gif_ffmpeg(frame_dir, out, fps):
                _encode_gif_pillow(frame_paths, out, fps)
        elif ext == ".mp4":
            _encode_mp4_ffmpeg(frame_dir, out, fps)
        else:
            sys.exit(f"Unsupported animation output format: {ext} (use .gif or .mp4)")

    return sheet_out


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("input", type=Path)
    ap.add_argument("output", type=Path, nargs="?")
    ap.add_argument("--width", type=int, default=640)
    ap.add_argument("--height", type=int, default=400)
    ap.add_argument("--fps", type=int, default=24)
    ap.add_argument("--duration", type=float, default=3.0)
    ap.add_argument("--no-loop", action="store_true", help="Disable seamless-loop check")
    ap.add_argument("--sheet", type=Path, help="Contact sheet PNG path")
    ap.add_argument("--sheet-frames", type=int, default=6)
    ap.add_argument("--scale", type=int, default=1, choices=(1, 2), help="Device scale factor")
    args = ap.parse_args()

    src: Path = args.input
    if not src.exists():
        sys.exit(f"Input file not found: {src}")

    out: Path = args.output or src.with_suffix(".gif")
    sheet = render_animation(
        src=src,
        out=out,
        width=args.width,
        height=args.height,
        fps=args.fps,
        duration=args.duration,
        loop=not args.no_loop,
        sheet_path=args.sheet,
        sheet_frames=args.sheet_frames,
        scale=args.scale,
    )
    print(out)
    print(f"sheet: {sheet}")


if __name__ == "__main__":
    main()
