# Procedural Canvas & Three.js Quality Recipes

When drawing purely in code (no base image), avoid clip-art mistakes using these proven patterns:

## 1. Clean Crescent Moon (No Black Circle Artifact)
Never draw a dark circle on top of the sky gradient (it leaves a visible dark disk). Draw the moon on an offscreen canvas with `globalCompositeOperation = 'destination-out'`, then composite it onto the main canvas with `shadowBlur`.

## 2. Grounding & Horizon Anchoring
- Every bridge pier, tower base, building, and hill MUST extend down to or below the waterline/ground plane (`y >= WL`). Never leave structural legs floating in mid-air.
- Draw back-to-front strictly: Sky -> Stars/Moon -> Far Horizon/Bridge -> Hills/Town -> Landmarks -> Water -> Reflections -> Mist -> Foreground Boats.

## 3. Organic Clouds & Mist (No Hard Circles)
Never stack opaque or sharp-edged circles for clouds. Use soft `createRadialGradient` puffs with `0.0 -> 0.12` alpha and wide horizontal ellipses (`scale(2.5, 0.6)`), or layered sine-wave fog bands.

## 4. 3D Realism Option (Three.js)
For 3D scenes, products, or dramatic lighting, use Three.js with `PCFSoftShadowMap`, directional + hemisphere lights, and reflective water/floor planes instead of 2D canvas hacks.
