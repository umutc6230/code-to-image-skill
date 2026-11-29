# Palettes (`references/palettes.md`)

Pick a palette by name; do not invent colours. Every pair below is pre-checked for contrast (a light motif on a saturated tile, >= 1.8:1 at 32px).

## Canvas scenes

Use `kit.preset(name, WL)` / `kit.palette(name)` (see SKILL.md section 2): `night`, `dusk`, `goldenHour`, `day`, `forestMist`, `desert`, `snow`.

## App icon tiles (SVG)

| Name | Tile gradient (top -> bottom) | Motif | Accent | Shadow (`flood-color`) |
|---|---|---|---|---|
| sky | `#3B82F6` -> `#1E3A8A` | `#FFFFFF` -> `#DBEAFE` | `#FBBF24` | `#0B1E5B` |
| sunset | `#FB923C` -> `#C2410C` | `#FFF7ED` | `#1E3A8A` | `#7C2D12` |
| mint | `#34D399` -> `#047857` | `#ECFDF5` | `#FDE68A` | `#064E3B` |
| grape | `#A78BFA` -> `#5B21B6` | `#F5F3FF` | `#F472B6` | `#2E1065` |
| graphite | `#374151` -> `#111827` | `#F9FAFB` | `#F59E0B` | `#000000` |
| coral | `#FB7185` -> `#BE123C` | `#FFF1F2` | `#FDE047` | `#4C0519` |
| ocean | `#22D3EE` -> `#0E7490` | `#FFFFFF` | `#F97316` | `#083344` |
| lemon | `#FCD34D` -> `#F59E0B` | `#FFFFFF` + `#EF4444` header | `#2563EB` | `#92400E` |

Rules:
- Tile = `<linearGradient x1="0" y1="0" x2="0.3" y2="1">` with the two tile colours.
- Motif fill = white/near-white (optionally a vertical gradient to the second motif colour); one accent colour for a small detail only.
- Never put a pale motif on a pale tile (render.py `LOW_CONTRAST`).

For UI palettes (dashboards, pages), use the `ui-ux-pro-max` skill's palette search instead.
