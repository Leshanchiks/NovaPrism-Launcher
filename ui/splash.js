/**
 * Ultra-smooth 60-144fps Canvas Startup Splash for NovaPrism Launcher
 * Phases: Gray scattered stripes -> Seamless Prism assembly -> Color gradient bloom -> White shockwave reveal
 */
(function () {
  "use strict";

  const el = document.getElementById("splash-intro");
  const canvas = document.getElementById("splash-canvas");

  let resolveDone;
  let resolveDomReady;
  window.__splashDonePromise = new Promise((r) => { resolveDone = r; });
  const domReadyPromise = new Promise((r) => { resolveDomReady = r; });
  window.__notifyBootDomReady = () => resolveDomReady();

  if (!el || !canvas) {
    document.body.dataset.boot = "ready";
    resolveDone();
    return;
  }

  let finished = false;
  let skipped = false;

  const finishAll = () => {
    if (finished) return;
    finished = true;
    document.body.dataset.boot = "ready";
    if (el.isConnected) el.remove();
    resolveDone();
  };

  window.__skipStartupSplash = () => {
    if (finished || skipped) return;
    skipped = true;
    document.body.dataset.boot = "ready";
    el.classList.add("skip");
    setTimeout(finishAll, 180);
  };
  el.addEventListener("click", window.__skipStartupSplash);

  // Exact geometry of novaprism.svg (0..32 space, center 16,16)
  const STRIPES = [
    { x1: 16, y1: 3.5, x2: 28, y2: 10.5, w: 2.3, dx: 24, dy: -32, rot: 0.55 },
    { x1: 28, y1: 10.5, x2: 28, y2: 21.5, w: 2.3, dx: 38, dy: 4, rot: -0.45 },
    { x1: 28, y1: 21.5, x2: 16, y2: 28.5, w: 2.3, dx: 24, dy: 34, rot: 0.50 },
    { x1: 16, y1: 28.5, x2: 4, y2: 21.5, w: 2.3, dx: -24, dy: 34, rot: -0.50 },
    { x1: 4, y1: 21.5, x2: 4, y2: 10.5, w: 2.3, dx: -38, dy: 4, rot: 0.45 },
    { x1: 4, y1: 10.5, x2: 16, y2: 3.5, w: 2.3, dx: -24, dy: -32, rot: -0.55 },
    { x1: 16, y1: 3.5, x2: 16, y2: 16, w: 1.5, dx: 0, dy: -28, rot: 0.25 },
    { x1: 16, y1: 16, x2: 28, y2: 10.5, w: 1.5, dx: 28, dy: -12, rot: -0.35 },
    { x1: 16, y1: 16, x2: 4, y2: 10.5, w: 1.5, dx: -28, dy: -12, rot: 0.35 },
    { x1: 16, y1: 16, x2: 16, y2: 28.5, w: 1.5, dx: 0, dy: 28, rot: -0.25 },
  ];

  const easeOutQuint = (t) => 1 - Math.pow(1 - t, 5);
  const easeOutCubic = (t) => 1 - Math.pow(1 - t, 3);
  const easeInOutCubic = (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
  const clamp01 = (v) => (v < 0 ? 0 : v > 1 ? 1 : v);

  function resizeCanvas() {
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const w = window.innerWidth || 1260;
    const h = window.innerHeight || 780;
    canvas.width = Math.round(w * dpr);
    canvas.height = Math.round(h * dpr);
    const ctx = canvas.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    return { w, h, ctx };
  }

  let { w: W, h: H, ctx } = resizeCanvas();
  ctx.fillStyle = "#090c12";
  ctx.fillRect(0, 0, W, H);
  window.addEventListener("resize", () => {
    if (!finished) ({ w: W, h: H, ctx } = resizeCanvas());
  });

  // Wait until DOM layout for main app is finished in the background, plus a quiet frame gap
  const startSafety = setTimeout(() => resolveDomReady(), 2500);

  domReadyPromise.then(() => {
    clearTimeout(startSafety);
    if (finished || skipped) return;

    // Wait 140ms so any remaining initApp microtasks finish completely before frame 0
    setTimeout(() => {
      if (finished || skipped) return;
      ({ w: W, h: H, ctx } = resizeCanvas());

      // Pre-warm DirectWrite font atlas and gradient before frame 0
      ctx.save();
      ctx.font = '700 11px "Segoe UI Variable", "Segoe UI", sans-serif';
      ctx.fillStyle = "rgba(0,0,0,0.01)";
      ctx.fillText("N O V A P R I S M", -500, -500);
      ctx.restore();

      const TOTAL_MS = 1780;
      let tStart = 0;

      function drawFrame(now) {
        if (finished || skipped) return;
        if (!tStart) tStart = now;
        const elapsed = now - tStart;
        const t = clamp01(elapsed / TOTAL_MS);

        // Backdrop fades smoothly during the white shockwave (t: 0.72 -> 1.0)
        const backdropAlpha = t < 0.72 ? 1 : 1 - easeInOutCubic((t - 0.72) / 0.28);
        if (t >= 0.72 && document.body.dataset.boot !== "ready") {
          document.body.dataset.boot = "ready";
        }

        ctx.clearRect(0, 0, W, H);
        if (backdropAlpha > 0.005) {
          ctx.fillStyle = `rgba(9, 12, 18, ${backdropAlpha.toFixed(4)})`;
          ctx.fillRect(0, 0, W, H);
        }

        const cx = W * 0.5;
        const cy = H * 0.48;
        const unit = 3.7; // 32 * 3.7 = ~118px prism

        // Subtle pulse scale: rises calmly during color bloom, expands into wave
        let logoScale = 0.94;
        if (t < 0.55) {
          logoScale = 0.94 + 0.06 * easeOutCubic(t / 0.55);
        } else if (t < 0.76) {
          logoScale = 1.0 + 0.06 * easeInOutCubic((t - 0.55) / 0.21);
        } else {
          logoScale = 1.06 + 0.34 * easeOutCubic((t - 0.76) / 0.24);
        }

        // Phase 1: Gray stripes fly in and assemble (0.00 -> 0.48)
        const grayIn = clamp01(t / 0.14);
        const assemble = easeOutQuint(clamp01(t / 0.46));
        const grayOut = t < 0.48 ? 1 : 1 - easeInOutCubic(clamp01((t - 0.48) / 0.18));
        const grayAlpha = grayIn * grayOut;

        if (grayAlpha > 0.01) {
          ctx.save();
          ctx.translate(cx, cy);
          ctx.scale(logoScale * unit, logoScale * unit);
          ctx.strokeStyle = `rgba(148, 163, 184, ${grayAlpha.toFixed(3)})`;
          ctx.lineCap = "round";

          for (let i = 0; i < STRIPES.length; i++) {
            const s = STRIPES[i];
            const mx = (s.x1 + s.x2) * 0.5 - 16;
            const my = (s.y1 + s.y2) * 0.5 - 16;
            const hx = (s.x2 - s.x1) * 0.5;
            const hy = (s.y2 - s.y1) * 0.5;
            const inv = 1 - assemble;

            ctx.save();
            ctx.translate(mx + s.dx * inv, my + s.dy * inv);
            ctx.rotate(s.rot * inv);
            ctx.lineWidth = s.w;
            ctx.beginPath();
            ctx.moveTo(-hx, -hy);
            ctx.lineTo(hx, hy);
            ctx.stroke();
            ctx.restore();
          }
          ctx.restore();
        }

        // Phase 2: Colored Prism bloom (0.40 -> 0.84)
        const colorIn = easeInOutCubic(clamp01((t - 0.38) / 0.22));
        const colorOut = t < 0.68 ? 1 : 1 - easeOutCubic(clamp01((t - 0.68) / 0.18));
        const colorAlpha = colorIn * colorOut;

        if (colorAlpha > 0.01) {
          ctx.save();
          ctx.translate(cx, cy);
          ctx.scale(logoScale * unit, logoScale * unit);
          ctx.translate(-16, -16);
          ctx.globalAlpha = colorAlpha;

          // Fill polygon
          ctx.beginPath();
          ctx.moveTo(16, 3.5);
          ctx.lineTo(28, 10.5);
          ctx.lineTo(28, 21.5);
          ctx.lineTo(16, 28.5);
          ctx.lineTo(4, 21.5);
          ctx.lineTo(4, 10.5);
          ctx.closePath();

          const fillGrad = ctx.createLinearGradient(3, 3, 29, 29);
          fillGrad.addColorStop(0, "rgba(52, 211, 153, 0.36)");
          fillGrad.addColorStop(1, "rgba(139, 92, 246, 0.28)");
          ctx.fillStyle = fillGrad;
          ctx.fill();

          const strokeGrad = ctx.createLinearGradient(3, 3, 29, 29);
          strokeGrad.addColorStop(0, "#6ee7b7");
          strokeGrad.addColorStop(0.5, "#38bdf8");
          strokeGrad.addColorStop(1, "#a78bfa");
          ctx.strokeStyle = strokeGrad;
          ctx.lineWidth = 2.3;
          ctx.lineJoin = "round";
          ctx.stroke();

          // Inner facets
          ctx.strokeStyle = "rgba(255, 255, 255, 0.65)";
          ctx.lineWidth = 1.5;
          ctx.lineCap = "round";
          ctx.beginPath();
          ctx.moveTo(16, 3.5);
          ctx.lineTo(16, 16);
          ctx.lineTo(28, 10.5);
          ctx.moveTo(16, 16);
          ctx.lineTo(4, 10.5);
          ctx.moveTo(16, 16);
          ctx.lineTo(16, 28.5);
          ctx.stroke();

          ctx.restore();
        }

        // Wordmark NOVAPRISM
        const textIn = easeOutCubic(clamp01((t - 0.32) / 0.20));
        const textOut = t < 0.64 ? 1 : 1 - easeOutCubic(clamp01((t - 0.64) / 0.20));
        const textAlpha = textIn * textOut;
        if (textAlpha > 0.01) {
          ctx.save();
          ctx.fillStyle = `rgba(241, 245, 249, ${(textAlpha * 0.88).toFixed(3)})`;
          ctx.font = '700 11px "Segoe UI Variable", "Segoe UI", sans-serif';
          ctx.textAlign = "center";
          const ty = cy + 78 - textIn * 4;
          ctx.fillText("N O V A P R I S M", cx, ty);
          ctx.restore();
        }

        // Phase 3: White Wave Explosion (0.60 -> 0.98)
        if (t >= 0.60) {
          const wt = clamp01((t - 0.60) / 0.38);
          const ew = easeOutCubic(wt);

          // Core white bloom
          const coreAlpha = wt < 0.22 ? wt / 0.22 : 1 - easeOutCubic((wt - 0.22) / 0.78);
          const coreR = 24 + ew * Math.max(W, H) * 0.42;
          if (coreAlpha > 0.01) {
            const rad = ctx.createRadialGradient(cx, cy, 0, cx, cy, coreR);
            rad.addColorStop(0, `rgba(255, 255, 255, ${(coreAlpha * 0.9).toFixed(3)})`);
            rad.addColorStop(0.32, `rgba(255, 255, 255, ${(coreAlpha * 0.32).toFixed(3)})`);
            rad.addColorStop(1, "rgba(255, 255, 255, 0)");
            ctx.fillStyle = rad;
            ctx.beginPath();
            ctx.arc(cx, cy, coreR, 0, Math.PI * 2);
            ctx.fill();
          }

          // Crisp expanding white wave ring
          const ringAlpha = wt < 0.16 ? wt / 0.16 : 1 - easeOutCubic((wt - 0.16) / 0.84);
          const ringR = 32 + ew * Math.max(W, H) * 0.56;
          if (ringAlpha > 0.01) {
            ctx.save();
            ctx.strokeStyle = `rgba(255, 255, 255, ${(ringAlpha * 0.95).toFixed(3)})`;
            ctx.lineWidth = Math.max(1.2, 4.2 * (1 - wt * 0.7));
            ctx.beginPath();
            ctx.arc(cx, cy, ringR, 0, Math.PI * 2);
            ctx.stroke();
            ctx.restore();
          }
        }

        if (t < 1) {
          requestAnimationFrame(drawFrame);
        } else {
          finishAll();
        }
      }

      requestAnimationFrame(drawFrame);
    }, 140);
  });
})();
