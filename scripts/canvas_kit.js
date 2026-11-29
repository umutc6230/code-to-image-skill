/**
 * code-to-image Canvas Kit (scripts/canvas_kit.js)
 * Urun sahibi: Umut Celik - https://x.com/umutc6230 - https://github.com/umutc6230
 *
 * Zero-dependency helper library for LLMs (including small/medium models) to draw
 * clean, atmospheric, editorial-grade Canvas illustrations in ~30-50 lines of code
 * without clip-art artifacts (black moon disks, floating legs, hard circle clouds).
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

  // Curated scene palettes: small models pick bland colours, so they pick a NAME instead.
  // sky = gradient stops down to WL; far/mid/near = landscape layers back->front;
  // water = [top, bottom]; light = "r,g,b" for reflections/windows; accent = boat/flag/details.
  const PALETTES = {
    night: {
      sky: [[0, "#060918"], [0.45, "#141A3A"], [0.78, "#3A2A55"], [1, "#B4586A"]],
      stars: 160, moon: true, glow: "rgba(251,146,60,0.30)",
      far: "#2A2148", mid: "#14132E", near: "#080918",
      water: ["#1B1A3A", "#05070F"], light: "251,191,36", accent: "#F97316",
      cloud: "rgba(180,150,200,0.14)", snow: "#CBD5E1",
    },
    dusk: {
      sky: [[0, "#1B1740"], [0.42, "#4B2F6E"], [0.74, "#C2567A"], [1, "#F9A66C"]],
      stars: 60, sun: { color: "#FFD4A3", height: 0.1 }, glow: "rgba(254,190,140,0.42)",
      far: "#6B4E8A", mid: "#3E2F63", near: "#1C1638",
      water: ["#5A3A6E", "#120C24"], light: "254,215,170", accent: "#FB923C",
      cloud: "rgba(255,170,170,0.16)", snow: "#F5D0E0",
    },
    goldenHour: {
      sky: [[0, "#3B6FB6"], [0.5, "#E9A06A"], [1, "#FBD38D"]],
      stars: 0, sun: { color: "#FFE8B0", height: 0.2 }, glow: "rgba(255,200,120,0.45)",
      far: "#B7795A", mid: "#7A4B3A", near: "#3D2622",
      water: ["#C9845A", "#3B2A33"], light: "255,214,153", accent: "#E85D04",
      cloud: "rgba(255,230,200,0.30)", snow: "#FFF4E0",
    },
    day: {
      sky: [[0, "#3B82D6"], [0.65, "#8EC5F0"], [1, "#DDEFFB"]],
      stars: 0, sun: { color: "#FFF7D6", height: 0.75 }, glow: "rgba(255,255,230,0.35)",
      far: "#8FB3C9", mid: "#5E8A6E", near: "#2F5D45",
      water: ["#4E9AC7", "#1D4F73"], light: "255,255,255", accent: "#E11D48",
      cloud: "rgba(255,255,255,0.75)", snow: "#FFFFFF",
    },
    forestMist: {
      sky: [[0, "#5C7A8C"], [0.6, "#A9C0C4"], [1, "#DCE6E2"]],
      stars: 0, glow: "rgba(255,255,255,0.25)",
      far: "#8AA4A3", mid: "#557570", near: "#1F3A33",
      water: ["#6E8F8F", "#24403D"], light: "240,248,240", accent: "#F59E0B",
      cloud: "rgba(255,255,255,0.35)", snow: "#F1F5F4",
    },
    desert: {
      sky: [[0, "#E76F51"], [0.5, "#F4A261"], [1, "#FCE3B0"]],
      stars: 0, sun: { color: "#FFF1C1", height: 0.3 }, glow: "rgba(255,220,150,0.45)",
      far: "#D99A6C", mid: "#C0703F", near: "#8A4526",
      water: ["#3A8DA8", "#1D4E63"], light: "255,236,179", accent: "#264653",
      cloud: "rgba(255,240,220,0.30)", snow: "#FFF7ED",
    },
    snow: {
      sky: [[0, "#2B3A67"], [0.6, "#7D8FB3"], [1, "#D9E2F2"]],
      stars: 40, glow: "rgba(220,235,255,0.35)",
      far: "#AFC0DA", mid: "#7D93B8", near: "#E8EEF7",
      water: ["#5E7AA8", "#1E2C4F"], light: "255,214,150", accent: "#F97316",
      cloud: "rgba(240,245,255,0.30)", snow: "#F8FAFC",
    },
  };

  function createKit(ctx, W, H, seed, waterline) {
    const rng = createPRNG(seed || 42);
    const R = (a, b) => a + (b - a) * rng();

    // Guards: hard mistakes throw (render.py aborts and prints them), soft ones are
    // console.warn("[KIT] ...") which render.py prints as [LINT]. Text-only models
    // cannot see the PNG, so these messages are their only feedback.
    const state = { wl: Number.isFinite(waterline) ? waterline : null, ground: [], site: null };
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
    function rgbTriplet(fn, col, fallback) {
      if (col == null) return fallback;
      const s = String(col);
      const m = s.match(/^\s*rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)/i) || s.match(/^\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*$/);
      if (m) return `${m[1]},${m[2]},${m[3]}`;
      const h = s.match(/^#([0-9a-f]{6})$/i);
      if (h) { const n = parseInt(h[1], 16); return `${n >> 16},${(n >> 8) & 255},${n & 255}`; }
      fail(fn, `colour "${s}" not understood; use "r,g,b" such as "251,191,36"`);
    }
    function setWL(fn, wl) {
      if (state.wl == null) state.wl = wl;
      else if (Math.abs(state.wl - wl) > 2) {
        warn(`${fn}: waterline ${Math.round(wl)} differs from the WL used before (${Math.round(state.wl)}); use one WL constant everywhere`);
      }
    }
    function groundAt(x) { // top-most hill surface at x (linear approx.), else the waterline
      let best = null;
      for (const pts of state.ground) {
        for (let i = 1; i < pts.length; i++) {
          const [x0, y0] = pts[i - 1], [x1, y1] = pts[i];
          if (x >= x0 && x <= x1) {
            const y = y0 + (y1 - y0) * ((x - x0) / ((x1 - x0) || 1));
            if (best == null || y < best) best = y;
            break;
          }
        }
      }
      return best != null ? best : state.wl;
    }
    function checkGrounded(fn, x, baseY) {
      const g = groundAt(x);
      if (g != null && baseY < g - 6) {
        warn(`${fn}: base y=${Math.round(baseY)} floats ${Math.round(g - baseY)}px above the ground at x=${Math.round(x)} ` +
          `(ground y~${Math.round(g)}). Set baseY to ~${Math.round(g + 4)} or draw hills before it.`);
      }
    }

    const kit = {
      rng,
      R,

      skyGradient(stops, horizonY) {
        if (horizonY != null) { needY("skyGradient", "horizonY", horizonY, H); if (state.wl == null) state.wl = horizonY; }
        const g = ctx.createLinearGradient(0, 0, 0, horizonY || H);
        stops.forEach(([pos, col]) => g.addColorStop(pos, css(col)));
        ctx.fillStyle = g;
        ctx.fillRect(0, 0, W, horizonY || H);
      },

      stars(count, maxY) {
        if (maxY != null) needY("stars", "maxY", maxY, H);
        const limitY = maxY || H * 0.55;
        for (let i = 0; i < (count || 100); i++) {
          const x = R(0, W);
          const y = R(0, limitY);
          const r = R(0.4, 1.5);
          const a = R(0.25, 0.95);
          ctx.fillStyle = `rgba(235, 242, 255, ${a.toFixed(2)})`;
          ctx.beginPath();
          ctx.arc(x, y, r, 0, Math.PI * 2);
          ctx.fill();
        }
      },

      crescentMoon(cx, cy, r, color) {
        needX("crescentMoon", "cx", cx);
        needY("crescentMoon", "cy", cy);
        // Soft atmospheric halo
        const halo = ctx.createRadialGradient(cx, cy, r * 0.5, cx, cy, r * 3.8);
        halo.addColorStop(0, "rgba(255, 240, 200, 0.35)");
        halo.addColorStop(0.45, "rgba(255, 225, 170, 0.10)");
        halo.addColorStop(1, "rgba(255, 225, 170, 0)");
        ctx.fillStyle = halo;
        ctx.beginPath();
        ctx.arc(cx, cy, r * 3.8, 0, Math.PI * 2);
        ctx.fill();

        // Offscreen destination-out mask (never leaves a dark disk on the sky)
        const off = document.createElement("canvas");
        const pad = Math.ceil(r * 2.4);
        off.width = pad * 2;
        off.height = pad * 2;
        const o = off.getContext("2d");
        o.fillStyle = css(color) || "#FEF3C7";
        o.beginPath();
        o.arc(pad, pad, r, 0, Math.PI * 2);
        o.fill();
        o.globalCompositeOperation = "destination-out";
        o.beginPath();
        o.arc(pad + r * 0.42, pad - r * 0.18, r * 0.88, 0, Math.PI * 2);
        o.fill();
        ctx.drawImage(off, cx - pad, cy - pad);
      },

      softCloud(cx, cy, rx, ry, colorRGBA) {
        colorRGBA = css(colorRGBA);
        const col = typeof colorRGBA === "string" && (colorRGBA.startsWith("rgb") || colorRGBA.startsWith("#"))
          ? colorRGBA
          : "rgba(255, 190, 140, 0.16)";
        ctx.save();
        ctx.translate(cx, cy);
        ctx.scale(1, ry / rx);
        const g = ctx.createRadialGradient(0, 0, rx * 0.05, 0, 0, rx);
        g.addColorStop(0, col);
        g.addColorStop(0.55, col.startsWith("rgba") ? col.replace(/[\d.]+\)$/, "0.06)") : "rgba(255, 190, 140, 0.06)");
        g.addColorStop(1, "rgba(255, 190, 140, 0)");
        ctx.fillStyle = g;
        ctx.beginPath();
        ctx.arc(0, 0, rx, 0, Math.PI * 2);
        ctx.fill();
        ctx.restore();
      },

      hills(points, fillStyle, baseY) {
        if (!Array.isArray(points) || points.length < 2 || !points.every((p) => Array.isArray(p) && p.length === 2)) {
          fail("hills", "points must be an array of [x, y] pairs, e.g. [[0, 300], [200, 280], [400, WL]]");
        }
        points.forEach(([x, y]) => { needX("hills", "x", x); needY("hills", "y", y, H); });
        if (baseY != null) needY("hills", "baseY", baseY, H);
        state.ground.push(points.slice().sort((a, b) => a[0] - b[0]));
        const by = baseY || H;
        ctx.fillStyle = css(fillStyle);
        ctx.beginPath();
        ctx.moveTo(points[0][0], by);
        ctx.lineTo(points[0][0], points[0][1]);
        for (let i = 1; i < points.length; i++) {
          const prev = points[i - 1];
          const cur = points[i];
          const mx = (prev[0] + cur[0]) / 2;
          const my = (prev[1] + cur[1]) / 2;
          ctx.quadraticCurveTo(prev[0], prev[1], mx, my);
        }
        const last = points[points.length - 1];
        ctx.lineTo(last[0], last[1]);
        ctx.lineTo(last[0], by);
        ctx.closePath();
        ctx.fill();
      },

      water(wl, topColor, bottomColor, glowX, glowColor) {
        needY("water", "wl", wl);
        setWL("water", wl);
        const g = ctx.createLinearGradient(0, wl, 0, H);
        g.addColorStop(0, css(topColor) || "#042F2E");
        g.addColorStop(1, css(bottomColor) || "#090E1A");
        ctx.fillStyle = g;
        ctx.fillRect(0, wl, W, H - wl);

        if (glowX != null) {
          const rg = ctx.createRadialGradient(glowX, wl + 15, 6, glowX, wl + 25, W * 0.42);
          rg.addColorStop(0, css(glowColor) || "rgba(251, 146, 60, 0.34)");
          rg.addColorStop(1, "rgba(251, 146, 60, 0)");
          ctx.fillStyle = rg;
          ctx.fillRect(0, wl, W, H - wl);
        }
      },

      waterReflections(wl, count, palette) {
        needY("waterReflections", "wl", wl);
        setWL("waterReflections", wl);
        const cols = palette ? palette.map((c) => rgbTriplet("waterReflections", c))
          : ["251,191,36", "249,115,22", "56,189,248", "226,232,240"];
        for (let i = 0; i < (count || 140); i++) {
          const y = R(wl + 4, H - 4);
          const depth = (y - wl) / (H - wl);
          const len = R(10, 48) * (0.4 + depth * 1.4);
          const x = R(-10, W + 10);
          const col = cols[Math.floor(rng() * cols.length)];
          const a = R(0.08, 0.38) * (1 - depth * 0.4);
          ctx.strokeStyle = `rgba(${col}, ${a.toFixed(2)})`;
          ctx.lineWidth = R(0.8, 2.2);
          ctx.beginPath();
          ctx.moveTo(x - len / 2, y);
          ctx.lineTo(x + len / 2, y);
          ctx.stroke();
        }
      },

      mistBand(wl, count) {
        needY("mistBand", "wl", wl);
        setWL("mistBand", wl);
        for (let i = 0; i < (count || 6); i++) {
          this.softCloud(R(60, W - 60), wl - R(-8, 26), R(140, 280), R(18, 38), "rgba(203, 213, 225, 0.11)");
        }
      },

      glowRect(x, y, w, h, color, blur) {
        ctx.save();
        ctx.shadowColor = css(color);
        ctx.shadowBlur = blur || 10;
        ctx.fillStyle = css(color);
        ctx.fillRect(x, y, w, h);
        ctx.restore();
      },

      suspensionBridge(x1, x2, deckY, wl, towerColor, lightColor) {
        needX("suspensionBridge", "x1", x1);
        needX("suspensionBridge", "x2", x2);
        if (x2 - x1 < 80) fail("suspensionBridge", `x2 (${x2}) must be at least 80px right of x1 (${x1})`);
        needY("suspensionBridge", "deckY", deckY);
        needY("suspensionBridge", "wl", wl);
        if (deckY >= wl) fail("suspensionBridge", `deckY (${Math.round(deckY)}) must be ABOVE the waterline wl (${Math.round(wl)}), i.e. smaller`);
        if (wl - deckY < 25) warn(`suspensionBridge: deck is only ${Math.round(wl - deckY)}px above the water, boats will collide with it; use deckY ~ WL - 40`);
        if (deckY - (x2 - x1) * 0.30 < 0) warn(`suspensionBridge: towers rise above the canvas top; shorten the span or lower deckY`);
        setWL("suspensionBridge", wl);
        const span = x2 - x1;
        const p1 = x1 + span * 0.24;
        const p2 = x1 + span * 0.76;
        const topY = deckY - span * 0.30;
        const tc = css(towerColor) || "#14182B";
        const lc = lightColor || "#FBBF24";
        ctx.fillStyle = tc;
        for (const px of [p1, p2]) {
          ctx.fillRect(px - 6, topY, 4, wl - topY);
          ctx.fillRect(px + 2, topY, 4, wl - topY);
          for (const f of [0.15, 0.45, 0.75]) {
            ctx.fillRect(px - 6, topY + (deckY - topY) * f, 12, 3);
          }
          this.glowRect(px - 1, topY - 4, 2, 4, "#F43F5E", 8);
        }
        ctx.fillRect(x1, deckY, span, 4);
        ctx.strokeStyle = "rgba(251, 191, 36, 0.55)";
        ctx.lineWidth = 1.6;
        ctx.beginPath();
        ctx.moveTo(x1, deckY);
        ctx.quadraticCurveTo((x1 + p1) / 2, deckY - 12, p1, topY + 4);
        ctx.quadraticCurveTo((p1 + p2) / 2, deckY - 18, p2, topY + 4);
        ctx.quadraticCurveTo((p2 + x2) / 2, deckY - 12, x2, deckY);
        ctx.stroke();
        ctx.strokeStyle = "rgba(253, 224, 71, 0.25)";
        ctx.lineWidth = 0.8;
        for (let x = p1 + 10; x < p2; x += 10) {
          const t = (x - p1) / (p2 - p1);
          const cy = (1 - t) * (1 - t) * (topY + 4) + 2 * (1 - t) * t * (deckY - 18) + t * t * (topY + 4);
          ctx.beginPath(); ctx.moveTo(x, cy); ctx.lineTo(x, deckY); ctx.stroke();
        }
        for (let x = x1 + 10; x < x2 - 6; x += 16) this.glowRect(x, deckY - 2, 2.5, 2, lc, 6);
      },

      citySkyline(x1, x2, baseY, count, minH, maxH, color, litWindows) {
        needX("citySkyline", "x1", x1);
        needX("citySkyline", "x2", x2);
        needY("citySkyline", "baseY", baseY, H);
        checkGrounded("citySkyline", (x1 + x2) / 2, baseY);
        const n = count || 18;
        const step = (x2 - x1) / n;
        for (let i = 0; i < n; i++) {
          const bw = step * R(0.65, 1.05);
          const bh = R(minH || 24, maxH || 85);
          const bx = x1 + i * step;
          const by = baseY - bh;
          ctx.fillStyle = css(color) || "#0E1024";
          ctx.fillRect(bx, by, bw, bh + 4);
          if (litWindows !== false) {
            for (let wy = by + 6; wy < baseY - 8; wy += 9) {
              for (let wx = bx + 4; wx < bx + bw - 5; wx += 7) {
                if (rng() < 0.32) this.glowRect(wx, wy, 3, 4, rng() < 0.5 ? "#FDE047" : "#FB923C", 5);
              }
            }
          }
        }
      },

      tower(cx, baseY, w, h) {
        needX("tower", "cx", cx);
        needY("tower", "baseY", baseY, H);
        if (baseY - h * 1.5 < 0) warn(`tower: spire (top ~y=${Math.round(baseY - h * 1.5)}) is cut off by the canvas top; reduce h`);
        checkGrounded("tower", cx, baseY);
        const topY = baseY - h;
        const tg = ctx.createLinearGradient(cx - w / 2, 0, cx + w / 2, 0);
        tg.addColorStop(0, "#1E2235"); tg.addColorStop(0.35, "#4A4E69");
        tg.addColorStop(0.75, "#9A7B5B"); tg.addColorStop(1, "#3B3144");
        ctx.fillStyle = tg;
        ctx.fillRect(cx - w / 2, topY, w, h);
        ctx.strokeStyle = "rgba(15, 23, 42, 0.28)";
        ctx.lineWidth = 1;
        for (let y = topY + 26; y < baseY; y += 14) {
          ctx.beginPath(); ctx.moveTo(cx - w / 2, y); ctx.lineTo(cx + w / 2, y); ctx.stroke();
        }
        ctx.fillStyle = "#2A2B42";
        ctx.fillRect(cx - w / 2 - 7, topY + 22, w + 14, 9);
        ctx.fillStyle = "#D97706";
        ctx.fillRect(cx - w / 2 - 5, topY + 22, w + 10, 2);
        for (let i = -2; i <= 2; i++) {
          const wx = cx + i * (w * 0.17) - 2.5, wy = topY + 6;
          ctx.save();
          ctx.shadowColor = "#FBBF24"; ctx.shadowBlur = 12; ctx.fillStyle = "#FEF08A";
          ctx.beginPath();
          ctx.arc(wx + 2.5, wy + 3, 2.5, Math.PI, 0);
          ctx.lineTo(wx + 5, wy + 13); ctx.lineTo(wx, wy + 13); ctx.closePath(); ctx.fill();
          ctx.restore();
        }
        const rg = ctx.createLinearGradient(cx - w * 0.6, topY, cx + w * 0.6, topY);
        rg.addColorStop(0, "#1E293B"); rg.addColorStop(0.65, "#475569"); rg.addColorStop(1, "#0F172A");
        ctx.fillStyle = rg;
        ctx.beginPath();
        ctx.moveTo(cx - w / 2 - 6, topY + 2);
        ctx.lineTo(cx, topY - h * 0.38);
        ctx.lineTo(cx + w / 2 + 6, topY + 2);
        ctx.closePath();
        ctx.fill();
        ctx.strokeStyle = "#FBBF24"; ctx.lineWidth = 2;
        ctx.beginPath(); ctx.moveTo(cx, topY - h * 0.38); ctx.lineTo(cx, topY - h * 0.50); ctx.stroke();
        this.glowRect(cx - 2, topY - h * 0.52, 4, 4, "#FEF08A", 10);
      },

      reflectionColumn(cx, wl, width, height, colorRGB) {
        needX("reflectionColumn", "cx", cx);
        needY("reflectionColumn", "wl", wl);
        setWL("reflectionColumn", wl);
        const col = rgbTriplet("reflectionColumn", colorRGB, "251,191,36");
        const rows = Math.max(8, Math.floor((height || 140) / 6.5));
        for (let i = 0; i < rows; i++) {
          const ry = wl + 6 + i * 6.5;
          const rw = Math.max(6, (width || 36) * (1 - i / (rows * 1.15))) + R(-4, 4);
          const a = Math.max(0.03, 0.28 * (1 - i / rows));
          ctx.fillStyle = `rgba(${col}, ${a.toFixed(2)})`;
          ctx.fillRect(cx - rw / 2 + R(-3, 3), ry, rw, 2.2);
        }
      },

      boat(fx, wl, scale, accentColor) {
        needX("boat", "x", fx);
        needY("boat", "wl", wl);
        if (state.wl != null && wl < state.wl) warn(`boat: y=${Math.round(wl)} is above the waterline (${Math.round(state.wl)}); a boat must sit at y >= WL`);
        const s = scale || 1;
        const fy = wl + 10 * s;
        ctx.save();
        ctx.translate(fx, fy);
        ctx.scale(s, s);
        ctx.strokeStyle = "rgba(186, 230, 253, 0.35)";
        ctx.lineWidth = 1.4;
        ctx.beginPath(); ctx.moveTo(-78, 6); ctx.lineTo(-130, 10); ctx.stroke();
        // contact shadow + water lapping the hull, so the boat sits IN the water, not on it
        const cs = ctx.createRadialGradient(0, 10, 4, 0, 10, 95);
        cs.addColorStop(0, "rgba(2,6,15,0.55)");
        cs.addColorStop(1, "rgba(2,6,15,0)");
        ctx.save(); ctx.scale(1, 0.14); ctx.fillStyle = cs;
        ctx.beginPath(); ctx.arc(0, 10 / 0.14, 95, 0, Math.PI * 2); ctx.fill(); ctx.restore();
        ctx.fillStyle = "#0A1929";
        ctx.beginPath();
        ctx.moveTo(-74, 0); ctx.lineTo(70, 0);
        ctx.quadraticCurveTo(88, 1, 76, 10);
        ctx.lineTo(-66, 10); ctx.closePath(); ctx.fill();
        ctx.fillStyle = "#10253A";
        ctx.beginPath();
        ctx.moveTo(-52, 0); ctx.lineTo(-44, -18); ctx.lineTo(42, -18); ctx.lineTo(58, 0);
        ctx.closePath(); ctx.fill();
        ctx.fillRect(-24, -27, 44, 9);
        this.glowRect(-62, 2, 130, 2.2, accentColor || "#38BDF8", 12);
        this.glowRect(-44, -17, 86, 2, "#FB923C", 10);
        for (let i = 0; i < 8; i++) this.glowRect(-38 + i * 11, -12, 7, 5, "#FEF08A", 8);
        ctx.fillStyle = "rgba(186,230,253,0.18)"; // foam line where the hull meets the water
        ctx.fillRect(-70, 9, 146, 1.4);
        // broken reflection of the lit cabin + hull under the waterline
        for (let i = 0; i < 7; i++) {
          const a = 0.26 * (1 - i / 7);
          ctx.fillStyle = `rgba(254,240,138,${a.toFixed(3)})`;
          ctx.fillRect(-40 + R(-4, 4), 14 + i * 4.2, 84 * (1 - i * 0.08), 1.8);
          ctx.fillStyle = `rgba(10,25,41,${(a * 1.4).toFixed(3)})`;
          ctx.fillRect(-66 + R(-3, 3), 12 + i * 4.2, 138 * (1 - i * 0.1), 1.6);
        }
        ctx.restore();
      },

      pineForest(x1, x2, baseY, count, color) {
        needY("pineForest", "baseY", baseY, H);
        checkGrounded("pineForest", (x1 + x2) / 2, baseY);
        ctx.fillStyle = css(color) || "#0B1320";
        for (let i = 0; i < (count || 25); i++) {
          const tx = R(x1, x2);
          const th = R(22, 52);
          const tw = th * 0.42;
          ctx.beginPath();
          ctx.moveTo(tx, baseY - th);
          ctx.lineTo(tx - tw / 2, baseY + 2);
          ctx.lineTo(tx + tw / 2, baseY + 2);
          ctx.closePath();
          ctx.fill();
        }
      },

      palette(name) {
        const p = PALETTES[name];
        if (!p) fail("palette", `unknown palette "${name}". Use one of: ${Object.keys(PALETTES).join(", ")}`);
        return JSON.parse(JSON.stringify(p));
      },

      // One call for the whole background: sky + horizon glow + stars + sun/moon. Returns the palette.
      preset(name, wl, opts) {
        const p = this.palette(name);
        if (!p) return null;
        needY("preset", "wl", wl);
        setWL("preset", wl);
        const o = opts || {};
        this.skyGradient(p.sky, wl);
        const gx = o.sunX != null ? o.sunX : W * 0.68;
        const hg = ctx.createRadialGradient(gx, wl, 10, gx, wl, W * 0.55);
        hg.addColorStop(0, p.glow);
        hg.addColorStop(1, "rgba(0,0,0,0)");
        ctx.fillStyle = hg;
        ctx.fillRect(0, 0, W, wl);
        if (p.stars) this.stars(p.stars, wl * 0.55);
        if (p.moon && o.moon !== false) this.crescentMoon(o.moonX || W * 0.8, o.moonY || wl * 0.25, o.moonR || 26);
        if (p.sun && o.sun !== false) {
          const sy = o.sunY != null ? o.sunY : wl - (wl * 0.85) * p.sun.height - 30;
          this.sun(gx, Math.max(40, sy), o.sunR || 34, p.sun.color);
        }
        return p;
      },

      sun(cx, cy, r, color) {
        needX("sun", "cx", cx);
        needY("sun", "cy", cy);
        const c = css(color) || "#FFE8B0";
        const halo = ctx.createRadialGradient(cx, cy, r * 0.6, cx, cy, r * 5);
        halo.addColorStop(0, "rgba(255,236,190,0.55)");
        halo.addColorStop(0.35, "rgba(255,200,140,0.18)");
        halo.addColorStop(1, "rgba(255,200,140,0)");
        ctx.fillStyle = halo;
        ctx.beginPath(); ctx.arc(cx, cy, r * 5, 0, Math.PI * 2); ctx.fill();
        const disc = ctx.createRadialGradient(cx - r * 0.3, cy - r * 0.3, r * 0.1, cx, cy, r);
        disc.addColorStop(0, "#FFFFFF");
        disc.addColorStop(1, c);
        ctx.save();
        ctx.shadowColor = c; ctx.shadowBlur = r * 1.2;
        ctx.fillStyle = disc;
        ctx.beginPath(); ctx.arc(cx, cy, r, 0, Math.PI * 2); ctx.fill();
        ctx.restore();
      },

      // Jagged ridge (not smooth hills) with optional snow caps. Registers itself as ground.
      mountains(x1, x2, baseY, peaks, minH, maxH, color, snowColor) {
        needX("mountains", "x1", x1);
        needX("mountains", "x2", x2);
        needY("mountains", "baseY", baseY, H);
        const n = Math.max(1, peaks || 4);
        const lo = minH || 60, hi = maxH || 160;
        if (baseY - hi < 0) warn(`mountains: peaks (baseY - maxH = ${Math.round(baseY - hi)}) go above the canvas top; lower maxH`);
        const step = (x2 - x1) / n;
        const pts = [[x1, baseY - R(lo * 0.3, lo * 0.6)]];
        const tops = [];
        for (let i = 0; i < n; i++) {
          const px = x1 + step * (i + R(0.35, 0.65));
          const py = baseY - R(lo, hi);
          pts.push([px - step * R(0.18, 0.28), py + R(18, 40)], [px - step * 0.06, py + R(4, 12)], [px, py]);
          tops.push([px, py]);
          pts.push([px + step * R(0.08, 0.16), py + R(10, 24)], [x1 + step * (i + 1), baseY - R(lo * 0.25, lo * 0.6)]);
        }
        const g = ctx.createLinearGradient(0, baseY - hi, 0, baseY);
        g.addColorStop(0, css(color) || "#3E2F63");
        g.addColorStop(1, css(color) || "#3E2F63");
        ctx.fillStyle = g;
        ctx.beginPath();
        ctx.moveTo(x1, baseY);
        pts.forEach(([x, y]) => ctx.lineTo(x, y));
        ctx.lineTo(x2, baseY);
        ctx.closePath();
        ctx.fill();
        // soft shading on one face of each peak (light from the left)
        ctx.fillStyle = "rgba(0,0,0,0.16)";
        for (const [px, py] of tops) {
          const h = baseY - py;
          ctx.beginPath(); ctx.moveTo(px, py); ctx.lineTo(px + h * 0.55, baseY); ctx.lineTo(px + h * 0.05, baseY); ctx.closePath(); ctx.fill();
        }
        if (snowColor) {
          ctx.fillStyle = css(snowColor);
          for (const [px, py] of tops) {
            const d = (baseY - py) * 0.22;
            ctx.beginPath();
            ctx.moveTo(px, py);
            ctx.lineTo(px + d * 0.62, py + d);
            ctx.lineTo(px + d * 0.25, py + d * 0.78);
            ctx.lineTo(px, py + d * 1.05);
            ctx.lineTo(px - d * 0.3, py + d * 0.8);
            ctx.lineTo(px - d * 0.6, py + d);
            ctx.closePath(); ctx.fill();
          }
        }
        state.ground.push(pts.slice().sort((a, b) => a[0] - b[0]));
        return tops;
      },

      // Layered desert dunes from baseY down to the bottom of the canvas. Registers ground.
      dunes(baseY, count, topColor, bottomColor) {
        needY("dunes", "baseY", baseY);
        const n = count || 3;
        const band = (H - baseY) / n;
        ctx.fillStyle = css(topColor) || "#E9B872"; // base fill: no gaps under the first wave
        ctx.fillRect(0, baseY, W, H - baseY);
        for (let i = 0; i < n; i++) {
          const y0 = baseY + i * band * 0.85;
          const amp = R(10, 26), freq = R(1.2, 2.2), ph = R(0, Math.PI * 2);
          const pts = [];
          for (let x = 0; x <= W; x += 20) pts.push([x, y0 + Math.sin(x / W * Math.PI * freq + ph) * amp]);
          const g = ctx.createLinearGradient(0, y0 - amp, 0, H);
          g.addColorStop(0, css(topColor) || "#E9B872");
          g.addColorStop(1, css(bottomColor) || "#B5643C");
          ctx.fillStyle = g;
          ctx.globalAlpha = 0.75 + 0.25 * (i / Math.max(1, n - 1));
          ctx.beginPath();
          ctx.moveTo(0, H);
          pts.forEach(([x, y]) => ctx.lineTo(x, y));
          ctx.lineTo(W, H);
          ctx.closePath(); ctx.fill();
          ctx.globalAlpha = 1;
          if (i === 0) state.ground.push(pts);
        }
      },

      birds(count, x1, x2, y1, y2, color) {
        ctx.strokeStyle = css(color) || "rgba(20,20,35,0.7)";
        ctx.lineCap = "round";
        for (let i = 0; i < (count || 7); i++) {
          const x = R(x1 || W * 0.2, x2 || W * 0.6), y = R(y1 || H * 0.15, y2 || H * 0.35), s = R(4, 9);
          ctx.lineWidth = s * 0.28;
          ctx.beginPath();
          ctx.moveTo(x - s, y - s * 0.35);
          ctx.quadraticCurveTo(x - s * 0.45, y - s * 0.6, x, y);
          ctx.quadraticCurveTo(x + s * 0.45, y - s * 0.6, x + s, y - s * 0.35);
          ctx.stroke();
        }
      },

      snowfall(count, color) {
        for (let i = 0; i < (count || 160); i++) {
          const r = R(0.6, 2.4);
          ctx.fillStyle = css(color) || `rgba(255,255,255,${R(0.35, 0.9).toFixed(2)})`;
          ctx.beginPath(); ctx.arc(R(0, W), R(0, H), r, 0, Math.PI * 2); ctx.fill();
        }
      },

      // Small wooden cabin with a lit window and chimney smoke, sitting on baseY.
      cabin(cx, baseY, w, h, lit) {
        needX("cabin", "cx", cx);
        needY("cabin", "baseY", baseY, H);
        checkGrounded("cabin", cx, baseY);
        const bw = w || 60, bh = h || 40;
        const x = cx - bw / 2, y = baseY - bh;
        const wood = ctx.createLinearGradient(x, 0, x + bw, 0);
        wood.addColorStop(0, "#5B3A29"); wood.addColorStop(1, "#2E1D15");
        ctx.fillStyle = wood;
        ctx.fillRect(x, y, bw, bh + 2);
        ctx.strokeStyle = "rgba(0,0,0,0.25)"; ctx.lineWidth = 1;
        for (let ly = y + 6; ly < baseY; ly += 6) { ctx.beginPath(); ctx.moveTo(x, ly); ctx.lineTo(x + bw, ly); ctx.stroke(); }
        ctx.fillStyle = "#3A2A2A";
        ctx.fillRect(x + bw * 0.68, y - bh * 0.55, bw * 0.12, bh * 0.5);
        ctx.fillStyle = "#24191A";
        ctx.beginPath(); ctx.moveTo(x - bw * 0.12, y + 2); ctx.lineTo(cx, y - bh * 0.7); ctx.lineTo(x + bw * 1.12, y + 2); ctx.closePath(); ctx.fill();
        if (lit !== false) {
          this.glowRect(x + bw * 0.18, y + bh * 0.35, bw * 0.22, bh * 0.3, "#FDE68A", 14);
          this.glowRect(x + bw * 0.58, y + bh * 0.35, bw * 0.22, bh * 0.3, "#FBBF24", 14);
        }
        for (let i = 0; i < 4; i++) this.softCloud(x + bw * 0.74 + i * 6, y - bh * 0.7 - i * 14, 10 + i * 5, 7 + i * 3, "rgba(220,220,230,0.18)");
      },

      glassCard(x, y, w, h, radius) {
        const r = radius || 14;
        ctx.save();
        ctx.fillStyle = "rgba(10, 18, 36, 0.62)";
        ctx.strokeStyle = "rgba(255, 255, 255, 0.18)";
        ctx.lineWidth = 1.2;
        ctx.beginPath();
        ctx.roundRect(x, y, w, h, r);
        ctx.fill();
        ctx.stroke();
        ctx.restore();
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
