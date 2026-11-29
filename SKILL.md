---
name: code-to-image
description: Create high-craft structured images purely by writing code (HTML+Canvas with canvas_kit.js, SVG, HTML/CSS, Three.js, matplotlib), rendering at 2x Retina, and visually inspecting with an 8/10 aesthetic quality gate. Designed so text-only / low-tier models can generate crisp visuals without any external image-generation API.
---

# Code-to-Image (Pure Code)

You do not call an image-generation API. You write high-craft code that describes the image, render it at 2x Retina, inspect it visually, and polish until it looks editorial-grade (never clip-art).

## 1. Pick the format by subject

| Subject | Format & Module |
|---|---|
| Rich illustration, landscape, atmospheric scene, generative art | **HTML + `<canvas>` + `scripts/canvas_kit.js`** (30-50 lines, zero clip-art artifacts) |
| Architecture, flowchart, sequence, system diagram | **HTML + inline SVG** -> follow `references/diagrams.md` |
| Infographic, timeline, comparison, poster, social card | **HTML + CSS Grid/Flexbox** -> follow `references/infographics.md` |
| Data chart, KPI dashboard, benchmark plot | **HTML + SVG/Canvas** or **matplotlib** -> follow `references/charts.md` |
| Crisp icon, logo, badge, app mark | **Pure SVG (`<defs>`)** -> follow `references/icons.md` |
| 3D scene | Three.js |
| Pixel manipulation of an existing image | Python PIL / OpenCV |

## 2. Use `scripts/canvas_kit.js` for Canvas scenes

To prevent common LLM drawing mistakes (black moon disks, floating bridge piers, hard circle clouds, `max_tokens` truncation), include `<script src="file:///.../scripts/canvas_kit.js"></script>` (or copy its needed helpers inline) and call:
- `const kit = createCanvasKit(ctx, W, H, seed);`
- `kit.skyGradient([[0,'#090D1F'], ...], WL)`
- `kit.stars(120, WL * 0.75)`
- `kit.crescentMoon(cx, cy, r)` (uses offscreen `destination-out` — zero dark disk artifact)
- `kit.softCloud(cx, cy, rx, ry, rgba)` (soft feathered clouds, never hard circles)
- `kit.hills([[x,y], ...], fill, WL)` (anchored to `WL` so nothing floats)
- `kit.water(WL, topCol, botCol, glowX, glowCol)` + `kit.waterReflections(WL, 150)` + `kit.reflectionColumn(cx, WL, w, h, rgb)`
- `kit.mistBand(WL, 6)` + `kit.glowRect(x, y, w, h, col, blur)`
- `kit.suspensionBridge(x1, x2, deckY, WL)` (anchored double-tower suspension bridge with catenary cables & lights)
- `kit.citySkyline(x1, x2, baseY, count, minH, maxH, col)` (varied buildings + lit windows)
- `kit.tower(cx, baseY, w, h)` (3D shaded stone tower with balcony, glowing arched windows, conical roof & spire)
- `kit.boat(x, WL, scale, accentCol)` (illuminated ferry/boat sitting naturally on `WL` with wake)
- `kit.pineForest(x1, x2, baseY, count, col)` + `kit.glassCard(x, y, w, h, r)`

**Start from this complete, correct template** (copy it, then change positions/colours/elements):

```html
<!doctype html><html><head><meta charset="utf-8">
<style>html,body{margin:0;background:#090D1F}canvas{display:block}</style></head>
<body><canvas id="c" width="800" height="600"></canvas>
<script src="file:///<skill-dir>/scripts/canvas_kit.js"></script>
<script>
const ctx = document.getElementById('c').getContext('2d');
const W = 800, H = 600, WL = 420;                 // WL = waterline Y (always < H)
const kit = createCanvasKit(ctx, W, H, 7, WL);
kit.skyGradient([[0,'#090D1F'],[0.6,'#2A2350'],[1,'#B45C6A']], WL);
kit.stars(120, WL * 0.6);
kit.crescentMoon(620, 110, 28);
kit.softCloud(220, 150, 220, 30, 'rgba(255,190,160,0.14)');
kit.hills([[0,300],[120,285],[260,330],[360,WL]], '#0D0F22', WL);  // [x, y] pairs
kit.tower(110, 294, 30, 80);                      // baseY = hill Y at x=110
kit.suspensionBridge(300, 820, WL - 42, WL);     // deck 42px above water
kit.water(WL, '#1B1A3A', '#05070F', 560, 'rgba(251,146,60,0.28)');
kit.reflectionColumn(110, WL, 22, 110, '251,191,36');
kit.waterReflections(WL, 80);
kit.mistBand(WL, 6);
kit.boat(480, WL + 70, 1, '#F97316');             // boat y >= WL
</script></body></html>
```

**Coordinate rules (most common small-model bug):**
- Declare `const W = 800, H = 600, WL = Math.round(H * 0.7);` once and reuse `WL` everywhere. Every `wl`/`baseY`/`deckY` argument is a **Y coordinate** (`0 < y < H`) - never pass `W` or `H` as a waterline.
- Bridge deck sits clearly above water: `deckY ~ WL - 40`. Landmarks on a hill: draw `kit.hills(...)` first, then use the hill's Y at that X as `baseY`.
- Colours may be `#hex`, `rgba(...)` or `"r,g,b"` strings; the kit accepts all three.
- Set `html,body{margin:0;background:<sky top colour>}` so no white page shows around the canvas.
- The kit **skips** a call with impossible arguments and logs `[KIT] ...` for it (also for floating objects / mismatched waterlines); `render.py` prints every one of them in a single render, so fix them all at once.

## 3. Craft standards (Anti-Clip-Art Rules)

- **Grounding:** Every tower, building, hill, and bridge pier MUST anchor down to `y >= WL` (never float in mid-air).
- **Depth order:** Sky -> Stars/Moon -> Soft Clouds -> Far Horizon/Bridge -> Hills/Town -> Landmarks -> Water -> Reflections -> Mist -> Foreground.
- **No flat fills:** Use multi-stop gradients and `shadowBlur` / radial glow for all light sources.
- See `references/procedural-recipes.md` for extra recipes.

## 4. Render to PNG Automatically (Mandatory, 2x Retina + JS Error Guard)

**ALWAYS** convert the generated code to `.png` automatically before replying. NEVER stop at raw `.html`/`.svg` and NEVER ask the user "should I convert this to PNG?".

```bash
python <skill-dir>/scripts/render.py scene.html --width 800 --height 600 --no-full-page
python <skill-dir>/scripts/render.py icon.svg --width 800 --height 600
```

`render.py` automatically uses Edge/Chrome fallback, renders at `2x` Retina, aborts if any JS `pageerror` occurs, keeps SVG icon backgrounds transparent, and prints `[LINT]` lines for problems it can detect from code:
- `[KIT] ...` - canvas_kit warnings (floating tower/skyline, deck too low, mismatched waterline).
- `EMPTY_REGION` - part of the canvas was never painted (e.g. water drawn below the canvas).
- `MOTIF_TOO_SMALL` / `OFF_CENTER` / `TRANSLUCENT_OVERLAP` - icon composition problems (`.svg` inputs).
- `OVERFLOW_CANVAS` - SVG text runs past the viewBox.

**Any `[LINT]` line or JS error means the image is NOT done:** fix the code and re-render.

## 5. Inspect and polish (Quality Gate: >= 8/10, max 3 rounds)

**No vision input?** (text-only model) The `[LINT]` / `[KIT]` lines are your eyes. Iterate until the render prints none, then re-read your code against the coordinate rules in section 2 and the craft rules in section 3 before delivering. Do not claim a visual score you could not see.

With vision, open the rendered PNG and check:
- Technical: clipping, floating objects, black mask artifacts, JS errors, text overflow.
- Aesthetic: depth, lighting, glow, reflections, silhouette richness.
- If below 8/10 or any artifact exists, fix in code and re-render to `.png`.

## 6. Deliver (Complete Package)

- Always deliver the final rendered `.png` path (plus the source `.html`/`.svg`/`.py`) in one complete step without asking follow-up conversion questions.
