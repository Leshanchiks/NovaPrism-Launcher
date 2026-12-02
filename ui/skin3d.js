/**
 * Lightweight zero-dependency HTML5 Canvas 3D Minecraft Skin Viewer
 * Author: Levas_Ananas (NovaPrism Launcher)
 */
(function () {
  "use strict";

  const _skinCache = new Map();

  function loadSkinImage(src) {
    if (!src) return Promise.resolve(null);
    if (_skinCache.has(src)) return _skinCache.get(src);
    const p = new Promise((resolve) => {
      const img = new Image();
      img.onload = () => resolve(img);
      img.onerror = () => resolve(null);
      img.src = src;
    });
    _skinCache.set(src, p);
    return p;
  }

  /** Build default Steve texture canvas if account has no custom/remote skin yet. */
  function createFallbackSkinCanvas() {
    const c = document.createElement("canvas");
    c.width = 64;
    c.height = 64;
    const ctx = c.getContext("2d");
    // Face
    ctx.fillStyle = "#c89d7c";
    ctx.fillRect(0, 0, 64, 64);
    // Hair
    ctx.fillStyle = "#3f2a1d";
    ctx.fillRect(0, 0, 32, 10);
    ctx.fillRect(8, 8, 8, 2);
    // Eyes
    ctx.fillStyle = "#ffffff";
    ctx.fillRect(9, 11, 2, 1);
    ctx.fillRect(13, 11, 2, 1);
    ctx.fillStyle = "#4d59ff";
    ctx.fillRect(10, 11, 1, 1);
    ctx.fillRect(13, 11, 1, 1);
    // Mouth/Nose
    ctx.fillStyle = "#9d6a50";
    ctx.fillRect(11, 12, 2, 1);
    ctx.fillStyle = "#6c3f2e";
    ctx.fillRect(10, 14, 4, 1);
    // Shirt (teal)
    ctx.fillStyle = "#16a39a";
    ctx.fillRect(16, 16, 24, 16);
    ctx.fillRect(40, 16, 16, 10);
    // Pants (indigo)
    ctx.fillStyle = "#312e81";
    ctx.fillRect(0, 16, 16, 16);
    return c;
  }

  function createBoxFaces(w, h, d, uv, texH, expand = 0) {
    const hw = w / 2 + expand;
    const hh = h / 2 + expand;
    const hd = d / 2 + expand;
    // Standard MC 64x64 & 64x32 box UV unwrap
    const { u, v } = uv;
    const old64x32 = texH === 32;
    const fixV = (y) => (old64x32 ? Math.min(texH, y) : y);
    return [
      { // Front (+Z)
        pts: [[-hw, -hh, hd], [hw, -hh, hd], [hw, hh, hd], [-hw, hh, hd]],
        uv: [u + d, fixV(v + d), w, h],
        shade: 1.0,
      },
      { // Back (-Z)
        pts: [[hw, -hh, -hd], [-hw, -hh, -hd], [-hw, hh, -hd], [hw, hh, -hd]],
        uv: [u + d + w + d, fixV(v + d), w, h],
        shade: 0.72,
      },
      { // Right (+X viewer left, MC right)
        pts: [[hw, -hh, hd], [hw, -hh, -hd], [hw, hh, -hd], [hw, hh, hd]],
        uv: [u + d + w, fixV(v + d), d, h],
        shade: 0.86,
      },
      { // Left (-X)
        pts: [[-hw, -hh, -hd], [-hw, -hh, hd], [-hw, hh, hd], [-hw, hh, -hd]],
        uv: [u, fixV(v + d), d, h],
        shade: 0.82,
      },
      { // Top (+Y up -> in screen coords -Y is up, so -hh is top)
        pts: [[-hw, -hh, -hd], [hw, -hh, -hd], [hw, -hh, hd], [-hw, -hh, hd]],
        uv: [u + d, fixV(v), w, d],
        shade: 0.96,
      },
      { // Bottom (-Y down -> +hh)
        pts: [[-hw, hh, hd], [hw, hh, hd], [hw, hh, -hd], [-hw, hh, -hd]],
        uv: [u + d + w, fixV(v), w, d],
        shade: 0.65,
      },
    ];
  }

  function rotPoint(p, cx, cy, cz, armAngleX, legAngleX, yaw, pitch) {
    // Local rotation around X for arm/leg swing
    let [x, y, z] = p;
    if (armAngleX) {
      const ca = Math.cos(armAngleX);
      const sa = Math.sin(armAngleX);
      const ny = y * ca - z * sa;
      const nz = y * sa + z * ca;
      y = ny;
      z = nz;
    }
    x += cx;
    y += cy;
    z += cz;

    // Model yaw (around Y)
    const cyaw = Math.cos(yaw);
    const syaw = Math.sin(yaw);
    const rx = x * cyaw + z * syaw;
    const rz = -x * syaw + z * cyaw;

    // Model pitch (around X)
    const cp = Math.cos(pitch);
    const sp = Math.sin(pitch);
    const ry = y * cp - rz * sp;
    const fz = y * sp + rz * cp;

    return [rx, ry, fz];
  }

  /**
   * Draw affine textured triangle from src (canvas/img) UV rect to screen triangle.
   */
  function drawTexturedTri(ctx, img, sx0, sy0, sx1, sy1, sx2, sy2, uvRect, triIdx) {
    const [ux, uy, uw, uh] = uvRect;
    let u0, v0, u1, v1, u2, v2;
    if (triIdx === 0) {
      u0 = ux; v0 = uy;
      u1 = ux + uw; v1 = uy;
      u2 = ux + uw; v2 = uy + uh;
    } else {
      u0 = ux; v0 = uy;
      u1 = ux + uw; v1 = uy + uh;
      u2 = ux; v2 = uy + uh;
    }

    const denom = u0 * (v1 - v2) - v0 * (u1 - u2) + (u1 * v2 - v1 * u2);
    if (Math.abs(denom) < 1e-4) return;

    const a = (sx0 * (v1 - v2) - v0 * (sx1 - sx2) + (sx1 * v2 - v1 * sx2)) / denom;
    const b = (sy0 * (v1 - v2) - v0 * (sy1 - sy2) + (sy1 * v2 - v1 * sy2)) / denom;
    const c = (u0 * (sx1 - sx2) - sx0 * (u1 - u2) + (u1 * sx2 - sx1 * u2)) / denom;
    const d = (u0 * (sy1 - sy2) - sy0 * (u1 - u2) + (u1 * sy2 - sy1 * u2)) / denom;
    const e = (u0 * (v1 * sx2 - sx1 * v2) - v0 * (u1 * sx2 - sx1 * u2) + sx0 * (u1 * v2 - v1 * u2)) / denom;
    const f = (u0 * (v1 * sy2 - sy1 * v2) - v0 * (u1 * sy2 - sy1 * u2) + sy0 * (u1 * v2 - v1 * u2)) / denom;

    ctx.save();
    ctx.beginPath();
    ctx.moveTo(sx0, sy0);
    ctx.lineTo(sx1, sy1);
    ctx.lineTo(sx2, sy2);
    ctx.closePath();
    ctx.clip();
    ctx.transform(a, b, c, d, e, f);
    ctx.drawImage(img, 0, 0);
    ctx.restore();
  }

  function renderSkinFrame(canvas, img, yaw, pitch, walkPhase) {
    const ctx = canvas.getContext("2d");
    const W = canvas.width;
    const H = canvas.height;
    ctx.clearRect(0, 0, W, H);
    ctx.imageSmoothingEnabled = false;

    const texH = img.height || 64;
    const scale = Math.min(W, H) / 38;
    const dist = 90;

    const swing = Math.sin(walkPhase) * 0.22;
    const parts = [
      // Head & Hat
      { cx: 0, cy: -10, cz: 0, rot: 0, faces: createBoxFaces(8, 8, 8, { u: 0, v: 0 }, texH) },
      { cx: 0, cy: -10, cz: 0, rot: 0, faces: createBoxFaces(8, 8, 8, { u: 32, v: 0 }, texH, 0.45), overlay: true },
      // Torso
      { cx: 0, cy: 0, cz: 0, rot: 0, faces: createBoxFaces(8, 12, 4, { u: 16, v: 16 }, texH) },
      // Right Arm & Left Arm
      { cx: -6, cy: 0, cz: 0, rot: swing, faces: createBoxFaces(4, 12, 4, { u: 40, v: 16 }, texH) },
      { cx: 6, cy: 0, cz: 0, rot: -swing, faces: createBoxFaces(4, 12, 4, { u: texH >= 64 ? 32 : 40, v: texH >= 64 ? 48 : 16 }, texH) },
      // Right Leg & Left Leg
      { cx: -2, cy: 12, cz: 0, rot: -swing * 0.85, faces: createBoxFaces(4, 12, 4, { u: 0, v: 16 }, texH) },
      { cx: 2, cy: 12, cz: 0, rot: swing * 0.85, faces: createBoxFaces(4, 12, 4, { u: texH >= 64 ? 16 : 0, v: texH >= 64 ? 48 : 16 }, texH) },
    ];

    if (texH >= 64) {
      parts.push({ cx: 0, cy: 0, cz: 0, rot: 0, faces: createBoxFaces(8, 12, 4, { u: 16, v: 32 }, texH, 0.3), overlay: true });
    }

    const projected = [];
    for (const part of parts) {
      for (const face of part.faces) {
        const tPts = face.pts.map((p) => rotPoint(p, part.cx, part.cy, part.cz, part.rot, 0, yaw, pitch));
        // Backface cull in view space (camera at +Z looking toward -Z)
        const ax = tPts[1][0] - tPts[0][0];
        const ay = tPts[1][1] - tPts[0][1];
        const bx = tPts[2][0] - tPts[0][0];
        const by = tPts[2][1] - tPts[0][1];
        const crossZ = ax * by - ay * bx;
        if (!part.overlay && crossZ <= 0) continue;

        const zAvg = (tPts[0][2] + tPts[1][2] + tPts[2][2] + tPts[3][2]) / 4 + (part.overlay ? 0.25 : 0);
        const sPts = tPts.map(([x, y, z]) => {
          const persp = dist / (dist - z);
          return [W / 2 + x * scale * persp, H * 0.49 + y * scale * persp];
        });
        projected.push({ z: zAvg, sPts, uv: face.uv, shade: face.shade });
      }
    }

    projected.sort((a, b) => a.z - b.z);

    for (const q of projected) {
      const [p0, p1, p2, p3] = q.sPts;
      // Slightly inflate triangles by 0.35px toward centroid to avoid hairline seams
      const cx = (p0[0] + p1[0] + p2[0] + p3[0]) * 0.25;
      const cy = (p0[1] + p1[1] + p2[1] + p3[1]) * 0.25;
      const pad = (pt) => {
        const dx = pt[0] - cx;
        const dy = pt[1] - cy;
        const len = Math.hypot(dx, dy) || 1;
        return [pt[0] + (dx / len) * 0.35, pt[1] + (dy / len) * 0.35];
      };
      const a = pad(p0), b = pad(p1), c = pad(p2), d = pad(p3);
      drawTexturedTri(ctx, img, a[0], a[1], b[0], b[1], c[0], c[1], q.uv, 0);
      drawTexturedTri(ctx, img, a[0], a[1], c[0], c[1], d[0], d[1], q.uv, 1);

      if (q.shade < 0.99) {
        ctx.save();
        ctx.beginPath();
        ctx.moveTo(p0[0], p0[1]);
        ctx.lineTo(p1[0], p1[1]);
        ctx.lineTo(p2[0], p2[1]);
        ctx.lineTo(p3[0], p3[1]);
        ctx.closePath();
        ctx.fillStyle = `rgba(0,0,0,${(1 - q.shade) * 0.45})`;
        ctx.fill();
        ctx.restore();
      }
    }
  }

  window.mountSkin3D = async function mountSkin3D(canvas, skinSrc) {
    if (!canvas) return;
    let img = await loadSkinImage(skinSrc);
    if (!img) img = createFallbackSkinCanvas();

    let yaw = 0.42;
    let pitch = -0.14;
    let walkPhase = 0.35;
    let dragging = false;
    let lastX = 0;
    let lastY = 0;
    let hovering = false;
    let rafId = null;

    const draw = () => renderSkinFrame(canvas, img, yaw, pitch, walkPhase);
    draw();

    const tick = () => {
      if (!document.body.contains(canvas)) {
        rafId = null;
        return;
      }
      if (dragging || hovering) {
        if (!dragging && hovering) {
          walkPhase += 0.055;
          yaw += 0.012;
        }
        draw();
        rafId = requestAnimationFrame(tick);
      } else {
        rafId = null;
      }
    };

    const ensureLoop = () => {
      if (!rafId) rafId = requestAnimationFrame(tick);
    };

    canvas.addEventListener("pointerenter", () => {
      hovering = true;
      ensureLoop();
    });
    canvas.addEventListener("pointerleave", () => {
      hovering = false;
    });
    canvas.addEventListener("pointerdown", (e) => {
      dragging = true;
      lastX = e.clientX;
      lastY = e.clientY;
      canvas.setPointerCapture(e.pointerId);
      ensureLoop();
    });
    canvas.addEventListener("pointermove", (e) => {
      if (!dragging) return;
      yaw += (e.clientX - lastX) * 0.02;
      pitch = Math.max(-0.7, Math.min(0.7, pitch + (e.clientY - lastY) * 0.015));
      lastX = e.clientX;
      lastY = e.clientY;
    });
    canvas.addEventListener("pointerup", () => {
      dragging = false;
    });
    canvas.addEventListener("pointercancel", () => {
      dragging = false;
    });
  };
})();
