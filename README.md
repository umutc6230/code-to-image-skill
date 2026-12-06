<div align="center">
  <img src="docs/screenshots/clay-icon.png" alt="code-to-image-skill logo" width="120" />
  <h1>code-to-image-skill</h1>
  <p><strong>Teach any LLM (vision or text-only) to create high-craft images purely by writing code, rendering at 2x Retina, and iterating through an automated lint + vision critic loop.</strong></p>

  <p>
    <a href="#visual-showcase">Showcase</a> ·
    <a href="#architecture">Architecture</a> ·
    <a href="#installation">Installation</a> ·
    <a href="#usage">Usage</a> ·
    <a href="#evaluation-harness">Evaluation</a>
  </p>

  <p>
    <img src="https://img.shields.io/badge/Python-3.11%2B-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.11+" />
    <img src="https://img.shields.io/badge/Playwright-2x%20Retina-2EAD33?style=for-the-badge&logo=playwright&logoColor=white" alt="Playwright" />
    <img src="https://img.shields.io/badge/Canvas%20%7C%20SVG%20%7C%20Three.js-Pure%20Code-F59E0B?style=for-the-badge" alt="Pure Code" />
    <img src="https://img.shields.io/badge/OpenRouter-Vision%20Critic-6366F1?style=for-the-badge" alt="OpenRouter Critic" />
    <img src="https://img.shields.io/badge/License-MIT-10B981?style=for-the-badge" alt="MIT License" />
  </p>
</div>

---

## Overview

`code-to-image-skill` is an agent skill that teaches LLMs to **create structured images by writing drawing code** instead of calling image-generation APIs or relying on prefabricated object libraries. The model plans the composition, writes HTML5 `<canvas>`, SVG, HTML/CSS, Three.js, matplotlib, Mermaid, or Graphviz code from scratch, renders it to 2x Retina PNG, checks automated `[LINT]` diagnostics, inspects the result (or queries an OpenRouter vision critic), and polishes until it passes an **8/10 quality gate**.

### Key Features

- **Zero Image APIs, Zero Prefabs:** Every mountain, reflection, icon glyph, chart, and lighting pass is drawn by the model's own code.
- **Works for Vision and Text-Only Models:** Vision-capable models inspect rendered PNGs directly; text-only coding models receive actionable `[LINT]` diagnostics, `[KIT]` line-numbered argument errors, and structured JSON critiques from `scripts/critic.py`.
- **Effects-Only Finishing Kit (`scripts/canvas_kit.js`):** Deterministic PRNG (`kit.rng()`, `kit.R()`), aerial perspective (`kit.haze()`), light shafts (`kit.godRays()`), and 4 one-line art styles (`flat`, `painted`, `cinematic`, `pixel`).
- **Automated Visual Lint (`scripts/render.py`):** Detects unpainted bands (`EMPTY_REGION`), layer gaps (`HOLES`), empty foregrounds (`EMPTY_FOREGROUND`), overflowing SVG labels (`OVERFLOW_CANVAS`), and icon composition/contrast issues (`CLIPPED`, `MOTIF_TOO_SMALL`, `OFF_CENTER`, `TRANSLUCENT_OVERLAP`, `LOW_CONTRAST`). Supports `--no-icon-lint` for non-icon SVGs.
- **Deterministic Diagram & Infographic Renderers:** Fast JSON-to-2x-PNG generators (`scripts/render_diagram.py`, `scripts/render_infographic.py`) with automatic column layout, orthogonal skip-arrow routing, and flexible color/alpha parsing.
- **Deterministic Animation Engine (`scripts/render_animation.py`):** Renders pure-code `window.renderFrame(t)` animations frame-by-frame to crisp GIF/MP4 (using `ffmpeg` palettegen/paletteuse when available, Pillow fallback) plus a chronological keyframe contact sheet (`*_sheet.png`) with automated `[LINT]` checks (`NO_RENDER_FRAME`, `STATIC_ANIMATION`, `LOOP_SEAM`) and `critic.py --kind animation`.
- **Position-Bias-Free Pairwise Critic (`scripts/critic.py`) & Eval Harness (`eval/harness.py`):** Evaluates models via OpenRouter with strict JSON schemas, 32px icon & localized issue crops, and swapped `AB`/`BA` pairwise comparisons.

---

## Visual Showcase

All examples below were rendered directly by this skill's own scripts (`render.py`, `render_diagram.py`, `render_infographic.py`, and `canvas_kit.js`):

<table>
  <tr>
    <td width="58%" align="center">
      <img src="docs/screenshots/cinematic-scene.png" alt="Canvas 2D Cinematic Scene" width="100%" /><br />
      <sub><strong>Canvas 2D + <code>canvas_kit.js</code>:</strong> Hand-coded alpine fjord dusk with <code>kit.haze()</code>, <code>kit.godRays()</code>, and <code>kit.finish('cinematic')</code></sub>
    </td>
    <td width="42%" align="center">
      <img src="docs/screenshots/clay-icon.png" alt="SVG Clay App Icon" width="76%" /><br />
      <sub><strong>Pure SVG Clay Icon:</strong> 2x Retina transparent-corner icon verified against <code>[LINT]</code> composition and contrast checks</sub>
    </td>
  </tr>
  <tr>
    <td align="center">
      <img src="docs/screenshots/workflow-diagram.png" alt="Architecture Diagram" width="100%" /><br />
      <sub><strong><code>render_diagram.py</code>:</strong> Deterministic JSON -> 2x Retina editorial architecture diagram with orthogonal return arrow</sub>
    </td>
    <td align="center">
      <img src="docs/screenshots/modes-infographic.png" alt="Modes Infographic" width="100%" /><br />
      <sub><strong><code>render_infographic.py</code>:</strong> Deterministic JSON -> 2x Retina comparison card</sub>
    </td>
  </tr>
  <tr>
    <td align="center">
      <img src="docs/screenshots/penguin-bicycle.gif" alt="Pure-Code Penguin Riding a Bicycle Animation" width="100%" /><br />
      <sub><strong><code>render_animation.py</code> (Pure Code GIF, 9/10 Critic):</strong> Seamless 3s 24fps loop with 2-bone IK pedaling legs, spinning spoked wheels, parallax snow hills, and waving scarf</sub>
    </td>
    <td align="center">
      <img src="docs/screenshots/penguin-bicycle-sheet.png" alt="Animation Contact Sheet" width="100%" /><br />
      <sub><strong>Auto-Generated Contact Sheet:</strong> 6 evenly spaced keyframes fed into <code>critic.py --kind animation</code> for closed-loop motion verification</sub>
    </td>
  </tr>
</table>

### Text-Only Chinese LLMs Benchmark (OpenRouter, Zero Native Vision)

All four models below are **strictly text-only** (`input_modalities: ["text"]`). They wrote raw HTML5 Canvas and SVG code from scratch with zero image APIs, guided only by automated `[LINT]` checks and `scripts/critic.py` (`google/gemini-3.6-flash`) JSON feedback over up to 3 rounds:

<p align="center">
  <img src="docs/screenshots/chinese-textonly-models-benchmark.png" alt="Text-Only Chinese LLMs Benchmark" width="100%" />
</p>

| Model (Text-Only) | Painted Scene (Canvas 2D) | Clay App Icon (Pure SVG) | Average | Total Cost |
|---|---|---|---|---|
| `z-ai/glm-5.3` | **7/10** (r1: 6 -> r3: 7) | **9/10** (r1) | **8.0/10** | $0.118 |
| `deepseek/deepseek-v4-pro` | **7/10** (r1: 6 -> r2: 7) | **9/10** (r1) | **8.0/10** | $0.122 |
| `minimax/minimax-m2.7` | **6/10** (r1: 4 -> r2: 6) | **7/10** (r1: 4 -> r3: 7) | **6.5/10** | $0.154 |
| `qwen/qwen3-coder-next` | **4/10** (r3) | **3/10** (r2) | **3.5/10** | $0.071 |

---

## Architecture

```mermaid
flowchart LR
    A[User Request] --> B[Plan Composition & Format]
    B --> C[Write Drawing Code<br/>Canvas / SVG / HTML / JSON]
    C --> D[scripts/render.py<br/>2x Retina + LINT + KIT Guards]
    D --> E{Any LINT or<br/>JS Error?}
    E -- Yes --> C
    E -- No --> F[Vision Inspect or<br/>scripts/critic.py]
    F --> G{Score >= 8/10<br/>Verdict: pass?}
    G -- No (max 3-4 rounds) --> C
    G -- Yes --> H[Deliver Best 2x PNG + Source]
```

---

## Project Structure

```text
code-to-image-skill/
├── SKILL.md                       # Skill instructions (frontmatter, format matrix, workflow, quality gate)
├── requirements.txt               # Python dependencies
├── scripts/
│   ├── render.py                  # SVG / HTML / Mermaid / Graphviz -> 2x PNG + automated [LINT]
│   ├── render_animation.py        # Deterministic window.renderFrame(t) -> GIF/MP4 + contact sheet + [LINT]
│   ├── canvas_kit.js              # Effects-only Canvas kit (haze, godRays, finish, PRNG, [KIT] guards)
│   ├── critic.py                  # OpenRouter vision critic + AB/BA pairwise comparison (JSON schema)
│   ├── render_diagram.py          # Deterministic JSON -> 2x Retina architecture diagram
│   └── render_infographic.py      # Deterministic JSON -> 2x Retina comparison / bento infographic
├── references/
│   ├── drawing-techniques.md      # From-scratch drawing techniques, composition rules (0b), Three.js
│   ├── animations.md              # Deterministic renderFrame(t), seamless loops, 2-bone IK & motion polish
│   ├── icon-styles.md             # Copy-paste SVG defs (flat, clay, glossy, glass, longShadow)
│   ├── icons.md                   # Icon silhouette, proportion, and 32px readability rules
│   ├── palettes.md                # Curated color palettes for scenes and icons
│   ├── diagrams.md                # Architecture/flow diagram spec and rules
│   ├── infographics.md            # Infographic and social card layout rules
│   ├── charts.md                  # Data chart rules (SVG/Canvas/matplotlib)
│   └── *.webp                     # Visual reference comparisons (materials, lighting, terrain)
├── eval/
│   └── harness.py                 # Benchmark any OpenRouter model (self-vision or critic-in-the-loop)
├── tests/
│   ├── test_render.py             # Renderer, [LINT], [KIT], diagram & infographic tests
│   ├── test_critic.py             # MockTransport OpenRouter critic & pairwise compare tests
│   └── test_visual_feedback.py    # 32px icon & localized issue crop feedback tests
└── docs/
    └── screenshots/               # Rendered showcase outputs
```

---

## Installation

```bash
git clone https://github.com/umutc6230/code-to-image-skill.git
cd code-to-image-skill
pip install -r requirements.txt
playwright install chromium
```

Optional CLI backends for `.mmd` and `.dot` files:
- **Mermaid:** `npm install -g @mermaid-js/mermaid-cli` (`mmdc`)
- **Graphviz:** install system `graphviz` (`dot`)

### Agent Integration

- **Claude Code / compatible skill agents:** copy or symlink this repository into `~/.claude/skills/code-to-image/`.
- **Other LLMs (GPT, Gemini, DeepSeek, Qwen, local models):** include `SKILL.md` in the system prompt and provide shell access to run `scripts/render.py` (and `scripts/critic.py` for text-only models).

---

## Usage

### Render Scenes, Icons, and Diagrams

```bash
# HTML5 Canvas scene (2x Retina + EMPTY_REGION / HOLES / EMPTY_FOREGROUND lints)
python scripts/render.py scene.html --width 800 --height 600 --no-full-page

# Pure SVG app icon (transparent corners + icon composition & contrast lints)
python scripts/render.py icon.svg --width 512 --height 512

# Non-icon SVG (disable icon-specific lints)
python scripts/render.py diagram.svg --width 1000 --height 600 --no-icon-lint

# Deterministic JSON -> 2x PNG diagram & infographic
python scripts/render_diagram.py spec.json diagram.png
python scripts/render_infographic.py spec.json card.png

# Deterministic pure-code animation -> GIF/MP4 + contact sheet
python scripts/render_animation.py penguin.html penguin.gif --width 640 --height 400 --fps 24 --duration 3.0
python scripts/critic.py penguin_sheet.png --request "penguin riding a bicycle" --code penguin.html --kind animation
```

### Vision Critic (OpenRouter)

Set `OPENROUTER_API_KEY` (and optionally `C2I_CRITIC_MODEL`, default `google/gemini-3.6-flash`):

```bash
# Single image critique with line-level fixes
python scripts/critic.py scene.png --request "alpine fjord at dusk" --code scene.html --kind scene

# Pairwise A/B comparison (runs AB + BA to cancel position bias)
python scripts/critic.py a.png --request "alpine fjord at dusk" --compare b.png --kind scene
```

### Evaluation Harness

Benchmark any OpenRouter model (text-only or multimodal):

```bash
# Text-only coding model evaluated via critic.py feedback loop
python eval/harness.py --model deepseek/deepseek-v3.2 --out eval/runs/deepseek --tasks painted,clay --rounds 3

# Vision-capable model inspecting its own renders
python eval/harness.py --model qwen/qwen3.8-27b --self-vision --out eval/runs/qwen --tasks painted,clay --rounds 3
```

### Run Tests & Linter

```bash
python -m pytest tests -q
ruff format --line-length 100 scripts tests && ruff check scripts tests
```

---

## Security & Privacy

- `scripts/critic.py` masks API keys in all error/network messages and enforces OpenRouter `data_collection: "deny"`.
- No secrets are stored in the repository; credentials are read exclusively from environment variables (`OPENROUTER_API_KEY`).
- See [SECURITY.md](SECURITY.md) for vulnerability reporting.

## Limits

Strong at structured illustrations, app icons, logos, architecture diagrams, infographics, UI mockups, and data charts. Not intended for photorealistic portraits or complex organic photography.

## License

MIT - see [LICENSE](LICENSE).

---

**Product Owner:** Umut Çelik  
[X (Twitter)](https://x.com/umutc6230) | [GitHub](https://github.com/umutc6230)
