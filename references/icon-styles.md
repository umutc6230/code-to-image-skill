# Icon Styles (`references/icon-styles.md`)

One icon, five finishes. Copy the `<defs>` block of the style you want into your SVG, then wrap the **motif** (not the tile) in `<g filter="url(#STYLE)">`. Everything else (tile, palette, your own motif paths) stays the same.

| Style | Look | Use for |
|---|---|---|
| `flat` | clean shapes + one soft drop shadow | default, modern minimal |
| `clay` | soft inflated 3D, inner light top-left, inner shade bottom-right | friendly consumer apps (2025-style 3D icons) |
| `glossy` | specular shine, bevel | playful / game / retro-iOS |
| `glass` | frosted translucent motif with bright rim | weather, music, fintech |
| `longShadow` | 45 degree long flat shadow | bold flat badges |

Rules: the motif must be **filled** (filled glyph or your own `<path>`); filters need a light motif colour on a saturated tile (`references/palettes.md`). Keep the filter region attributes as given (they stop shadows being clipped).

## flat
```svg
<defs>
  <filter id="flat" x="-20%" y="-20%" width="140%" height="160%">
    <feDropShadow dx="0" dy="12" stdDeviation="12" flood-color="#000" flood-opacity="0.25"/>
  </filter>
</defs>
```

## clay
```svg
<defs>
  <filter id="clay" x="-25%" y="-25%" width="150%" height="170%" color-interpolation-filters="sRGB">
    <feGaussianBlur in="SourceAlpha" stdDeviation="10" result="blur"/>
    <feOffset in="blur" dx="-12" dy="-14" result="offD"/>
    <feComposite in="SourceAlpha" in2="offD" operator="out" result="edgeD"/>
    <feFlood flood-color="#1E1B4B" flood-opacity="0.30"/>
    <feComposite in2="edgeD" operator="in" result="shadeIn"/>
    <feOffset in="blur" dx="10" dy="12" result="offL"/>
    <feComposite in="SourceAlpha" in2="offL" operator="out" result="edgeL"/>
    <feFlood flood-color="#FFFFFF" flood-opacity="0.75"/>
    <feComposite in2="edgeL" operator="in" result="lightIn"/>
    <feGaussianBlur in="SourceAlpha" stdDeviation="16" result="dropBlur"/>
    <feOffset in="dropBlur" dy="20" result="dropOff"/>
    <feFlood flood-color="#000" flood-opacity="0.30"/>
    <feComposite in2="dropOff" operator="in" result="drop"/>
    <feMerge><feMergeNode in="drop"/><feMergeNode in="SourceGraphic"/><feMergeNode in="shadeIn"/><feMergeNode in="lightIn"/></feMerge>
  </filter>
</defs>
```

## glossy
```svg
<defs>
  <filter id="glossy" x="-25%" y="-25%" width="150%" height="170%" color-interpolation-filters="sRGB">
    <feGaussianBlur in="SourceAlpha" stdDeviation="7" result="bump"/>
    <feSpecularLighting in="bump" surfaceScale="7" specularConstant="1.2" specularExponent="26" lighting-color="#FFFFFF" result="spec">
      <fePointLight x="140" y="40" z="260"/>
    </feSpecularLighting>
    <feComposite in="spec" in2="SourceAlpha" operator="in" result="specIn"/>
    <feComposite in="SourceGraphic" in2="specIn" operator="arithmetic" k1="0" k2="1" k3="0.75" k4="0" result="lit"/>
    <feGaussianBlur in="SourceAlpha" stdDeviation="4" result="b2"/>
    <feOffset in="b2" dx="-5" dy="-8" result="offB"/>
    <feComposite in="SourceAlpha" in2="offB" operator="out" result="bevelMask"/>
    <feFlood flood-color="#0F172A" flood-opacity="0.38"/>
    <feComposite in2="bevelMask" operator="in" result="bevel"/>
    <feGaussianBlur in="SourceAlpha" stdDeviation="12" result="dropBlur"/>
    <feOffset in="dropBlur" dy="14" result="dropOff"/>
    <feFlood flood-color="#000" flood-opacity="0.35"/>
    <feComposite in2="dropOff" operator="in" result="drop"/>
    <feMerge><feMergeNode in="drop"/><feMergeNode in="lit"/><feMergeNode in="bevel"/></feMerge>
  </filter>
</defs>
```

## glass
Give the motif `fill="#FFFFFF" fill-opacity="0.28"` (put it on the motif `<g>`), then:
```svg
<defs>
  <filter id="glass" x="-25%" y="-25%" width="150%" height="170%" color-interpolation-filters="sRGB">
    <feMorphology in="SourceAlpha" operator="erode" radius="5" result="inner"/>
    <feComposite in="SourceAlpha" in2="inner" operator="out" result="rimMask"/>
    <feFlood flood-color="#FFFFFF" flood-opacity="0.85"/>
    <feComposite in2="rimMask" operator="in" result="rim"/>
    <feGaussianBlur in="SourceAlpha" stdDeviation="14" result="b"/>
    <feOffset in="b" dx="16" dy="18" result="offL"/>
    <feComposite in="SourceAlpha" in2="offL" operator="out" result="sheenMask"/>
    <feFlood flood-color="#FFFFFF" flood-opacity="0.45"/>
    <feComposite in2="sheenMask" operator="in" result="sheen"/>
    <feGaussianBlur in="SourceAlpha" stdDeviation="14" result="dropBlur"/>
    <feOffset in="dropBlur" dy="16" result="dropOff"/>
    <feFlood flood-color="#0B1E5B" flood-opacity="0.35"/>
    <feComposite in2="dropOff" operator="in" result="drop"/>
    <feMerge><feMergeNode in="drop"/><feMergeNode in="SourceGraphic"/><feMergeNode in="sheen"/><feMergeNode in="rim"/></feMerge>
  </filter>
</defs>
```

## longShadow
Also clip it to the tile: `<g clip-path="url(#tileClip)"><g filter="url(#longShadow)">MOTIF</g></g>`.
```svg
<defs>
  <clipPath id="tileClip"><rect width="512" height="512" rx="112"/></clipPath>
  <filter id="longShadow" x="0" y="0" width="300%" height="300%" filterUnits="objectBoundingBox">
    <feOffset in="SourceAlpha" dx="4" dy="4" result="o1"/><feMerge result="a"><feMergeNode in="SourceAlpha"/><feMergeNode in="o1"/></feMerge>
    <feOffset in="a" dx="8" dy="8" result="o2"/><feMerge result="b"><feMergeNode in="a"/><feMergeNode in="o2"/></feMerge>
    <feOffset in="b" dx="16" dy="16" result="o3"/><feMerge result="c"><feMergeNode in="b"/><feMergeNode in="o3"/></feMerge>
    <feOffset in="c" dx="32" dy="32" result="o4"/><feMerge result="d"><feMergeNode in="c"/><feMergeNode in="o4"/></feMerge>
    <feOffset in="d" dx="64" dy="64" result="o5"/><feMerge result="e"><feMergeNode in="d"/><feMergeNode in="o5"/></feMerge>
    <feOffset in="e" dx="128" dy="128" result="o6"/><feMerge result="f"><feMergeNode in="e"/><feMergeNode in="o6"/></feMerge>
    <feFlood flood-color="#000" flood-opacity="0.22"/>
    <feComposite in2="f" operator="in" result="shadow"/>
    <feMerge><feMergeNode in="shadow"/><feMergeNode in="SourceGraphic"/></feMerge>
  </filter>
</defs>
```

## One shape, three materials

Draw the same rounded tile and a single circular test piece three times at the same size. Fix the light at upper left throughout, including small controls and rims. Define gradients per part (separate paths); a gradient on one compound path spans both earpieces.

- Clay: use the clay filter above; blur SourceAlpha before diffuse lighting. Keep a broad highlight, soft occlusion at joints and a matte body.
- Brushed metal: use this banded gradient across the piece. Add a fine directional grain clipped to its silhouette, keeping the strongest reflection narrow. Check a red compass needle against both light and dark bands.
- Glass: let the background show through a tinted interior, add a second inset contour for thickness, then a short bright rim on the light-facing side. A uniform white outline reads as plastic.

```svg
<defs>
  <linearGradient id="metal" x2=".8" y2="1">
    <stop stop-color="#58616e"/><stop offset=".30" stop-color="#ebf3f6"/>
    <stop offset=".38" stop-color="#818f9e"/><stop offset=".7" stop-color="#414d59"/>
    <stop offset=".85" stop-color="#becbd1"/><stop offset="1" stop-color="#788792"/>
  </linearGradient>
</defs>
<!-- Add this clay piece to the left; expand viewBox to "-110 0 400 160". -->
<defs>
  <filter id="matte" x="-20%" y="-20%" width="140%" height="140%">
    <feGaussianBlur in="SourceAlpha" stdDeviation="4" result="height"/>
    <feDiffuseLighting in="height" surfaceScale="7" lighting-color="#fff4e6" result="light">
      <feDistantLight azimuth="225" elevation="52"/>
    </feDiffuseLighting>
    <feComposite in="SourceGraphic" in2="light" operator="arithmetic" k1=".8" k2=".35"/>
    <feComposite in2="SourceAlpha" operator="in"/>
  </filter>
</defs>
<circle cx="-40" cy="80" r="50" fill="#edae94" filter="url(#matte)"/>
<circle cx="80" cy="80" r="50" fill="url(#metal)"/>
<g transform="translate(120 0)">
  <circle cx="80" cy="80" r="50" fill="#70d7ce" fill-opacity=".30" stroke="#a4eee2" stroke-width="4"/>
  <circle cx="80" cy="80" r="45" fill="none" stroke="#317875" stroke-width="2"/>
  <path d="M38 68 Q44 42 69 37" fill="none" stroke="#e7fff8" stroke-width="4" stroke-linecap="round"/>
</g>
```
Inspect at 32 px for recognition, full size for the highlight direction, then inspect a crop of any part whose surface appears pasted on.

![Same circular profile in clay, brushed metal and tinted glass](materials.webp)
