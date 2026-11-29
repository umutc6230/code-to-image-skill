# Icons, Logos & Badges (`references/icons.md`)

Use **pure self-contained SVG** (`viewBox="0 0 512 512"`, `width="512" height="512"`). Colours: pick a tile from `references/palettes.md`.

## Start from a proven glyph (do not hand-draw common objects)

For everyday objects (pencil, notebook, bell, gear, cloud, chat, camera, heart, map pin...) fetch an open-source glyph and style it, instead of hand-drawing a wobbly one:

```bash
python <skill-dir>/scripts/icons.py search cloud-sun --prefix ph         # ph | tabler | lucide
python <skill-dir>/scripts/icons.py get ph:cloud-sun-fill --size 380 --color "#FFFFFF"
python <skill-dir>/scripts/icons.py get ph:pencil-simple-fill --size 200 --cx 330 --cy 330 --color "#FBBF24"
```

- **App-icon main motif = a FILLED glyph** (`ph:*-fill`, `tabler:*-filled`): solid silhouettes read at 32px. Outline glyphs (`lucide:*`, plain `tabler:*`) are for small UI icons; if you must use one, `--stroke-width 2.2-2.6`.
- `get` prints a `<g transform=...>` snippet; `--cx/--cy` are the glyph's **centre** (default 256,256). Paste it after the tile `<rect>`.
- Glyphs carry ~8% inner padding: `--size 380` gives a ~65% wide motif. Two glyphs (e.g. note + pencil): main one `--size 340`, accent `--size 180-220` offset toward a corner, both inside 50..462.
- Make it yours: own tile gradient (`references/palettes.md`), one `<feDropShadow>` on the motif group, one accent colour. Keep the `<!-- ph:... (MIT) -->` licence comment.

## Rules
- Build on a geometric grid with optical centering (visually centered, not just bounding-box centered).
- **Motif size:** the main motif spans 60-80% of the icon width, centre within +-8% of `(256, 256)`. A small motif floating in a big empty square is the most common failure (`render.py` reports `MOTIF_TOO_SMALL` / `OFF_CENTER`).
- **One silhouette = one opaque `<path>`.** Never build a shape (cloud, bubble, leaf) from several overlapping semi-transparent ellipses: the overlaps show darker seams (`TRANSLUCENT_OVERLAP`). If you need transparency, put `opacity` on a parent `<g>`.
- Limit to 2-3 cohesive colors or 1 smooth `<linearGradient>` inside `<defs>`.
- **Contrast at 32px:** a white/light motif needs a saturated or dark tile (never pale-on-pale). Fill the tile edge to edge (`width="512" height="512" rx="112"`).
- **Fill the motif's own space:** e.g. a notepad's lines run to the bottom of the sheet; a pencil is thick (>= 44px) with its tip pointing where it writes.
- Depth with 1 soft `<feDropShadow>` under the front shape and a gradient on each main shape, not with extra outlines.
- A filter on a rotated/thin group needs a large filter region (`x="-30%" y="-150%" width="160%" height="400%"`), otherwise the shadow is clipped into a hard-edged band.
- Keep silhouettes readable at both `512px` and `32px` (avoid hair-thin 1px strokes or cluttered micro-details).
- Rounded joins (`stroke-linecap="round" stroke-linejoin="round"`) for friendly modern marks; sharp geometry for technical emblems.

## Recipe: app tile + cloud (single path, flat base)

```svg
<rect width="512" height="512" rx="112" fill="url(#bg)"/>
<!-- sun behind, upper right -->
<circle cx="300" cy="196" r="92" fill="url(#sun)"/>
<!-- cloud: flat base 150..362 at y=392, three arcs = left puff, big top puff, right puff -->
<path fill="url(#cloud)" filter="url(#shadow)"
      d="M150 392 H362 A70 70 0 0 0 372 253 A104 104 0 0 0 176 262 A66 66 0 0 0 150 392 Z"/>
```

To move/scale the whole cloud keep the path as-is and wrap it: `<g transform="translate(dx dy) scale(s)">`.
