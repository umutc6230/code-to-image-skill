# Infographics, Posters & Social Cards (`references/infographics.md`)

**Preferred (Zero-Truncation, Best for Small/Medium LLMs):** Write a compact JSON spec (15-20 lines) and run `scripts/render_infographic.py spec.json out.png`. It produces crisp 2x Retina dark-theme comparison/bento cards with zero token truncation.

**Fallback (Custom HTML + CSS Grid / Flexbox):**

## Supported Layouts
- **Comparison (A vs B):** 2-column split with accent header badges and aligned feature rows.
- **Timeline / Process:** Horizontal or vertical numbered steps (`01 -> 02 -> 03 -> 04`) connected by a gradient line.
- **Bento Grid / KPI Summary:** Asymmetric 3-5 glassmorphism cards (`backdrop-filter`, subtle 1px border, bold hero metric + muted label).
- **Editorial Poster:** Strong typographic hierarchy (kicker -> bold 48-64px title -> accent bar -> subtitle -> footer strip).

## Rules
- Always maintain generous whitespace (24-40px padding) and WCAG AA+ contrast.
- Never cram more than 40-60 words into a single card; use visual hierarchy and icons.
