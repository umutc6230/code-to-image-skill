"""render_animation.py tests: deterministic frame contract, GIF + contact sheet, and animation [LINT]s."""

import subprocess
import sys
from pathlib import Path

from PIL import Image

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"


def run_anim(tmp_path: Path, name: str, html: str, extra: list[str] | None = None):
    src = tmp_path / name
    src.write_text(html, encoding="utf-8")
    out = tmp_path / (src.stem + ".gif")
    cmd = [
        sys.executable,
        str(SCRIPTS / "render_animation.py"),
        str(src),
        str(out),
        "--width",
        "240",
        "--height",
        "160",
        "--fps",
        "8",
        "--duration",
        "1.0",
        *(extra or []),
    ]
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    return p.returncode, p.stdout + p.stderr, out, tmp_path / f"{src.stem}_sheet.png"


def test_missing_render_frame_aborts_with_lint(tmp_path):
    html = "<html><body><canvas width='240' height='160'></canvas></body></html>"
    code, out, _, _ = run_anim(tmp_path, "missing.html", html)
    assert code != 0
    assert "NO_RENDER_FRAME" in out


def test_static_animation_triggers_lint(tmp_path):
    html = (
        "<html><body style='margin:0'><canvas id='c' width='240' height='160'></canvas><script>"
        "const ctx=c.getContext('2d');"
        "window.renderFrame=()=>{ctx.fillStyle='#1E293B';ctx.fillRect(0,0,240,160);};"
        "</script></body></html>"
    )
    code, out, gif, sheet = run_anim(tmp_path, "static.html", html)
    assert code == 0, out
    assert "STATIC_ANIMATION" in out
    assert gif.exists() and sheet.exists()


def test_seamless_loop_animation_renders_clean_gif_and_sheet(tmp_path):
    html = (
        "<html><body style='margin:0'><canvas id='c' width='240' height='160'></canvas><script>"
        "const ctx=c.getContext('2d');"
        "window.renderFrame=(t)=>{"
        "ctx.fillStyle='#0F172A';ctx.fillRect(0,0,240,160);"
        "const x=120+Math.cos(t*Math.PI*2)*50, y=80+Math.sin(t*Math.PI*2)*25;"
        "ctx.fillStyle='#38BDF8';ctx.beginPath();ctx.arc(x,y,24,0,Math.PI*2);ctx.fill();"
        "};"
        "</script></body></html>"
    )
    code, out, gif, sheet = run_anim(tmp_path, "loop.html", html)
    assert code == 0 and "[LINT]" not in out, out
    assert gif.exists() and sheet.exists()
    im = Image.open(gif)
    assert getattr(im, "n_frames", 1) == 8
    assert Image.open(sheet).size[0] > 240
