# Data Charts & KPI Dashboards (`references/charts.md`)

Use **HTML + inline SVG / Canvas** (for crisp dark/light editorial charts) or **Python `matplotlib`** (for dense statistical plots, `dpi=200`).

## Rules
- Remove chartjunk: no heavy box borders, use subtle horizontal gridlines (`rgba(255,255,255,0.08)`), direct value labels on bars/points.
- Highlight the key takeaway with 1 bright accent color (`#38BDF8` or `#FB923C`) and keep secondary series muted (`#475569`).
- Always include: clear title, subtitle with unit/timeframe, and clean axis labels that never overlap.
