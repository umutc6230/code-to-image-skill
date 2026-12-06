"""render.py + canvas_kit.js guard'lari: kotu cizimler [LINT]/hata vermeli, iyiler temiz gecmeli.

Calistir: python -m pytest tests -q   (playwright + Edge/Chrome gerekir)
"""

import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
KIT = (SCRIPTS / "canvas_kit.js").as_uri()


def render(tmp_path: Path, name: str, body: str, w: int = 400, h: int = 300):
    src = tmp_path / name
    src.write_text(body, encoding="utf-8")
    p = subprocess.run(
        [
            sys.executable,
            str(SCRIPTS / "render.py"),
            str(src),
            "--width",
            str(w),
            "--height",
            str(h),
            "--no-full-page",
        ],
        capture_output=True,
        text=True,
        timeout=120,
    )
    return p.returncode, p.stdout + p.stderr, src.with_suffix(".png")


def scene(js: str) -> str:
    return (
        "<html><body style='margin:0'><canvas id=c width=400 height=300></canvas>"
        f"<script src='{KIT}'></script><script>"
        "const ctx=c.getContext('2d'),W=400,H=300,WL=210;"
        f"const kit=createCanvasKit(ctx,W,H,7);{js}</script></body></html>"
    )


def test_bad_icon_lint_and_transparent_corners(tmp_path):
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512">'
        '<rect width="512" height="512" rx="120" fill="#5AF"/>'
        '<ellipse cx="140" cy="130" rx="60" ry="40" fill="#fff" opacity="0.9"/>'
        '<ellipse cx="190" cy="145" rx="50" ry="35" fill="#fff" opacity="0.9"/></svg>'
    )
    code, out, png = render(tmp_path, "i.svg", svg, 512, 512)
    assert code == 0, out
    for tag in ("MOTIF_TOO_SMALL", "OFF_CENTER", "TRANSLUCENT_OVERLAP"):
        assert tag in out, out
    assert (
        Image.open(png).convert("RGBA").getpixel((2, 2))[3] == 0
    )  # rounded corner stays transparent


def test_pale_on_pale_icon_is_low_contrast(tmp_path):
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512">'
        '<rect x="32" y="32" width="448" height="448" rx="100" fill="#E8EEFB"/>'
        '<rect x="110" y="90" width="292" height="340" rx="24" fill="#FBFBFB"/></svg>'
    )
    _, out, _ = render(tmp_path, "pale.svg", svg, 512, 512)
    assert "LOW_CONTRAST" in out, out


def test_good_icon_is_clean(tmp_path):
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512">'
        '<rect width="512" height="512" rx="112" fill="#36F"/>'
        '<circle cx="300" cy="196" r="92" fill="#FB2"/>'
        '<path fill="#fff" d="M150 392 H362 A70 70 0 0 0 372 253 A104 104 0 0 0 176 262 '
        'A66 66 0 0 0 150 392 Z"/></svg>'
    )
    code, out, _ = render(tmp_path, "ok.svg", svg, 512, 512)
    assert code == 0 and "[LINT]" not in out, out


def test_clipped_icon_and_actionable_offsets(tmp_path):
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512">'
        '<rect width="512" height="512" rx="112" fill="#2563EB"/>'
        '<rect x="300" y="300" width="260" height="260" fill="#FFFFFF"/></svg>'
    )
    _, out, _ = render(tmp_path, "clip.svg", svg, 512, 512)
    assert "CLIPPED" in out and "translate(-174 -174)" in out, out


def test_icon_style_defs_render_clean(tmp_path):
    import re

    md = (SCRIPTS.parent / "references" / "icon-styles.md").read_text(encoding="utf-8")
    defs = dict(re.findall(r"## (\w+)\n.*?```svg\n(.*?)```", md, re.S))
    assert set(defs) == {"flat", "clay", "glossy", "glass", "longShadow"}
    for name, d in defs.items():
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512">'
            f'{d}<rect width="512" height="512" rx="112" fill="#5B21B6"/>'
            f'<g filter="url(#{name})"><circle cx="256" cy="256" r="150" fill="#FFF"/></g></svg>'
        )
        code, out, _ = render(tmp_path, f"is_{name}.svg", svg, 512, 512)
        assert code == 0 and "[LINT]" not in out, (name, out)


# A scene drawn with plain canvas calls (the model's own code) - the kit only adds effects.
OWN = (
    "const sky=ctx.createLinearGradient(0,0,0,WL);sky.addColorStop(0,'#1B1740');"
    "sky.addColorStop(1,'#F9A66C');ctx.fillStyle=sky;ctx.fillRect(0,0,W,WL);"
    "ctx.fillStyle='#3E2F63';ctx.beginPath();ctx.moveTo(0,WL);ctx.lineTo(0,150);"
    "ctx.lineTo(120,90);ctx.lineTo(220,160);ctx.lineTo(320,110);ctx.lineTo(400,170);"
    "ctx.lineTo(400,WL);ctx.fill();"
    "const sea=ctx.createLinearGradient(0,WL,0,H);sea.addColorStop(0,'#5A3A6E');"
    "sea.addColorStop(1,'#120C24');ctx.fillStyle=sea;ctx.fillRect(0,WL,W,H-WL);"
)


def test_kit_has_no_ready_made_objects(tmp_path):
    js = (
        "const banned=['mountains','boat','palm','preset','tower','hills','water','tree','village',"
        "'lighthouse','sailboat','cabin','tent','citySkyline','suspensionBridge','sun','crescentMoon'];"
        "const found=banned.filter(n=>typeof kit[n]==='function');"
        "if(found.length) throw new Error('ready-made objects in kit: '+found.join(','));" + OWN
    )
    code, out, _ = render(tmp_path, "noprefab.html", scene(js))
    assert code == 0 and "[LINT]" not in out, out


@pytest.mark.parametrize("style", ["flat", "painted", "cinematic", "pixel"])
def test_effects_on_own_drawing_render_clean(tmp_path, style):
    js = OWN + f"kit.haze(100,WL,'200,180,230',0.3);kit.godRays(300,120);kit.finish('{style}');"
    code, out, png = render(tmp_path, f"fx_{style}.html", scene(js))
    assert code == 0 and "[LINT]" not in out, out
    if style == "pixel":  # 5px blocks: neighbours inside a block are identical
        im = Image.open(png).convert("RGB")
        assert im.getpixel((20, 20)) == im.getpixel((24, 24))


def test_bad_effect_arguments_all_reported_with_line(tmp_path):
    js = OWN + "kit.haze(W,H*2,'1,2,3');\nkit.godRays(W*5,50);\nkit.finish('neon');"
    code, out, _ = render(tmp_path, "badfx.html", scene(js))
    assert code == 0, out
    for msg in ("[KIT] haze: y1=400", "[KIT] godRays: x=2000", 'unknown style "neon"'):
        assert msg in out, out
    assert "(at badfx.html:" in out, out


def test_unknown_finish_option_and_non_string_colour(tmp_path):
    js = (
        OWN
        + "kit.haze(100,WL,ctx.createLinearGradient(0,0,0,1));kit.finish('cinematic',{intensity:1});"
    )
    code, out, _ = render(tmp_path, "opts.html", scene(js))
    assert code == 0, out
    assert "[KIT] haze: colour" in out and 'finish: unknown option "intensity"' in out, out


def test_unpainted_band_is_reported(tmp_path):
    js = "ctx.fillStyle='#335';ctx.fillRect(0,0,W,WL);"
    _, out, _ = render(tmp_path, "band.html", scene(js))
    assert "EMPTY_REGION" in out and "y=210" in out, out


def test_gap_between_layers_is_reported(tmp_path):
    js = (
        "ctx.fillStyle='#335';ctx.fillRect(0,0,W,150);ctx.fillStyle='#111';ctx.beginPath();"
        "ctx.moveTo(0,H);ctx.lineTo(0,150);ctx.lineTo(200,195);ctx.lineTo(400,150);ctx.lineTo(400,H);ctx.fill();"
    )
    _, out, _ = render(tmp_path, "gap.html", scene(js))
    assert "HOLES" in out, out


def test_empty_foreground_is_reported_and_framed_one_is_not(tmp_path):
    empty = OWN + "ctx.fillStyle='#120C24';ctx.fillRect(0,230,W,70);"  # flat band over the bottom
    _, out, _ = render(tmp_path, "fg_empty.html", scene(empty))
    assert "EMPTY_FOREGROUND" in out, out
    framed = empty + (
        "ctx.fillStyle='#E8E0F0';ctx.beginPath();ctx.moveTo(0,H);ctx.lineTo(0,245);"
        "ctx.quadraticCurveTo(90,230,170,270);ctx.lineTo(170,H);ctx.fill();"
        "for(let i=0;i<40;i++){ctx.fillStyle='rgba(255,255,255,'+(i%3)/4+')';"
        "ctx.fillRect(200+i*5,250+(i*7)%40,3,3);}"
    )
    _, out, _ = render(tmp_path, "fg_framed.html", scene(framed))
    assert "EMPTY_FOREGROUND" not in out, out


def test_hollow_light_icon_on_gradient_is_readable(tmp_path):
    svg = """<svg xmlns="http://www.w3.org/2000/svg" width="512" height="512" viewBox="0 0 512 512">
    <defs><linearGradient id="tile" x2="0.85" y2="1"><stop stop-color="#7451c7"/>
    <stop offset="1" stop-color="#39256f"/></linearGradient></defs>
    <rect width="512" height="512" rx="112" fill="url(#tile)"/>
    <path d="M132 330V248a124 124 0 0 1 248 0v82" fill="none" stroke="#fff4d8" stroke-width="52"/>
    </svg>"""
    code, out, _ = render(tmp_path, "hollow.svg", svg, 512, 512)
    assert code == 0
    assert "LOW_CONTRAST" not in out


def test_no_icon_lint_flag_for_non_icon_svg(tmp_path):
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 400" width="800" height="400">'
        '<rect width="800" height="400" fill="#0B1120"/>'
        '<rect x="40" y="40" width="120" height="60" rx="8" fill="#38BDF8"/></svg>'
    )
    src = tmp_path / "diag.svg"
    src.write_text(svg, encoding="utf-8")
    p = subprocess.run(
        [
            sys.executable,
            str(SCRIPTS / "render.py"),
            str(src),
            "--width",
            "800",
            "--height",
            "400",
            "--no-icon-lint",
        ],
        capture_output=True,
        text=True,
        timeout=120,
    )
    out = p.stdout + p.stderr
    assert p.returncode == 0 and "[LINT]" not in out, out


def test_render_diagram_skip_arrow_and_long_badge(tmp_path):
    import json

    spec = {
        "title": "Pipeline Flow",
        "subtitle": "Non-adjacent arrow routing test",
        "badge": "2x Retina · Auto-Routed Orthogonal Arrows",
        "columns": [
            {"step": "01", "tag": "INPUT", "title": "Prompt", "items": ["User Request"]},
            {"step": "02", "tag": "BUILD", "title": "Code", "items": ["HTML / SVG"]},
            {"step": "03", "tag": "CHECK", "title": "Critic", "items": ["Vision Score"]},
        ],
        "arrows": [
            {"from": 0, "to": 1, "label": "Gen"},
            {"from": 1, "to": 2, "label": "PNG"},
            {"from": 0, "to": 2, "label": "Request Spec", "color": "#FB923C"},
        ],
    }
    spec_path = tmp_path / "diag.json"
    spec_path.write_text(json.dumps(spec), encoding="utf-8")
    out_png = tmp_path / "diag.png"
    p = subprocess.run(
        [sys.executable, str(SCRIPTS / "render_diagram.py"), str(spec_path), str(out_png)],
        capture_output=True,
        text=True,
        timeout=120,
    )
    out = p.stdout + p.stderr
    assert p.returncode == 0 and "[LINT]" not in out, out
    assert out_png.exists()
    html_text = out_png.with_suffix(".html").read_text(encoding="utf-8")
    assert 'stroke-dasharray="5 3"' in html_text
    assert 'width="176"' not in html_text


def test_render_infographic_supports_short_hex_and_rgb_colors(tmp_path):
    import json

    spec = {
        "title": "Color Formats",
        "subtitle": "Short hex and rgb support",
        "cards": [
            {"badge": "HEX3", "title": "Short Hex", "color": "#38F", "items": ["Valid alpha"]},
            {
                "badge": "RGB",
                "title": "RGB String",
                "color": "rgb(52, 211, 153)",
                "items": ["Valid alpha"],
            },
        ],
    }
    spec_path = tmp_path / "info.json"
    spec_path.write_text(json.dumps(spec), encoding="utf-8")
    out_png = tmp_path / "info.png"
    p = subprocess.run(
        [sys.executable, str(SCRIPTS / "render_infographic.py"), str(spec_path), str(out_png)],
        capture_output=True,
        text=True,
        timeout=120,
    )
    out = p.stdout + p.stderr
    assert p.returncode == 0 and "[LINT]" not in out, out
    assert out_png.exists()
    html_text = out_png.with_suffix(".html").read_text(encoding="utf-8")
    assert "rgba(51,136,255,0.35)" in html_text
    assert "rgba(52,211,153,0.12)" in html_text
