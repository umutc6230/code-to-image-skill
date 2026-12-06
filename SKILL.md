---
name: code-to-image
description: Create high-craft images purely by writing your own drawing code (HTML Canvas, SVG, HTML/CSS, Three.js, matplotlib) - no ready-made objects, no image-generation API. Plan the composition, draw every element yourself using the techniques in references/, render at 2x Retina with automatic [LINT] checks, look at the result (or get a vision critic's verdict with critic.py) and polish to an 8/10 quality gate. Works for vision and text-only models.
---

# Code-to-Image (everything drawn by your own code)

You do not call an image API and there is no library of finished objects. Every mountain, tree, boat, building and icon glyph is drawn by code YOU write. The skill gives you techniques, a renderer with automatic checks, optional finishing effects, and a critique loop.

## 1. Pick the format by subject

| Subject | Format | Read |
|---|---|---|
| Illustration, landscape, atmospheric scene | HTML + `<canvas>` (2D) | `references/drawing-techniques.md`, `references/palettes.md` |
| App icon, logo, badge | Pure SVG | `references/icons.md`, `references/icon-styles.md`, `references/palettes.md` |
| Architecture / flow diagram | JSON -> `scripts/render_diagram.py` (preferred) or HTML + inline SVG | `references/diagrams.md` |
| Infographic, poster, social card | JSON -> `scripts/render_infographic.py` (preferred) or HTML + CSS Grid/Flexbox | `references/infographics.md` |
| Data chart | SVG/Canvas or matplotlib | `references/charts.md` |
| 3D object / product / dramatic lighting | Three.js (your own geometry) | `references/drawing-techniques.md` section 10 |
| Animated loop / character / motion graphic | HTML + `<canvas>` (`window.renderFrame(t)`) -> `scripts/render_animation.py` | `references/animations.md` |

## 2. Workflow

1. **Plan** (comment block at the top of the file): canvas size, horizon/waterline `WL`, light direction, layers back -> front with their Y ranges, focal point, object scales, and the composition checklist. Follow `drawing-techniques.md` sections 0 and **0b (composition rules - framed foreground, no straight horizontal lines, varied peaks, objects in staggered clusters, light between peaks)**.
2. **Variants (recommended, especially for small/medium models):** results vary a lot from attempt to attempt, so make 2-3 complete versions with clearly different compositions and keep the best one, judged pairwise (`python critic.py a.png --request "..." --compare b.png`), then polish only the winner. Measured: +0.5 to +1 point on average. (A flat-shape blockout stage before detail was also tested and did not help - the errors happen while drawing detail - so it is optional.)
3. **Draw** every element yourself, back to front, with the techniques in `references/drawing-techniques.md` (jagged ridges, mirrored reflections, 3-pass foliage, contact shadows, glows...). Keep a `groundAt(x)` for each ground layer and stand objects on it.
4. **Style** (optional, last lines) with the effects-only kit `scripts/canvas_kit.js`:
   ```html
   <script src="file:///<skill-dir>/scripts/canvas_kit.js"></script>
   <script>
   const kit = createCanvasKit(ctx, W, H, 7);   // kit.rng() / kit.R(a,b): seeded random
   // ... your own drawing code ...
   kit.haze(250, WL, '255,214,170', 0.3);         // between far and near layers
   kit.godRays(sunX, sunY, 8, '255,226,170');     // light shafts
   kit.finish('cinematic');                       // flat | painted | cinematic | pixel
   </script>
   ```
5. **Render** (always, never stop at raw code):
   ```bash
   python <skill-dir>/scripts/render.py scene.html --width 800 --height 600 --no-full-page
   python <skill-dir>/scripts/render.py icon.svg --width 512 --height 512
   python <skill-dir>/scripts/render.py diagram.svg --width 1000 --height 600 --no-icon-lint
   python <skill-dir>/scripts/render_animation.py anim.html anim.gif --width 640 --height 400 --fps 24 --duration 3.0
   ```
6. **Check and polish** (section 4) until the quality gate passes, max 3-4 rounds.

## 3. Art style: map the user's words

| User says | Canvas scene (last line) | SVG icon (`references/icon-styles.md`) |
|---|---|---|
| flat, vector, minimal, clean | `kit.finish('flat')` | `flat` |
| painted, painting, oil, gouache, watercolour, artistic | `kit.finish('painted')` | `clay` |
| cinematic, realistic, dramatic, movie, glowing, epic | `kit.finish('cinematic')` (`{letterbox:true}` for film look) | `glossy` or `glass` |
| pixel, retro, 8-bit, 16-bit, game | `kit.finish('pixel', {size: 5})` | `longShadow` |

No style given: scenes `cinematic`, icons `clay`. The finish only changes the look; the quality of the drawing underneath is still yours.

## 4. Check and polish (Quality Gate >= 8/10)

`render.py` renders at 2x, aborts on JS errors and prints `[LINT]` lines: `EMPTY_REGION` / `HOLES` (unpainted canvas, gaps between layers), `CLIPPED` / `MOTIF_TOO_SMALL` / `OFF_CENTER` / `TRANSLUCENT_OVERLAP` / `LOW_CONTRAST` (icons, with the exact `translate(...)`/scale to apply), `OVERFLOW_CANVAS`, `EMPTY_FOREGROUND` (scene with an empty bottom band), and `[KIT] ...` for bad effect arguments (with your line number). **Any `[LINT]` or JS error = not done.**

Then judge the picture:
- **You can see images:** open the PNG and compare it with the request and the self-check list in `drawing-techniques.md` section 12 (grounding, reflections, light direction, depth, crude shapes, missing elements). Be as harsh as an art director.
- **Text-only, or for a second opinion:** run the vision critic (needs `OPENROUTER_API_KEY`; default `google/gemini-3.6-flash`, ~$0.006 per image):
  ```bash
  python <skill-dir>/scripts/critic.py scene.png --request "<the user's request>" --code scene.html --kind scene
  python <skill-dir>/scripts/critic.py anim_sheet.png --request "<the user's request>" --code anim.html --kind animation
  ```
  It returns `{score, verdict, missing, issues:[{severity, problem, fix, line}]}`; done when `verdict` is `pass`.

**Fix rounds are surgical:** change only the lines that cause the problems, keep everything else identical. **Keep your best version:** if a round scores lower or breaks the render, throw that change away, go back to the best version and try a different, smaller fix. Never claim a score you did not see or get from the critic.

For clay, brushed metal and glass, use the material comparison in references/icon-styles.md. For terrain or water use the directional fields in references/drawing-techniques.md; for product perspective use its Three.js lighting example. In self-vision evaluations allow at least two rounds, inspect the supplied full image, the actual 32 px icon and any localized issue crop, and retain the best clean render.

## 5. Deliver
The final `.png` path, the source file, and the final score (yours or the critic's).
