# Code-Driven Animations (`references/animations.md`)

Write animations deterministically on HTML5 `<canvas>` (or animated SVG) and render them frame-by-frame with `scripts/render_animation.py` into crisp GIF or MP4 plus a 6-frame contact sheet (`*_sheet.png`) for visual inspection and `critic.py --kind animation`.

## 1. Mandatory Frame Contract

Never rely on `Date.now()` or `requestAnimationFrame` for export. Expose a single deterministic entry point:

```html
<canvas id="c" width="640" height="400"></canvas>
<script>
const cv = document.getElementById('c');
const ctx = cv.getContext('2d');
const W = cv.width, H = cv.height;

window.renderFrame = function (t, frameIndex, totalFrames) {
  // t runs cleanly in [0, 1). For seamless loops, t=0 and t=1 MUST produce identical visuals.
  ctx.clearRect(0, 0, W, H);
  // ... draw background parallax, mid layers, character + mechanics, foreground, finish ...
};

// Render frame 0 immediately so opening the HTML in a browser also shows a preview
window.renderFrame(0, 0, 72);
</script>
```

## 2. Seamless Loop Math (Zero `LOOP_SEAM`)

Every moving element must complete an **integer** number of cycles over `t in [0, 1)`:
- **Cyclic rotation (wheels, pedals, gears):** `const angle = t * Math.PI * 2 * turns;` (where `turns` is an integer, e.g., `2` or `3`).
- **Oscillation (body bob, wing flap, head nod, wave):** `Math.sin(t * Math.PI * 2 * k + phase)`.
- **Infinite scrolling parallax (clouds, mountains, trees, road dashes):** wrap with exact spacing `S` and integer tiles scrolled per loop:
  ```js
  function scrollX(baseX, period, tilesPerLoop, t) {
    const raw = (baseX - t * period * tilesPerLoop) % period;
    return raw < 0 ? raw + period : raw;
  }
  ```

## 3. Connected Articulated Mechanics (2-Bone IK)

The #1 flaw in LLM-drawn character animations is floating limbs (e.g., feet missing bicycle pedals, hands floating off handlebars). Solve joints mathematically with 2-bone Inverse Kinematics:

```js
// Returns knee/elbow joint {x, y} connecting hip (hx, hy) to target (tx, ty)
// bendDir: +1 or -1 to choose which way the knee/elbow bends
function solve2BoneIK(hx, hy, tx, ty, L1, L2, bendDir = 1) {
  const dx = tx - hx, dy = ty - hy;
  const dist = Math.min(L1 + L2 - 0.001, Math.max(Math.abs(L1 - L2) + 0.001, Math.hypot(dx, dy)));
  const base = Math.atan2(dy, dx);
  const cosA = (L1 * L1 + dist * dist - L2 * L2) / (2 * L1 * dist);
  const a = Math.acos(Math.max(-1, Math.min(1, cosA)));
  return {
    x: hx + Math.cos(base + bendDir * a) * L1,
    y: hy + Math.sin(base + bendDir * a) * L1,
  };
}
```

Use this for:
- **Bicycle pedaling:** `pedalX = crankX + Math.cos(theta) * crankR`, `pedalY = crankY + Math.sin(theta) * crankR`; far leg uses `theta + Math.PI`, drawn **behind** the frame; near leg uses `theta`, drawn **in front** of the frame.
- **Walking / running / rowing:** lock feet/hands to an elliptical gait or oar path and solve the knee/elbow.

## 4. Animation Polish Checklist (Disney Principles in Code)

- **Layered depth (back -> front):** sky + sun -> far parallax peaks -> mid hills/trees -> ground/road -> contact shadow directly under tires/feet -> far limb + far pedal -> bicycle frame & spinning spoked wheels -> character torso/head/beak/eyes -> near limb + near pedal -> handlebar grip -> flowing scarf / particles -> foreground framing accents.
- **Secondary motion & follow-through:**
  - Body/saddle bobs gently at **2x** pedal frequency (`Math.sin(theta * 2) * 2.5`) as each leg pushes down.
  - A scarf, cape, ears, or tail trails behind with a traveling sine wave (`y + Math.sin(seg * 0.7 - t * Math.PI * 4) * seg * 2.2`).
  - Subtle snow puffs, dust motes, or wind streaks drift in sync with the loop.
- **Deterministic effects:** If you use `canvas_kit.js`, recreate `createCanvasKit(ctx, W, H, 7)` inside `renderFrame` with a **fixed seed** so film grain/texture does not flicker erratically across frames (or use `kit.haze(...)` and `kit.godRays(...)` cleanly per frame).

## 4b. Mandatory Beat Sheet & Micro-Details (Acting & Life)

Before writing any drawing code, write a 4-line **Beat Sheet** comment at the top of the file:
- `Primary`: main cyclic motion (e.g., 2 pedal/wheel revolutions, parallax speed)
- `Secondary`: phase-lagged follow-through (body bob at 2x frequency, scarf wave, beanie pom-pom lag)
- `Micro-details` (at least 2 required): localized acting touches such as eye blink, cold breath puff, wheel snow/dust spray, subtle head nod, or glint
- `Rig`: parent -> child transform hierarchy (e.g., Torso -> Head -> Eye/Beak/Hat)

Copy-paste math patterns for crisp micro-details on `t in [0, 1)`:

```js
// 1) Localized pulse (eye blink, ear twitch, glint): 0 -> 1 -> 0 inside [start, start+dur]
function pulse(t, start, dur) {
  return t >= start && t <= start + dur ? Math.sin(((t - start) / dur) * Math.PI) : 0;
}
// Eye blink at t=0.42..0.48 (scale eye height smoothly to a curved closed lid)
const blink = pulse(t, 0.42, 0.06);

// 2) Periodic breath puff / steam (expands, drifts backward, fades out)
function drawBreathPuff(ctx, x, y, t, start, dur) {
  if (t < start || t > start + dur) return;
  const p = (t - start) / dur; // 0..1
  for (let i = 0; i < 3; i++) {
    const k = Math.max(0, p - i * 0.12);
    if (k <= 0) continue;
    ctx.fillStyle = `rgba(248,250,252,${((1 - p) * 0.55).toFixed(2)})`;
    ctx.beginPath();
    ctx.arc(x - k * 28, y - k * 14 - i * 2, 3 + k * 8, 0, Math.PI * 2);
    ctx.fill();
  }
}

// 3) Wheel spray / ground kicks (seamless periodic loop)
function drawWheelSpray(ctx, contactX, contactY, t, count = 6) {
  for (let i = 0; i < count; i++) {
    const p = (t * 4 + i / count) % 1;
    const sx = contactX - p * 38;
    const sy = contactY - Math.sin(p * Math.PI) * 14;
    ctx.fillStyle = `rgba(241,245,249,${((1 - p) * 0.7).toFixed(2)})`;
    ctx.beginPath();
    ctx.arc(sx, sy, 1.5 + (1 - p) * 2.2, 0, Math.PI * 2);
    ctx.fill();
  }
}
```

## 5. Render & Critique Workflow

```bash
# Render 3-second seamless 24fps GIF + 6-frame contact sheet
python <skill-dir>/scripts/render_animation.py penguin.html penguin.gif --width 640 --height 400 --fps 24 --duration 3.0

# Also export MP4 if needed
python <skill-dir>/scripts/render_animation.py penguin.html penguin.mp4 --width 640 --height 400 --fps 24 --duration 3.0

# Critique the generated contact sheet with critic.py
python <skill-dir>/scripts/critic.py penguin_sheet.png --request "penguin riding a bicycle" --code penguin.html --kind animation
```
