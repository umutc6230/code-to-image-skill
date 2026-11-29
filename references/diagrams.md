# Architecture & Flow Diagrams (`references/diagrams.md`)

**Preferred (Zero-Overflow, Best for Small/Medium LLMs):** Write a compact JSON spec (15-25 lines) and run `scripts/render_diagram.py spec.json out.png`. It mathematically computes all column widths, auto-fits font sizes, routes clean orthogonal arrows, and renders at 2x Retina PNG with zero clipping.

Example JSON:
```json
{
  "title": "System Architecture",
  "subtitle": "Key benefit summary",
  "columns": [
    {"step": "01", "tag": "CLIENTS", "title": "Apps", "color": "#38BDF8", "items": ["Web", "CLI"]}
  ],
  "arrows": [{"from": 0, "to": 1, "label": "POST", "color": "#38BDF8"}],
  "return_arrow": {"from": 2, "to": 3, "label": "Auto-Stop", "color": "#F87171"}
}
```

**Fallback (Custom HTML + inline SVG):**

## Rules
- **Cognitive load:** Limit to 5-9 main nodes per diagram. Group related items inside subtle rounded containers (`rx="14"`, dashed or low-opacity border).
- **Explicit grid:** Compute node coordinates on a clean grid (e.g., 1200x700 viewBox, 40px outer padding, 48-64px gaps between columns).
- **Connectors:** Use smooth orthogonal or cubic Bezier `<path>` arrows with `<marker id="arrow">`. Never let arrows cross text labels.
- **Color coding:** Assign 1 semantic accent per layer (e.g., Client `#38BDF8`, Proxy/Gateway `#A78BFA`, Compute/GPU `#FB923C`, Storage/State `#34D399`) on a dark `#0B1120` or clean `#F8FAFC` canvas.
- **Typography:** Real `<text>` with `<tspan>` for multi-line labels, minimum 13px body, 16px node title, 24px diagram header.
- **Stay compact (< 1200 tokens):** Do NOT define elaborate `<symbol>` icon libraries inside `<defs>`. Use clean colored accent bars, dots, and rounded rects so even smaller models finish the entire diagram in one pass without truncating.
