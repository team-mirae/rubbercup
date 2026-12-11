# SPDX-FileCopyrightText: 2026 Mirae Research
# SPDX-License-Identifier: Apache-2.0
"""Turn raw rig samples into the data/curves CSV format, and summarise curves.

Raw sample: stage position z (microsteps, + down), HX711 counts, firmware time.
Corrections, in order:
  1. ADC delay: the HX711 reports a force that is `delay_ms` old, so each
     force is paired with the stage position at t - delay.
  2. Lost motion: after the stroke reverses, the stage counter runs ahead of
     the probe by `lost_motion_mm`; up-stroke positions are shifted back by it.
  3. Compliance: the load cell and frame give way by C x F, so the probe tip
     is at z - C x F.
  4. Zero: travel 0 is where the down-stroke force first reaches `contact_gf`.
Standard library only (plots need Pillow, imported lazily).
"""
from __future__ import annotations

import bisect
import csv
import json
from dataclasses import dataclass, field
from pathlib import Path

COLUMNS = ["travel_mm", "force_gf", "dir", "t_ms", "contact", "hall_mV"]


@dataclass
class Calibration:
    counts_per_gf: float = -8600.0      # signed: compression gives this many counts per gf
    compliance_mm_per_gf: float = 0.0   # probe tip gives way this much per gf
    delay_ms: float = 25.0              # HX711 group delay at 80 SPS
    lost_motion_mm: float = 0.0
    steps_per_mm: float = 1600.0
    contact_gf: float = 0.5             # travel zero threshold
    hall_mv_per_count: float = 3300.0 / 4095.0
    notes: dict = field(default_factory=dict)

    @classmethod
    def load(cls, path: Path) -> "Calibration":
        d = json.loads(Path(path).read_text())
        known = {k: d[k] for k in cls.__dataclass_fields__ if k in d}
        return cls(**known)

    def save(self, path: Path) -> None:
        Path(path).write_text(json.dumps(self.__dict__, indent=2) + "\n")


# ---- raw files -------------------------------------------------------------------
RAW_COLUMNS = ["t_us", "z", "raw", "hall", "contact", "phase"]


def write_raw(path: Path, samples) -> None:
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(RAW_COLUMNS)
        for s in samples:
            w.writerow([s.t_us, s.z, s.raw, s.hall, s.contact, s.phase])


def read_raw(path: Path) -> list[tuple[int, ...]]:
    with open(path, newline="") as f:
        r = csv.reader(f)
        next(r)
        return [tuple(int(x) for x in row) for row in r]


def unwrap_us(ts: list[int]) -> list[int]:
    out, off, prev = [], 0, None
    for t in ts:
        if prev is not None and t < prev:
            off += 1 << 32
        out.append(t + off)
        prev = t
    return out


def interp(xs: list[float], ys: list[float], x: float) -> float:
    """Linear interpolation on increasing xs, clamped at the ends."""
    i = bisect.bisect_left(xs, x)
    if i <= 0:
        return ys[0]
    if i >= len(xs):
        return ys[-1]
    x0, x1 = xs[i - 1], xs[i]
    if x1 == x0:
        return ys[i]
    return ys[i - 1] + (ys[i] - ys[i - 1]) * (x - x0) / (x1 - x0)


# ---- processing -------------------------------------------------------------------
@dataclass
class Point:
    travel_mm: float
    force_gf: float
    dir: str
    t_ms: float
    contact: int
    hall_mV: float


def process(rows, tare: float, cal: Calibration, add_gf: float = 0.0) -> list[Point]:
    """rows: (t_us, z, raw, hall, contact, phase) from one STROKE."""
    rows = [r for r in rows if r[5] in (0, 1, 2)]
    if not rows:
        raise ValueError("no stroke samples")
    t = unwrap_us([r[0] for r in rows])
    t0 = t[0]
    ts = [(x - t0) / 1000.0 for x in t]                       # ms
    zs = [r[1] / cal.steps_per_mm for r in rows]               # mm, + down
    forces = [(r[2] - tare) / cal.counts_per_gf + add_gf for r in rows]

    # the stage moves smoothly, so z(t) interpolated from the latched values is
    # good to well under a microstep
    pts: list[tuple[float, float, str, float, int, float]] = []
    for (r, tm, f) in zip(rows, ts, forces):
        if r[5] == 1:
            continue                                          # dwell: no new position
        z = interp(ts, zs, tm - cal.delay_ms)
        up = r[5] == 2
        if up:
            z += cal.lost_motion_mm
        tip = z - cal.compliance_mm_per_gf * f
        pts.append((tip, f, "up" if up else "down", tm, r[4], r[3] * cal.hall_mv_per_count))

    # travel zero: first down sample at or above contact_gf, interpolated
    down = [p for p in pts if p[2] == "down"]
    x0 = None
    for a, b in zip(down, down[1:]):
        if a[1] < cal.contact_gf <= b[1]:
            x0 = a[0] + (b[0] - a[0]) * (cal.contact_gf - a[1]) / (b[1] - a[1])
            break
    if x0 is None:
        raise ValueError(f"force never reached {cal.contact_gf} gf on the down-stroke")
    return [Point(round(p[0] - x0, 4), round(p[1], 3), p[2], round(p[3], 1), p[4], round(p[5], 1))
            for p in pts]


def write_curve(path: Path, pts: list[Point]) -> None:
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(COLUMNS)
        for p in pts:
            w.writerow([f"{p.travel_mm:.4f}", f"{p.force_gf:.3f}", p.dir, f"{p.t_ms:.1f}",
                        p.contact, f"{p.hall_mV:.1f}"])


def read_curve(path: Path) -> list[Point]:
    out = []
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            out.append(Point(float(row["travel_mm"]), float(row["force_gf"]), row["dir"],
                             float(row["t_ms"]), int(row.get("contact") or 0),
                             float(row.get("hall_mV") or 0.0)))
    return out


# ---- summary ------------------------------------------------------------------------
def _smooth(ys: list[float], n: int = 9) -> list[float]:
    h = n // 2
    out = []
    for i in range(len(ys)):
        a, b = max(0, i - h), min(len(ys), i + h + 1)
        out.append(sum(ys[a:b]) / (b - a))
    return out


def summarise(pts: list[Point], bottom_gf: float = 100.0) -> dict:
    down = sorted((p for p in pts if p.dir == "down"), key=lambda p: p.travel_mm)
    up = sorted((p for p in pts if p.dir == "up"), key=lambda p: p.travel_mm)
    out: dict = {}
    if not down:
        return out
    fd = _smooth([p.force_gf for p in down])
    xd = [p.travel_mm for p in down]
    # bottom-out: first travel where the down force reaches bottom_gf
    ib = next((i for i, f in enumerate(fd) if f >= bottom_gf), len(fd) - 1)
    out["max_travel_mm"] = round(max(xd), 3)
    out["bottom_mm"] = round(xd[ib], 3) if fd[ib] >= bottom_gf else None
    # tactile peak: the first local maximum (over +-0.1 mm) that the force
    # then falls from by at least 2 % before bottom-out; none on a linear switch
    ip = None
    for i in range(ib):
        if xd[i] <= 0.02:
            continue
        a = bisect.bisect_left(xd, xd[i] - 0.1)
        b = bisect.bisect_right(xd, xd[i] + 0.1)
        if fd[i] < max(fd[a:b]):
            continue
        if min(fd[i:ib + 1]) <= fd[i] * 0.98:
            ip = i
            break
    if ip is not None:
        iv = min(range(ip, ib + 1), key=lambda i: fd[i])
        out["peak_gf"], out["peak_mm"] = round(fd[ip], 2), round(xd[ip], 3)
        out["valley_gf"], out["valley_mm"] = round(fd[iv], 2), round(xd[iv], 3)
        out["tactile_drop_pct"] = round(100 * (fd[ip] - fd[iv]) / fd[ip], 1)
    else:
        out["peak_gf"] = None
    # contacts
    act = next((p for p in down if p.contact), None)
    out["actuation_mm"] = round(act.travel_mm, 3) if act else None
    if act:
        out["actuation_hall_mV"] = act.hall_mV
    rel = [p for p in sorted((p for p in pts if p.dir == "up"), key=lambda p: p.t_ms)]
    rst = None
    for a, b in zip(rel, rel[1:]):
        if a.contact and not b.contact:
            rst = b
            break
    out["reset_mm"] = round(rst.travel_mm, 3) if rst else None
    if rst:
        out["reset_hall_mV"] = rst.hall_mV
    # hysteresis: mean down - up force over the shared travel, short of bottom-out
    if up:
        xu = [p.travel_mm for p in up]
        fu = _smooth([p.force_gf for p in up])
        lo, hi = max(0.2, xu[0]), min(xd[ib] - 0.1, xu[-1])
        if hi > lo:
            grid = [lo + (hi - lo) * k / 50 for k in range(51)]
            diffs = [interp(xd, fd, g) - interp(xu, fu, g) for g in grid]
            out["hysteresis_gf"] = round(sum(diffs) / len(diffs), 2)
    return out


# ---- plot ---------------------------------------------------------------------------
def plot(curves: list[tuple[str, list[Point]]], path: Path, title: str = "",
         xmax: float = 4.5, ymax: float | None = None) -> None:
    from PIL import Image, ImageDraw

    W, H, L, R, T, B = 1000, 640, 80, 30, 50, 60
    if ymax is None:
        ymax = max((p.force_gf for _, pts in curves for p in pts if p.travel_mm <= xmax), default=100)
        ymax = max(10.0, ymax * 1.1)
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)

    def px(x, y):
        return (L + (W - L - R) * x / xmax, H - B - (H - T - B) * y / ymax)

    step = next(s for s in (1, 2, 5, 10, 20, 25, 50, 100, 200) if ymax / s <= 10)
    for k in range(0, int(ymax // step) + 1):
        y = k * step
        d.line([px(0, y), px(xmax, y)], fill=(230, 230, 230))
        d.text((L - 40, px(0, y)[1] - 6), f"{y:g}", fill="black")
    for k in range(0, int(xmax * 2) + 1):
        x = k / 2
        d.line([px(x, 0), px(x, ymax)], fill=(230, 230, 230))
        d.text((px(x, 0)[0] - 8, H - B + 8), f"{x:g}", fill="black")
    d.rectangle([px(0, ymax), px(xmax, 0)], outline="black")
    d.text((W / 2 - 40, H - 25), "travel (mm)", fill="black")
    d.text((10, T - 30), "force (gf)", fill="black")
    d.text((L, 15), title, fill="black")

    colours = [((31, 119, 180), (255, 127, 14)), ((44, 160, 44), (214, 39, 40)),
               ((148, 103, 189), (140, 86, 75)), ((23, 190, 207), (188, 189, 34))]
    for k, (name, pts) in enumerate(curves):
        cd, cu = colours[k % len(colours)]
        for direction, c in (("down", cd), ("up", cu)):
            seg = [px(min(max(p.travel_mm, 0), xmax), min(max(p.force_gf, 0), ymax))
                   for p in pts if p.dir == direction and -0.05 <= p.travel_mm <= xmax]
            if len(seg) > 1:
                d.line(seg, fill=c, width=2)
        d.text((W - R - 260, T + 8 + 16 * k), f"{name}  (down / up)", fill=cd)
    img.save(path)
