---
name: code-to-image
description: Create high-craft structured images purely by writing code (HTML+Canvas with canvas_kit.js, SVG, HTML/CSS, Three.js, matplotlib), rendering at 2x Retina, then checking them with automatic [LINT] checks and an optional OpenRouter vision critic (critic.py) against an 8/10 quality gate. Designed so text-only / low-tier models can generate crisp visuals without any image-generation API.
---

# Code-to-Image (Pure Code)

You do not call an image-generation API. You write high-craft code that describes the image, render it at 2x Retina, get feedback (lint + vision critic), and polish until it looks editorial-grade (never clip-art).

## 1. Pick the format by subject

| Subject | Format & Module |
|---|---|
| Rich illustration, landscape, atmospheric scene, generative art | **HTML + `<canvas>` + `scripts/canvas_kit.js`** (30-50 lines, zero clip-art artifacts) |
| Architecture, flowchart, sequence, system diagram | **HTML + inline SVG** -> follow `references/diagrams.md` |
| Infographic, timeline, comparison, poster, social card | **HTML + CSS Grid/Flexbox** -> follow `references/infographics.md` |
| Data chart, KPI dashboard, benchmark plot | **HTML + SVG/Canvas** or **matplotlib** -> follow `references/charts.md` |
| Crisp icon, logo, badge, app mark | **Pure SVG** + `scripts/icons.py` + `references/palettes.md` -> follow `references/icons.md` |
| 3D scene | Three.js |
| Pixel manipulation of an existing image | Python PIL / OpenCV |

## 2. Canvas scenes: `scripts/canvas_kit.js`

Include `<script src="file:///<skill-dir>/scripts/canvas_kit.js"></script>` and create `const kit = createCanvasKit(ctx, W, H, seed, WL);`

**Pick a palette by name instead of inventing colours:** `const p = kit.preset(name, WL, {sunX})` draws sky + horizon glow + stars + sun/moon and returns the palette (`p.far, p.mid, p.near, p.water[0..1], p.light, p.accent, p.cloud, p.snow, p.glow`). Names: `night`, `dusk`, `goldenHour`, `day`, `forestMist`, `desert`, `snow`. `kit.palette(name)` returns the colours without drawing.

Elements (draw back to front):
- Sky/light: `kit.preset(...)` or `kit.skyGradient(stops, WL)`, `kit.stars(n, maxY)`, `kit.crescentMoon(cx, cy, r)`, `kit.sun(cx, cy, r, col)`, `kit.softCloud(cx, cy, rx, ry, rgba)`, `kit.birds(n, x1, x2, y1, y2)`, `kit.snowfall(n)`
- Land: `kit.mountains(x1, x2, baseY, peaks, minH, maxH, col, snowCol)` (jagged ridges + snow caps), `kit.hills([[x,y],...], col, WL)` (smooth), `kit.dunes(baseY, layers, topCol, botCol)` (desert, no water needed)
- Landmarks (sit on ground): `kit.tower(cx, baseY, w, h)`, `kit.cabin(cx, baseY, w, h)`, `kit.citySkyline(x1, x2, baseY, n, minH, maxH, col)`, `kit.pineForest(x1, x2, baseY, n, col)`, `kit.suspensionBridge(x1, x2, deckY, WL)`
- Water: `kit.water(WL, top, bottom, glowX, glowCol)`, `kit.reflectionColumn(cx, WL, w, h, light)`, `kit.waterReflections(WL, n, [light])`, `kit.mistBand(WL, n)`, `kit.boat(x, y>=WL, scale, accent)`
- UI: `kit.glowRect(x, y, w, h, col, blur)`, `kit.glassCard(x, y, w, h, r)`

**Start from this complete, correct template** (copy it, then change palette/positions/elements):

```html
<!doctype html><html><head><meta charset="utf-8">
<style>html,body{margin:0;background:#1B1740}canvas{display:block}</style></head>
<body><canvas id="c" width="800" height="600"></canvas>
<script src="file:///<skill-dir>/scripts/canvas_kit.js"></script>
<script>
const ctx = document.getElementById('c').getContext('2d');
const W = 800, H = 600, WL = 400;                 // WL = waterline Y (always < H)
const kit = createCanvasKit(ctx, W, H, 7, WL);
const p = kit.preset('dusk', WL, { sunX: 300 });  // sky, glow, stars, sun
kit.softCloud(180, 120, 200, 26, p.cloud);
kit.mountains(-40, 840, WL, 5, 110, 220, p.far, p.snow);
kit.hills([[470, WL], [560, 336], [640, 316], [730, 334], [800, 352]], p.near, WL);
kit.tower(640, 320, 26, 64);                      // baseY = hill Y at x=640
kit.pineForest(0, 430, WL, 46, p.near);
kit.cabin(150, WL, 54, 34);
kit.water(WL, p.water[0], p.water[1], 300, p.glow);
kit.reflectionColumn(300, WL, 90, 170, p.light);  // sun reflection
kit.reflectionColumn(640, WL, 16, 70, p.light);   // tower light reflection
kit.waterReflections(WL, 60, [p.light]);
kit.mistBand(WL, 6);
kit.boat(430, WL + 70, 0.4, p.accent);            // small boat: scale 0.3-0.5
</script></body></html>
```

**Coordinate rules (most common small-model bug):**
- Declare `W, H, WL` once and reuse `WL` everywhere. Every `wl`/`baseY`/`deckY` is a **Y coordinate** (`0 < y < H`) - never pass `W` or `H` as a waterline.
- Bridge deck clearly above water: `deckY ~ WL - 40`. Landmarks on a hill: draw the hill first, use the hill's Y at that X as `baseY`.
- Every light source (sun, moon, lit tower, city) gets a `reflectionColumn` under it on the water.
- Scale = story: a "small boat" uses `boat(..., 0.3-0.5)`, a ferry `0.8-1.2`.
- Colours may be `#hex`, `rgba(...)` or `"r,g,b"`.
- Set `html,body{margin:0;background:<sky top colour>}`.

## 3. Craft standards (Anti-Clip-Art Rules)

- **Grounding:** Every tower, building, hill, and bridge pier MUST anchor down to the ground / `y >= WL`.
- **Depth order:** Sky -> Stars/Sun/Moon -> Clouds -> Far mountains -> Hills/Town -> Landmarks -> Water -> Reflections -> Mist -> Foreground.
- **Atmospheric perspective:** far layers lighter/hazier (`p.far`), near layers darker (`p.near`).
- **No flat fills:** multi-stop gradients and glow for all light sources.
- See `references/procedural-recipes.md` for extra recipes.

## 4. Render to PNG (Mandatory, 2x Retina + automatic checks)

**ALWAYS** render to `.png` before replying. Never stop at raw `.html`/`.svg`.

```bash
python <skill-dir>/scripts/render.py scene.html --width 800 --height 600 --no-full-page
python <skill-dir>/scripts/render.py icon.svg --width 512 --height 512
```

`render.py` renders at 2x with Edge/Chrome, aborts on JS errors, keeps SVG icon backgrounds transparent, and prints `[LINT]` lines:
- `[KIT] fn: ... (at scene.html:42)` - bad kit argument (call skipped) or floating object / low deck / mismatched waterline, with the source line.
- `EMPTY_REGION` / `HOLES` - parts of the canvas never painted (wrong Y values, gaps between layers).
- `CLIPPED` / `MOTIF_TOO_SMALL` / `OFF_CENTER` / `TRANSLUCENT_OVERLAP` / `LOW_CONTRAST` - icon composition problems; they print the exact `translate(...)` / scale factor to apply.
- `OVERFLOW_CANVAS` - SVG text runs past the viewBox.

**Any `[LINT]` line or JS error means the image is NOT done.**

## 5. Critique and polish (Quality Gate: >= 8/10, max 3 rounds)

Once a render prints no `[LINT]`, get a visual verdict:
- **Text-only model (no vision):** run the vision critic (needs `OPENROUTER_API_KEY`; default `google/gemini-3.6-flash`, ~$0.006 per image; `--model google/gemini-3.1-flash-lite` is ~5x cheaper but more lenient):
  ```bash
  python <skill-dir>/scripts/critic.py scene.png --request "<the user's request>" --code scene.html --kind scene
  ```
  It returns JSON `{score, verdict, missing, issues:[{severity, problem, fix, line}]}`. Done when `verdict` is `pass`.
- **Vision-capable model:** open the PNG yourself and judge depth, lighting, grounding, composition, missing elements; you may also run the critic for a second opinion.

**Fix rounds are surgical:** change only the lines named by `[LINT]`/`[KIT]`/critic `line`, plus what those fixes require. Keep every other line byte-identical - rewriting the whole file re-introduces old bugs. Re-render and re-check after each round. Do not claim a score you did not see or get from the critic.

## 6. Deliver (Complete Package)

- Deliver the final `.png` path plus the source (`.html`/`.svg`/`.py`) and the final critic score if one was run.
