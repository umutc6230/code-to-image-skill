"""render.py + canvas_kit.js guard'lari: kotu cizimler [LINT]/hata vermeli, iyiler temiz gecmeli.

Calistir: python -m pytest tests -q   (playwright + Edge/Chrome gerekir)
"""

import subprocess
import sys
from pathlib import Path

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


GOOD_SCENE = (
    "kit.skyGradient([[0,'#000'],[1,'#335']],WL);"
    "kit.hills([[0,150],[120,140],[200,WL]],'#111',WL);"
    "kit.tower(60,150,20,50);"
    "kit.suspensionBridge(180,400,WL-40,WL);"
    "kit.water(WL,'#123','#000');"
    "kit.reflectionColumn(60,WL,20,60,'rgba(250,200,50,0.4)');"
    "kit.boat(260,WL+30,0.6);"
)


def test_good_scene_is_clean(tmp_path):
    code, out, png = render(tmp_path, "good.html", scene(GOOD_SCENE))
    assert code == 0, out
    assert "[LINT]" not in out, out
    assert png.exists()


def test_every_bad_call_is_reported_in_one_render(tmp_path):
    js = (
        "kit.skyGradient([[0,'#000'],[1,'#335']],WL);"
        "kit.water(W,'#123','#000');"
        "kit.waterReflections(W,40);"
        "kit.mistBand(H,3);"
        "kit.water(WL,'#123','#000',200,'100,150,200');"  # triplet colour is accepted
    )
    code, out, _ = render(tmp_path, "w.html", scene(js))
    assert code == 0, out
    for fn in ("[KIT] water: wl=400", "[KIT] waterReflections: wl=400", "[KIT] mistBand: wl=300"):
        assert fn in out, out
    assert "EMPTY_REGION" not in out, out  # the valid water() call still painted


def test_unpainted_band_is_reported(tmp_path):
    code, out, _ = render(tmp_path, "e.html", scene("kit.skyGradient([[0,'#000'],[1,'#335']],WL);"))
    assert code == 0
    assert "EMPTY_REGION" in out and "y=210" in out


def test_floating_tower_and_low_deck_warn(tmp_path):
    js = (
        "kit.skyGradient([[0,'#000'],[1,'#335']],H);"
        "kit.hills([[0,160],[200,170],[400,170]],'#111',H);"
        "kit.tower(100,120,20,40);"
        "kit.suspensionBridge(150,390,WL-10,WL);"
    )
    _, out, _ = render(tmp_path, "f.html", scene(js))
    assert "[KIT] tower: base y=120 floats" in out
    assert "[KIT] suspensionBridge: deck is only 10px" in out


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


def test_kit_messages_point_at_the_calling_line(tmp_path):
    js = "kit.skyGradient([[0,'#000'],[1,'#335']],WL);\nkit.water(W,'#123','#000');"
    _, out, _ = render(tmp_path, "line.html", scene(js))
    assert "[KIT] water: wl=400" in out and "(at line.html:" in out, out


def test_palette_preset_and_new_elements_render_clean(tmp_path):
    js = (
        "const p=kit.preset('dusk',WL);"
        "kit.mountains(-20,420,WL,3,60,120,p.far,p.snow);"
        "kit.cabin(300,WL,40,26);"
        "kit.water(WL,p.water[0],p.water[1]);"
        "kit.birds(4);kit.dunes(WL+20,2);"
    )
    code, out, _ = render(tmp_path, "preset.html", scene(js))
    assert code == 0 and "[LINT]" not in out, out


def test_unknown_palette_lists_valid_names(tmp_path):
    _, out, _ = render(tmp_path, "pal.html", scene("kit.preset('neon',WL);"))
    assert 'unknown palette "neon"' in out and "dusk" in out, out


def test_gap_between_layers_is_reported(tmp_path):
    js = (
        "kit.skyGradient([[0,'#000'],[1,'#335']],150);"
        "kit.hills([[0,150],[200,195],[400,150]],'#111',H);"
    )
    _, out, _ = render(tmp_path, "gap.html", scene(js))
    assert "HOLES" in out, out


def test_clipped_icon_and_actionable_offsets(tmp_path):
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512">'
        '<rect width="512" height="512" rx="112" fill="#2563EB"/>'
        '<rect x="300" y="300" width="260" height="260" fill="#FFFFFF"/></svg>'
    )
    _, out, _ = render(tmp_path, "clip.svg", svg, 512, 512)
    assert "CLIPPED" in out and "translate(-174 -174)" in out, out
