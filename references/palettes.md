# Palettes (`references/palettes.md`)

Start from one of these palettes instead of inventing colours. Every pair below is pre-checked for contrast (a light motif on a saturated tile, >= 1.8:1 at 32px).

## Canvas scenes (sky stops top -> horizon | far / mid / near land | water top -> bottom | light "r,g,b" | accent)

| Mood | Sky | Land far / mid / near | Water | Light | Accent |
|---|---|---|---|---|---|
| night | `#060918 #141A3A #3A2A55 #B4586A` | `#2A2148 #14132E #080918` | `#1B1A3A #05070F` | `251,191,36` | `#F97316` |
| dusk | `#1B1740 #4B2F6E #C2567A #F9A66C` | `#6B4E8A #3E2F63 #1C1638` | `#5A3A6E #120C24` | `254,215,170` | `#FB923C` |
| goldenHour | `#3B6FB6 #E9A06A #FBD38D` | `#B7795A #7A4B3A #3D2622` | `#C9845A #3B2A33` | `255,214,153` | `#E85D04` |
| day | `#3B82D6 #8EC5F0 #DDEFFB` | `#8FB3C9 #5E8A6E #2F5D45` | `#4E9AC7 #1D4F73` | `255,255,255` | `#E11D48` |
| forestMist | `#5C7A8C #A9C0C4 #DCE6E2` | `#8AA4A3 #557570 #1F3A33` | `#6E8F8F #24403D` | `240,248,240` | `#F59E0B` |
| desert | `#E76F51 #F4A261 #FCE3B0` | `#D99A6C #C0703F #8A4526` | `#3A8DA8 #1D4E63` | `255,236,179` | `#264653` |
| snow | `#2B3A67 #7D8FB3 #D9E2F2` | `#AFC0DA #7D93B8 #E8EEF7` | `#5E7AA8 #1E2C4F` | `255,214,150` | `#F97316` |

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
