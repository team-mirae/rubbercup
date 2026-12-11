# SPDX-FileCopyrightText: 2026 Mirae Research
# SPDX-License-Identifier: Apache-2.0
"""Minimal headless renderer: tessellate build123d shapes, orthographic
projection, z-buffer, flat shading. numpy + Pillow only (BSD / MIT-CMU)."""
from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw

PALETTE = {
    "housing": (150, 186, 210),
    "housing2": (196, 216, 230),
    "slider": (232, 185, 35),
    "dome": (158, 216, 184),
    "spring": (70, 117, 153),
    "metal": (200, 140, 60),
    "metal2": (214, 64, 69),
    "magnet": (214, 64, 69),
    "plate": (120, 120, 120),
    "pcb": (40, 110, 70),
}


def _mesh(shape, tol=0.02):
    verts, tris = shape.tessellate(tol, 0.2)
    v = np.array([[p.X, p.Y, p.Z] for p in verts], dtype=np.float64)
    t = np.array(tris, dtype=np.int64)
    return v, t


def _basis(view, up):
    f = np.asarray(view, float)
    f /= np.linalg.norm(f)                 # direction the camera looks along
    u = np.asarray(up, float)
    r = np.cross(f, u)
    r /= np.linalg.norm(r)
    u = np.cross(r, f)
    return r, u, f


def render(items, view=(-1, -1.2, -0.9), up=(0, 0, 1), size=(900, 700),
           scale=None, center=None, light=None, title=None,
           bg=(250, 252, 252)):
    """items: list of (shape, colour key or rgb). Returns a PIL image."""
    r, u, f = _basis(view, up)
    meshes = []
    for shape, col in items:
        if shape is None:
            continue
        v, t = _mesh(shape)
        if len(t) == 0:
            continue
        rgb = PALETTE.get(col, col) if isinstance(col, str) else col
        meshes.append((v, t, np.array(rgb, float)))
    allv = np.vstack([m[0] for m in meshes])
    sx, sy = allv @ r, allv @ u
    W, H = size
    if center is None:
        center = ((sx.min() + sx.max()) / 2, (sy.min() + sy.max()) / 2)
    if scale is None:
        scale = 0.88 * min(W / (sx.max() - sx.min()), H / (sy.max() - sy.min()))
    zbuf = np.full((H, W), np.inf)
    img = np.empty((H, W, 3))
    img[:] = bg
    # default key light: from the camera, raised and to the left
    L = -f * 0.8 + u * 0.55 - r * 0.3 if light is None else -np.asarray(light, float)
    L = L / np.linalg.norm(L)
    for v, t, rgb in meshes:
        px = (v @ r - center[0]) * scale + W / 2
        py = H / 2 - (v @ u - center[1]) * scale
        pz = v @ f
        a, b, c = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]
        n = np.cross(b - a, c - a)
        nl = np.linalg.norm(n, axis=1, keepdims=True)
        n = n / np.where(nl == 0, 1, nl)
        # two-sided lighting
        facing = n @ f
        n[facing > 0] *= -1
        shade = 0.45 + 0.55 * np.clip(n @ L, 0, 1)
        for i, (i0, i1, i2) in enumerate(t):
            x = px[[i0, i1, i2]]
            y = py[[i0, i1, i2]]
            z = pz[[i0, i1, i2]]
            xmin, xmax = int(max(np.floor(x.min()), 0)), int(min(np.ceil(x.max()), W - 1))
            ymin, ymax = int(max(np.floor(y.min()), 0)), int(min(np.ceil(y.max()), H - 1))
            if xmin > xmax or ymin > ymax:
                continue
            den = (y[1] - y[2]) * (x[0] - x[2]) + (x[2] - x[1]) * (y[0] - y[2])
            if abs(den) < 1e-12:
                continue
            gx, gy = np.meshgrid(np.arange(xmin, xmax + 1) + 0.5, np.arange(ymin, ymax + 1) + 0.5)
            w0 = ((y[1] - y[2]) * (gx - x[2]) + (x[2] - x[1]) * (gy - y[2])) / den
            w1 = ((y[2] - y[0]) * (gx - x[2]) + (x[0] - x[2]) * (gy - y[2])) / den
            w2 = 1 - w0 - w1
            m = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6)
            if not m.any():
                continue
            zz = w0 * z[0] + w1 * z[1] + w2 * z[2]
            sub = zbuf[ymin:ymax + 1, xmin:xmax + 1]
            m &= zz < sub
            sub[m] = zz[m]
            img[ymin:ymax + 1, xmin:xmax + 1][m] = rgb * shade[i]
    # outline pass: darken depth discontinuities
    zf = np.where(np.isinf(zbuf), 1e9, zbuf)
    edge = np.zeros((H, W), bool)
    edge[:, 1:] |= np.abs(np.diff(zf, axis=1)) > 0.25
    edge[1:, :] |= np.abs(np.diff(zf, axis=0)) > 0.25
    img[edge] *= 0.45
    out = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
    if title:
        ImageDraw.Draw(out).text((12, 10), title, fill=(29, 51, 84))
    return out
