# Drawing Techniques (`references/drawing-techniques.md`)

There are NO ready-made objects. You draw every element yourself with Canvas 2D (or SVG). This file teaches the techniques that separate a crafted illustration from clip-art. Snippets are patterns to adapt, not functions to call.

## 0. Plan before code (write this as a comment at the top of your file)
```
// W=800 H=600  horizon/waterline WL=410 (0.62-0.72 H)
// light: low sun at x=560 from the right -> shadows fall left, lit faces on the right
// layers back->front: sky(0..WL) | far ridge 250..WL (lightest) | mid hills 320..WL | town on hill | water WL..H | reflections | mist | foreground boat at y=WL+70
// focal point: lighthouse at x~540 (rule of thirds), nothing important in the corners
// scale: house 40-60px wide, small boat 50-70px, ferry 140px, pine 30-70px
```
- ONE light source decides every highlight, shadow and reflection.
- Far = lighter, bluer, less contrast; near = darker, warmer, more detail (aerial perspective).
- Keep a function `groundAt(x)` for every ground layer you draw, and stand objects on it.

## 0b. Composition rules (where most scenes fail - follow them literally)
The renderer cannot see these mistakes, the critic always does. Each rule is a number you can check in your code.

1. **Three depth bands, all used.** Background (sky + far ranges), midground (the subject), **foreground = bottom 20-30% of the canvas must contain something** large and dark-ish that frames the view: a snow bank / rocks / tree trunk / reeds entering from a corner, or a curved shoreline leading into the picture. An empty bottom third is the #1 "unfinished" signal.
2. **No straight horizontal lines across the frame.** Shorelines, hill bases and snow lines wiggle: `y = base + sin(x/37)*4 + sin(x/11)*2`, with at least one cove or spit (a 60-150px bulge in or out). A ruler-straight line across the whole width = clip-art.
3. **Peaks are all different.** For N peaks: heights from `[1.0, 0.82, 0.68, 0.55, 0.9]` x maxH (shuffle, never equal), spacing irregular (gaps 0.6-1.5x average), slopes asymmetric (one side steeper: offset the peak 15-35% from the segment middle), and run every segment through `ridge()` (section 3). Overlap 2-3 ranges; the tallest peak is NOT in the centre.
4. **Objects never form a row.** Place props in 2-3 clusters at different depths: farther = higher on the canvas, smaller (scale 0.5-0.7) and hazier; nearer = lower, larger, darker. Stagger Y by 8-40px within a cluster; leave odd gaps. Count check: no more than 3 objects may share the same base Y (+-3px).
5. **Focal point on a third, light behind it.** Main subject at x ~ W/3 or 2W/3, y ~ H/3..2H/3. Put the sun/moon in a VALLEY between peaks or above a gap, never exactly on a summit; rim-light the subject from it.
6. **Light shafts radiate from the light source** and fade before the ground; draw them behind the near layers (so near ridges/trees cut them), never as a straight vertical band.
7. **Value structure:** squint test - sky lightest, far land light, midground mid, foreground darkest (or backlit silhouettes). Each band at least ~15% different in brightness from its neighbour.
8. **Layers overlap, never touch.** Where two areas meet (land/water, shore/lake, hill/sky), extend the lower/front layer 3-4px past the boundary. Two fills that meet exactly leave an anti-aliased hairline seam (a thin light or dark line across the image).
9. **Effects are full-width and soft.** Haze/mist gradients cover the whole width (`fillRect(0, y1, W, y2-y1)`) and fade to 0 at their top edge; a hard-edged rectangle of haze is an artifact.

Plan checklist (put it in the top comment and tick it): `foreground framing:` / `cove at x=`/ `peak heights:` / `clusters:` / `focal x,y:` / `sun between peaks at x=`.

## 1. Sky, sun, moon, stars
```js
const sky = ctx.createLinearGradient(0, 0, 0, WL);
[[0, '#141A3A'], [0.55, '#4B2F6E'], [0.85, '#C2567A'], [1, '#F9A66C']].forEach(([t, c]) => sky.addColorStop(t, c));
ctx.fillStyle = sky; ctx.fillRect(0, 0, W, WL);
// horizon glow under the light source
const glow = ctx.createRadialGradient(sunX, WL, 5, sunX, WL, W * 0.5);
glow.addColorStop(0, 'rgba(255,200,140,0.45)'); glow.addColorStop(1, 'rgba(255,200,140,0)');
ctx.fillStyle = glow; ctx.fillRect(0, 0, W, WL);
```
- Sun: a radial halo (r*5, alpha 0.5 -> 0) then a disc with `shadowBlur = r` in a warm colour.
- Crescent moon WITHOUT a dark disk: draw it on an offscreen canvas, cut it with `globalCompositeOperation = 'destination-out'`, then `drawImage` it onto the sky.
- Stars: seeded random (`kit.rng()`), 80-160 dots of radius 0.4-1.5, alpha 0.3-0.95, only in the upper 60% of the sky; 3-5 bright ones with `shadowBlur`.

## 2. Clouds and mist
- Never opaque circles. A cloud is 4-8 radial gradients (alpha 0.25 -> 0) on squashed ellipses (`ctx.scale(1, 0.35)`), wider than tall, lit on the light-source side.
- Mist: wide low-alpha ellipses or a vertical gradient band across the horizon (`kit.haze` does this).

## 3. Mountains (jagged, not triangles)
```js
// midpoint displacement ridge: rough, natural silhouette
function ridge(x1, y1, x2, y2, rough, depth, out) {
  if (depth === 0) { out.push([x2, y2]); return; }
  const mx = (x1 + x2) / 2, my = (y1 + y2) / 2 + (kit.rng() - 0.5) * rough;
  ridge(x1, y1, mx, my, rough / 2, depth - 1, out); ridge(mx, my, x2, y2, rough / 2, depth - 1, out);
}
```
- Build peaks as a few key points (valley, PEAK, valley...), refine each segment with `ridge(...)`, fill down to `WL`.
- Shade: for each peak fill the face AWAY from the light with `rgba(0,0,0,0.18)` (peak -> base on the shadow side).
- Snow must sit ON the summits it belongs to. Find the summits from the ridge points you just drew, clip to the same mountain path, and paint downward from each apex. The lower edge is NEVER a horizontal line (ice-cream cone) and the snow is never a separate white blob floating on the slope:
```js
// pts = the ridge points of THIS range (after ridge()), base = its bottom Y
const path = () => { ctx.beginPath(); ctx.moveTo(pts[0][0], base); pts.forEach(([x, y]) => ctx.lineTo(x, y)); ctx.lineTo(pts[pts.length - 1][0], base); ctx.closePath(); };
const summits = pts.filter((p, i) => i > 2 && i < pts.length - 3 &&
  p[1] <= Math.min(...pts.slice(i - 3, i + 4).map(q => q[1])));     // local minima of y = peaks
ctx.save(); path(); ctx.clip();                                       // snow can never leave the mountain
for (const [px, py] of summits) {
  const d = (base - py) * 0.2, span = d * 2.2;                        // snow depth ~20% of the peak height
  const snow = new Path2D();
  snow.moveTo(px - span, py - 6); snow.lineTo(px + span, py - 6);
  let lx = px + span, ly = py;
  for (let k = 1; k <= 10; k++) {                                     // soft rounded drips, deeper near the axis
    const x = px + span - (2 * span * k) / 10, e = 1 - Math.abs(x - px) / span;
    const y = py + d * (0.25 + e * 0.75) * (k % 2 ? kit.R(0.45, 0.7) : kit.R(0.9, 1.15));
    snow.quadraticCurveTo((lx + x) / 2, Math.max(ly, y) + d * 0.12, x, y); lx = x; ly = y;
  }
  snow.closePath();
  ctx.filter = 'blur(0.8px)';                                         // no razor edge: snow is soft
  ctx.fillStyle = '#FFF6EA'; ctx.fill(snow);
  ctx.filter = 'none';
  ctx.save(); ctx.beginPath(); ctx.rect(px - span, 0, span, H); ctx.clip(); // shade only the snow's shadow half
  ctx.fillStyle = 'rgba(110,120,180,0.35)'; ctx.fill(snow); ctx.restore();
}
ctx.restore();
```
- Low peaks (less than ~40% of the tallest) get no snow or only a thin dusting; snow on every bump looks fake.
- 2-3 ranges: far range light and hazy, near range darker; put a haze band between them.

## 4. Hills and ground
- Smooth hills: `quadraticCurveTo` through the midpoints of your control points; close the path down to `WL`.
- Keep the points: `groundAt(x)` = linear interpolation of the hill points (good enough to stand objects on).
- Texture: a few hundred tiny strokes or dots of a slightly lighter/darker tone (grass, sand ripples).
- Desert dunes: 2-4 layers of `y = base + sin(x * f + phase) * amp`, each filled with a vertical gradient (lit crest -> darker trough).

## 5. Water and reflections (what makes a scene look real)
- Fill `WL..H` with a vertical gradient (sky colour near the horizon -> dark at the bottom).
- Mirror: after drawing the land, `ctx.save(); ctx.translate(0, 2 * WL); ctx.scale(1, -1);` redraw the key silhouettes (mountains, town, tower) at low alpha (0.25-0.4), `restore()`, then overlay a water-coloured gradient so the reflection fades with depth.
- Light columns under every light source: stack short horizontal bars below its x, width shrinking and alpha fading with depth, with a little random x jitter.
- Ripples: 40-120 short horizontal strokes, longer and more transparent toward the viewer.
- Anything floating sits IN the water: a dark contact ellipse under the hull, a thin light foam line, and a broken reflection below.

## 6. Trees
- Conifer: 3 stacked triangles (each wider and lower), lit half lighter (`rgba(255,255,255,0.07)` over the light side), short trunk, contact shadow ellipse. Sort trees small (far) to large (near).
- Leafy tree: canopy from ~80 small ellipses in 3 passes - dark mass (offset away from light), body colour, small light clusters on the lit side; tapered trunk; contact shadow. Never 5 big balls.
- Palm: trunk = 10-12 short segments along a slight curve, width tapering 9 -> 3px; 7-9 fronds as two `quadraticCurveTo` curves (thick in the middle, pointed tip) arching down; short leaflet strokes along each frond; a few dark coconuts at the crown.

## 7. Buildings and towns
- A house = wall rect + darker side face (the side away from the light) + pitched roof triangle + door + 1-2 windows. Vary width 0.7-1.0, height, wall and roof colours slightly.
- Lit windows: small rects with `shadowColor = fill; shadowBlur = 6-10`; light only ~30-70% of them.
- Towns/skylines: 15-40 buildings sorted back-to-front, the back row lighter and hazier.
- Towers / lighthouses: taper the body (trapezoids), stripe or masonry lines, a gallery ledge, a glowing lantern (`shadowBlur 20+`), a roof cone. A light beam = a long wedge filled with a horizontal gradient (alpha 0.75 -> 0) drawn with `globalCompositeOperation = 'screen'`.

## 8. Boats
- Hull: `quadraticCurveTo` bow, flat deck line, darker bottom; cabin box with lit windows; mast + triangular sails with a slight gradient for sailboats.
- Scale tells the story: small boat 40-70px wide, ferry 120-160px.
- Always: contact shadow + foam line + broken reflection (section 5).

## 9. Light, glow and colour
- Glows: `ctx.shadowColor` + `ctx.shadowBlur`, or a radial gradient to transparent. Additive light: `globalCompositeOperation = 'screen'` (reset to `source-over` after).
- No flat fills on big shapes: every large area gets a 2-3 stop gradient.
- Palette: 1 dominant hue family, 1 complementary accent for the focal point (`references/palettes.md` for proven combinations).

## 10. 3D option
For products, objects or dramatic lighting a Three.js scene (PCFSoftShadowMap, directional + hemisphere light, reflective floor) can beat 2D tricks - still all your own geometry.

## 11. Finish (optional, last line)
`kit.haze`, `kit.godRays` and `kit.finish('flat'|'painted'|'cinematic'|'pixel')` from `scripts/canvas_kit.js` add atmosphere and style on top of YOUR drawing; they never draw objects.

## 12. Self-check before you call it done
- Composition rules 0b: foreground framed? no straight horizontal line? peaks all different? no row of objects? sun between peaks?
- Every object stands on ground or water (no gaps, no floating bases).
- Every light source has a reflection / glow; shadows all fall the same way.
- Depth: far layers lighter than near ones; nothing important cut by the frame edge.
- No hard-edged circles for clouds/foliage; no single-colour flat areas over ~20% of the image.
- Everything the request names is present and recognisable.

## Directional terrain texture (Canvas or fragment shader)

Use a deterministic field so revisions keep the same landforms. This compact GLSL example works with normalized scene coordinates. Sample it at lower resolution for distant surfaces. First render flat fills, then enable these fields with the same composition and seed; compare the silhouette and focal contrast.

```glsl
float hash2(vec2 p) { return fract(sin(dot(p, vec2(127.1,311.7))) * 43758.5453); }
float noise2(vec2 p) {
    vec2 i=floor(p), f=fract(p), s=f*f*(3.0-2.0*f);
    return mix(mix(hash2(i),hash2(i+vec2(1,0)),s.x),
               mix(hash2(i+vec2(0,1)),hash2(i+vec2(1,1)),s.x),s.y);
}
float fbm(vec2 p) {
    float sum=0.0, amplitude=0.5;
    for(int i=0;i<4;i++){sum+=amplitude*noise2(p); p=p*2.03+13.7; amplitude*=0.5;}
    return sum;
}
float rock(vec2 uv) { return fbm(uv*9.0 + 1.7*vec2(fbm(uv*3.0),fbm(uv*3.0+17.0))); }
float ripple(vec2 uv) { return fbm(uv*vec2(6.0,85.0)); }
```
Use rock inside a clipped mountain silhouette; use ripple for horizontal reflection breakup. Fade high frequencies with distance. Reduce texture amplitude until the focal object is distinct at thumbnail size.

![Same terrain with flat colour and directional texture](terrain-comparison.webp)

## Product lighting with Three.js

Use the project's installed Three.js ES module. Run in an HTML module served from localhost. Pass its namespace and a canvas to this example. The turned profile is deliberately simple so the edge highlight and contact shadow are easy to evaluate.

```js
function renderProduct(THREE, canvas) {
  const renderer = new THREE.WebGLRenderer({canvas, antialias:true});
  renderer.setSize(640,480);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0xe7e2db);
  const camera = new THREE.PerspectiveCamera(35,640/480,0.1,30);
  camera.position.set(3,2.2,4); camera.lookAt(0,0.7,0);
  const profile = [[0,0],[0.56,0],[0.63,0.09],[0.53,1.2],[0.35,1.38],[0,1.38]];
  const body = new THREE.Mesh(
    new THREE.LatheGeometry(profile.map(([r,y])=>new THREE.Vector2(r,y)),72),
    new THREE.MeshStandardMaterial({color:0x407982,roughness:0.34,metalness:0.12})
  );
  body.castShadow = true; scene.add(body);
  const ground = new THREE.Mesh(new THREE.PlaneGeometry(30,30),
    new THREE.MeshStandardMaterial({color:0xd9cec0,roughness:0.9}));
  ground.rotation.x=-Math.PI/2; ground.receiveShadow=true; scene.add(ground);
  const key = new THREE.DirectionalLight(0xffede0,3);
  key.position.set(-3,5,3); key.castShadow=true; key.shadow.mapSize.set(1024,1024);
  key.shadow.normalBias=0.015; scene.add(key);
  scene.add(new THREE.HemisphereLight(0xf6faff,0x71645b,1.1));
  renderer.render(scene,camera);
  return renderer;
}
```
Rotate the camera for a second view while keeping the lights fixed. Check floor contact and highlight shape in both views. Mark colour textures sRGB and keep roughness/normal maps in their default data space.

![Rendered lathed body and contact shadow](product-lighting.webp)
