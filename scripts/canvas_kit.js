/**
 * code-to-image FX kit (scripts/canvas_kit.js)
 * Urun sahibi: Umut Celik - https://x.com/umutc6230 - https://github.com/umutc6230
 *
 * Effects ONLY - no ready-made objects. You draw every mountain, tree, boat and building
 * yourself (see references/drawing-techniques.md); this kit only adds finishing effects:
 *   kit.haze(y1, y2, "r,g,b", alpha)      aerial perspective between depth layers
 *   kit.godRays(x, y, n, "r,g,b", len, k)  soft light shafts from a light source
 *   kit.finish(style, opts)               LAST call: "flat" | "painted" | "cinematic" | "pixel"
 *   kit.rng() / kit.R(a, b)               seeded random numbers (same seed = same picture)
 * Bad arguments are reported as [KIT] lines with the calling line number; render.py prints them.
 */
(function (global) {
  "use strict";

  function createPRNG(seed) {
    let a = (seed >>> 0) || 0x1a57c0de;
    return function () {
      a |= 0;
      a = (a + 0x6d2b79f5) | 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  function createKit(ctx, W, H, seed) {
    const rng = createPRNG(seed || 42);
    const R = (a, b) => a + (b - a) * rng();

    // Guards: hard mistakes throw (render.py aborts and prints them), soft ones are
    // console.warn("[KIT] ...") which render.py prints as [LINT]. Text-only models
    // cannot see the PNG, so these messages are their only feedback.
    const state = { site: null };
    // Where in the user's file the current kit call came from, e.g. "scene.html:42".
    function callSite() {
      for (const ln of (new Error().stack || "").split("\n").slice(1)) {
        if (ln.includes("canvas_kit.js")) continue;
        const m = ln.match(/([^/\\(\s]+\.html?):(\d+):\d+/);
        if (m) return `${m[1]}:${m[2]}`;
      }
      return null;
    }
    const at = () => (state.site ? `  (at ${state.site})` : "");
    // A bad call is skipped and logged (console.error), so ONE render reports every mistake.
    class KitError extends Error {}
    const fail = (fn, msg) => { throw new KitError(`[KIT] ${fn}: ${msg}${at()}`); };
    // Accept "r,g,b" / "r,g,b,a" triplets anywhere a CSS colour is expected.
    const css = (c) => {
      const m = typeof c === "string" && c.match(/^\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*(?:,\s*([\d.]+)\s*)?$/);
      return m ? (m[4] != null ? `rgba(${m[1]},${m[2]},${m[3]},${m[4]})` : `rgb(${m[1]},${m[2]},${m[3]})`) : c;
    };
    const warn = (msg) => console.warn(`[KIT] ${msg}${at()}`);
    function needY(fn, name, y, max) {
      if (!Number.isFinite(y)) fail(fn, `${name} must be a number, got ${y}`);
      if (y <= 0 || y > (max || H - 1)) {
        fail(fn, `${name}=${Math.round(y)} is outside the canvas height (0..${H}). ` +
          `${name} is a Y coordinate such as WL = H * 0.7 - never pass W or H.`);
      }
    }
    function needX(fn, name, x) {
      if (!Number.isFinite(x)) fail(fn, `${name} must be a number, got ${x}`);
      if (x < -W * 0.5 || x > W * 1.5) fail(fn, `${name}=${Math.round(x)} is far outside the canvas width (0..${W})`);
    }
    // Colours used as gradient stops must be strings; a CanvasGradient/object would crash the render.
    const stop = (fn, v, fallback) => {
      if (v == null) return fallback;
      if (typeof v !== "string") {
        warn(`${fn}: colour must be a string ("#AABBCC", "rgba(...)" or "r,g,b"), got ${v.constructor ? v.constructor.name : typeof v}; used ${fallback}`);
        return fallback;
      }
      return css(v);
    };
    // Unknown option names are reported instead of silently ignored.
    const checkOpts = (fn, o, allowed) => {
      for (const k of Object.keys(o || {})) {
        if (!allowed.includes(k)) warn(`${fn}: unknown option "${k}" (ignored). Valid: ${allowed.join(", ")}`);
      }
    };
    function rgbTriplet(fn, col, fallback) {
      if (col == null) return fallback;
      const s = String(col);
      const m = s.match(/^\s*rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)/i) || s.match(/^\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*$/);
      if (m) return `${m[1]},${m[2]},${m[3]}`;
      const h = s.match(/^#([0-9a-f]{6})$/i);
      if (h) { const n = parseInt(h[1], 16); return `${n >> 16},${(n >> 8) & 255},${n & 255}`; }
      fail(fn, `colour "${s}" not understood; use "r,g,b" such as "251,191,36"`);
    }
    const kit = {
      rng,
      R,

      // Atmospheric depth: a soft band of haze in front of everything drawn so far between y1..y2.
      // Call it BETWEEN depth layers (after far mountains, before mid hills) for aerial perspective.
      haze(y1, y2, color, alpha) {
        needY("haze", "y1", y1, H);
        needY("haze", "y2", y2, H);
        const c = rgbTriplet("haze", color, "200,190,230");
        const a = alpha == null ? 0.35 : alpha;
        const g = ctx.createLinearGradient(0, y1, 0, y2);
        g.addColorStop(0, `rgba(${c},0)`);
        g.addColorStop(0.7, `rgba(${c},${a})`);
        g.addColorStop(1, `rgba(${c},${a * 0.6})`);
        ctx.globalCompositeOperation = "source-atop"; // never paints into unpainted holes
        ctx.fillStyle = g;
        ctx.fillRect(0, y1, W, y2 - y1);
      },

      // Soft light shafts radiating down from a light source (sun behind clouds, moon, window).
      godRays(x, y, count, color, length, strength) {
        const s = strength == null ? 1 : strength;
        needX("godRays", "x", x);
        needY("godRays", "y", y);
        const c = rgbTriplet("godRays", color, "255,236,190");
        const len = length || H * 0.9;
        ctx.globalCompositeOperation = "screen";
        for (let i = 0; i < (count || 7); i++) {
          const ang = Math.PI / 2 + R(-0.75, 0.75);
          const spread = R(0.025, 0.06);
          const g = ctx.createRadialGradient(x, y, 0, x, y, len);
          g.addColorStop(0, `rgba(${c},${Math.min(1, R(0.16, 0.3) * s).toFixed(2)})`);
          g.addColorStop(1, `rgba(${c},0)`);
          ctx.fillStyle = g;
          ctx.beginPath();
          ctx.moveTo(x, y);
          ctx.arc(x, y, len, ang - spread, ang + spread);
          ctx.closePath();
          ctx.fill();
        }
      },

      // LAST call: one-line art direction over the finished canvas. Same scene code, different look.
      //   "flat"      clean vector (no-op)
      //   "painted"   gouache/watercolour: paper texture, colour bleed, soft edges, grain, warm vignette
      //   "cinematic" film still: bloom on lights, teal/orange grade, vignette, fine grain
      //   "pixel"     pixel art: chunky pixels (opts.size, default 5), limited palette, ordered dither
      finish(style, opts) {
        const o = opts || {};
        const styles = ["flat", "painted", "cinematic", "pixel"];
        if (!styles.includes(style)) fail("finish", `unknown style "${style}". Use one of: ${styles.join(", ")}`);
        checkOpts("finish", o, { flat: [], painted: ["brush", "grain"], cinematic: ["threshold", "bloom", "grain", "letterbox"], pixel: ["size", "levels", "dither"] }[style]);
        if (style === "flat") return;
        const cv = ctx.canvas;
        const copy = () => { const c = document.createElement("canvas"); c.width = cv.width; c.height = cv.height; c.getContext("2d").drawImage(cv, 0, 0); return c; };
        const grain = (amount) => {
          const img = ctx.getImageData(0, 0, cv.width, cv.height), d = img.data;
          for (let i = 0; i < d.length; i += 4) {
            if (d[i + 3] === 0) continue;
            const n = (rng() - 0.5) * amount;
            d[i] += n; d[i + 1] += n; d[i + 2] += n;
          }
          ctx.putImageData(img, 0, 0);
        };
        const vignette = (strength, rgb) => {
          const g = ctx.createRadialGradient(W / 2, H / 2, Math.min(W, H) * 0.35, W / 2, H / 2, Math.max(W, H) * 0.75);
          g.addColorStop(0, `rgba(${rgb},0)`);
          g.addColorStop(1, `rgba(${rgb},${strength})`);
          ctx.globalCompositeOperation = "source-atop";
          ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
          ctx.globalCompositeOperation = "source-over";
        };
        ctx.setTransform(1, 0, 0, 1, 0, 0);

        const lum = (d, i) => (0.2126 * d[i] + 0.7152 * d[i + 1] + 0.0722 * d[i + 2]) / 255;

        if (style === "painted") {
          // Stroke-based painterly rendering: resample the scene as oriented brush strokes.
          const cw = cv.width, ch = cv.height, sx = cw / W;
          const src = ctx.getImageData(0, 0, cw, ch), d = src.data;
          const at = (x, y) => ((Math.min(ch - 1, Math.max(0, y | 0)) * cw) + Math.min(cw - 1, Math.max(0, x | 0))) * 4;
          const grad = (x, y) => {
            const gx = lum(d, at(x + 2, y)) - lum(d, at(x - 2, y));
            const gy = lum(d, at(x, y + 2)) - lum(d, at(x, y - 2));
            return [gx, gy, Math.hypot(gx, gy)];
          };
          ctx.lineCap = "round";
          const pass = (step, len, width, minGrad, jitter) => {
            for (let y = 0; y < ch; y += step * sx) for (let x = 0; x < cw; x += step * sx) {
              const px = x + R(-step, step) * sx * 0.5, py = y + R(-step, step) * sx * 0.5;
              const i = at(px, py);
              if (d[i + 3] === 0) continue;
              const [gx, gy, m] = grad(px, py);
              if (m < minGrad) continue;
              // strokes follow edges (perpendicular to the gradient); flat areas get gentle horizontal strokes
              const ang = m > 0.02 ? Math.atan2(gx, -gy) : R(-0.35, 0.35);
              const j = R(-jitter, jitter);
              ctx.strokeStyle = `rgba(${d[i] + j},${d[i + 1] + j},${d[i + 2] + j},${R(0.55, 0.9).toFixed(2)})`;
              ctx.lineWidth = width * R(0.8, 1.2);
              const l = len * R(0.7, 1.3) / 2, cx = px / sx, cy = py / sx;
              ctx.beginPath();
              ctx.moveTo(cx - Math.cos(ang) * l, cy - Math.sin(ang) * l);
              ctx.quadraticCurveTo(cx + R(-1, 1), cy + R(-1, 1), cx + Math.cos(ang) * l, cy + Math.sin(ang) * l);
              ctx.stroke();
            }
          };
          ctx.globalCompositeOperation = "source-atop";
          pass(o.brush || 6, 16, 7, 0, 10);       // underpainting: big loose strokes everywhere
          pass(2.5, 6, 2.2, 0.018, 5);            // detail strokes only along edges
          // keep the brightest lights crisp (windows, sun, stars) on top
          const keep = document.createElement("canvas"); keep.width = cw; keep.height = ch;
          const kc = keep.getContext("2d"), ki = kc.createImageData(cw, ch);
          for (let i = 0; i < d.length; i += 4) if (lum(d, i) > 0.82) { ki.data[i] = d[i]; ki.data[i + 1] = d[i + 1]; ki.data[i + 2] = d[i + 2]; ki.data[i + 3] = 255; }
          kc.putImageData(ki, 0, 0);
          ctx.drawImage(keep, 0, 0, W, H);
          // canvas weave + light grain + warm vignette
          ctx.strokeStyle = "rgba(255,245,225,0.022)"; ctx.lineWidth = 1;
          for (let y = 0; y < H; y += 3) { ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(W, y + R(-1, 1)); ctx.stroke(); }
          for (let x = 0; x < W; x += 3) { ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x + R(-1, 1), H); ctx.stroke(); }
          ctx.globalCompositeOperation = "source-over";
          grain(o.grain != null ? o.grain : 7);
          vignette(0.22, "60,35,20");
          return;
        }

        if (style === "cinematic") {
          const cw = cv.width, ch = cv.height;
          const img = ctx.getImageData(0, 0, cw, ch), d = img.data;
          // bright pass by luminance threshold
          const bright = document.createElement("canvas"); bright.width = cw; bright.height = ch;
          // adaptive threshold: only the brightest ~12% blooms, so bright day skies are not washed out
          const samples = [];
          for (let i = 0; i < d.length; i += 4 * 37) if (d[i + 3]) samples.push(lum(d, i));
          samples.sort((a, b) => a - b);
          const p88 = samples.length ? samples[Math.floor(samples.length * 0.88)] : 0.6;
          const bc = bright.getContext("2d"), bi = bc.createImageData(cw, ch);
          const thr = Math.min(0.97, Math.max(o.threshold || 0.6, p88));
          for (let i = 0; i < d.length; i += 4) {
            const L = lum(d, i);
            if (L > thr) { const k = Math.min(1, (L - thr) / (1 - thr) * 1.6); bi.data[i] = d[i]; bi.data[i + 1] = d[i + 1]; bi.data[i + 2] = d[i + 2]; bi.data[i + 3] = 255 * k; }
          }
          bc.putImageData(bi, 0, 0);
          // S-curve contrast + split toning (teal shadows / warm highlights)
          for (let i = 0; i < d.length; i += 4) {
            if (d[i + 3] === 0) continue;
            const L = lum(d, i), s = L * L * (3 - 2 * L), k = L > 0 ? s / L : 1;
            const sh = (1 - L) * (1 - L) * 0.22, hi = L * L * 0.18;
            d[i] = d[i] * (0.55 + 0.45 * k) - 30 * sh + 60 * hi;
            d[i + 1] = d[i + 1] * (0.55 + 0.45 * k) + 18 * sh + 22 * hi;
            d[i + 2] = d[i + 2] * (0.55 + 0.45 * k) + 34 * sh - 30 * hi;
          }
          ctx.putImageData(img, 0, 0);
          ctx.globalCompositeOperation = "screen";
          const b = o.bloom != null ? o.bloom : 0.9;
          ctx.globalAlpha = b; ctx.filter = "blur(22px)"; ctx.drawImage(bright, 0, 0, W, H);
          ctx.globalAlpha = b * 0.8; ctx.filter = "blur(7px)"; ctx.drawImage(bright, 0, 0, W, H);
          ctx.globalAlpha = b * 0.5; ctx.filter = "blur(2px)"; ctx.drawImage(bright, 0, 0, W, H);
          ctx.filter = "none"; ctx.globalAlpha = 1;
          ctx.globalCompositeOperation = "source-over";
          vignette(0.55, "0,0,0");
          grain(o.grain != null ? o.grain : 9);
          if (o.letterbox) { ctx.fillStyle = "#000"; const lb = H * 0.07; ctx.fillRect(0, 0, W, lb); ctx.fillRect(0, H - lb, W, lb); }
          return;
        }

        // pixel
        const size = Math.max(2, o.size || 5);
        const sw = Math.ceil(cv.width / size), sh = Math.ceil(cv.height / size);
        const small = document.createElement("canvas"); small.width = sw; small.height = sh;
        const sc = small.getContext("2d");
        sc.imageSmoothingQuality = "high";
        sc.drawImage(cv, 0, 0, sw, sh);
        const img = sc.getImageData(0, 0, sw, sh), d = img.data;
        const levels = o.levels || 8, step = 255 / (levels - 1);
        const bayer = [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5];
        const amp = o.dither != null ? o.dither : 0.3;
        for (let y = 0; y < sh; y++) for (let x = 0; x < sw; x++) {
          const i = (y * sw + x) * 4;
          if (d[i + 3] === 0) continue;
          const t = (bayer[(y % 4) * 4 + (x % 4)] / 16 - 0.5) * step * amp;
          for (let k = 0; k < 3; k++) d[i + k] = Math.round(Math.min(255, Math.max(0, d[i + k] + t)) / step) * step;
          d[i + 3] = 255;
        }
        sc.putImageData(img, 0, 0);
        ctx.clearRect(0, 0, cv.width, cv.height);
        ctx.imageSmoothingEnabled = false;
        ctx.drawImage(small, 0, 0, sw * size, sh * size);
        ctx.imageSmoothingEnabled = true;
      },

    };

    for (const [name, fn] of Object.entries(kit)) {
      if (typeof fn !== "function" || name === "rng" || name === "R") continue;
      kit[name] = function (...args) {
        const outer = state.site == null; // nested kit->kit calls keep the user's line
        if (outer) state.site = callSite();
        try {
          ctx.save();
          return fn.apply(this, args);
        } catch (e) {
          if (!(e instanceof KitError)) throw e;
          console.error(e.message + "  (call skipped)");
        } finally {
          ctx.restore();
          if (outer) state.site = null;
        }
      };
    }
    return kit;
  }

  global.createCanvasKit = createKit;
})(window);
