# Icons, Logos & Badges (`references/icons.md`)

Use **pure self-contained SVG** (`viewBox="0 0 512 512"`, `width="512" height="512"`). Colours: pick a tile from `references/palettes.md`.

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

## Technique: build a silhouette from primitives
Draw each object yourself as ONE closed `<path>` (or a few non-overlapping opaque shapes):
- Rounded blobs (cloud, bush, bubble): a flat base line, then 2-4 `A` (arc) commands of different radii along the top, closed back to the start. Make the middle arc the largest so the silhouette reads.
- Hard objects (pencil, phone, note): rectangles with `rx`, then rotate the whole group with `transform="rotate(-45 256 256)"`. Thickness >= 44px at 512.
- Details are subtractive: cut holes with a same-colour-as-tile shape on top or use `fill-rule="evenodd"`.
- Shading: one `<linearGradient>` per main shape (light top-left -> darker bottom-right) and one drop shadow on the motif group (or a style from `references/icon-styles.md`).
