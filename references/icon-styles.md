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
