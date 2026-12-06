# Changelog

All notable changes to this project are documented in this file.

## [Unreleased]

### Added
- Deterministic pure-code animation engine (`scripts/render_animation.py`) supporting `window.renderFrame(t)` -> GIF/MP4 (ffmpeg palettegen/paletteuse with Pillow fallback), automatic keyframe contact sheets (`*_sheet.png`), and animation `[LINT]` checks (`NO_RENDER_FRAME`, `STATIC_ANIMATION`, `LOOP_SEAM`).
- Animation vision critic rubric (`scripts/critic.py --kind animation`), authoring guide (`references/animations.md` with 2-bone IK and seamless loop math), unit tests (`tests/test_animation.py`), and pure-code Penguin Riding a Bicycle showcase (`docs/screenshots/penguin-bicycle.gif`).
- `--no-icon-lint` CLI flag in `scripts/render.py` for rendering non-icon SVGs without false-positive icon composition/contrast lints.
- Automatic orthogonal routing above columns for non-adjacent and reverse arrows in `scripts/render_diagram.py`, plus dynamic width sizing for the top-right badge pill.
- Flexible color/alpha parsing (`#RGB`, `#RRGGBB`, `rgb(...)`) in `scripts/render_infographic.py`.
- `requirements.txt`, `CONTRIBUTING.md`, `SECURITY.md`, `CHANGELOG.md`, and rendered visual showcase assets under `docs/screenshots/`.
- Unit tests covering `--no-icon-lint`, skip-column diagram arrows, dynamic badge sizing, and short-hex/rgb infographic colors.

### Changed
- Aligned `SKILL.md` format table with `references/diagrams.md` and `references/infographics.md` to highlight `render_diagram.py` and `render_infographic.py`.
- Upgraded `README.md` with badges, visual showcase gallery, Mermaid workflow diagram, full project structure, and OpenRouter evaluation instructions.

## [0.1.0] - 2026-11-29

### Added
- Initial public release of `code-to-image-skill` with `SKILL.md`, `scripts/render.py`, `scripts/canvas_kit.js`, `scripts/critic.py`, `scripts/render_diagram.py`, `scripts/render_infographic.py`, `references/`, `eval/harness.py`, and `tests/`.
