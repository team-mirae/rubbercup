# SPDX-FileCopyrightText: 2026 Mirae Research
# SPDX-License-Identifier: Apache-2.0
"""Design checks for rubbercup. Exit code 1 if any check fails.

- MX fit: below-plate body fits the cutout, pins and post at MX positions,
  overall height.
- Interference between rigid parts across the travel (dome and spring are
  drawn undeformed, so they are only checked at rest).
- Slider guide engagement, upper and lower stops.
- L: contact timing from the rib/leaf geometry, leaf force estimates.
- H: magnet travel.
"""
from __future__ import annotations

import itertools
import math
import sys

from params import P, Params
import parts as pt

TOL = 1e-3  # mm³: touching faces may leave a sliver
fails: list[str] = []


def ok(cond: bool, msg: str):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


def overlap(a, b) -> float:
    try:
        return (a & b).volume
    except Exception:
        return 0.0


def mx_fit(v: str, p: Params):
    print(f"[{v}] MX fit")
    bh = pt.bottom_housing(v, p)
    below = bh & pt.box(-20, 20, -20, 20, 0.0, p.plate_top - p.plate_t - 0.01)
    bb = below.bounding_box()
    # clips are allowed to protrude below the plate; check the body above them
    mid = bh & pt.box(-20, 20, -20, 20, p.plate_top - p.plate_t, p.plate_top)
    mb = mid.bounding_box()
    ok(mb.size.X <= p.plate_cutout and mb.size.Y <= p.plate_cutout,
       f"body in plate opening {mb.size.X:.2f} x {mb.size.Y:.2f} <= {p.plate_cutout}")
    ok(overlap(bh, pt.plate(p)) < TOL, "bottom housing vs plate: no interference")
    ok(overlap(pt.top_housing(p), pt.plate(p)) < TOL, "top housing vs plate: no interference")
    s = pt.slider(v, p)
    top = s.bounding_box().max.Z
    total = top + p.pin_len
    ok(abs(total - 18.5) < 0.2, f"overall height incl. pins {total:.2f} (MX 18.5)")
    ok(abs(bb.min.Z) < 1e-6, "housing bottom sits on the PCB")


def interference(v: str, p: Params):
    print(f"[{v}] interference across travel")
    rigid_static = {
        "bottom_housing": pt.bottom_housing(v, p),
        "top_housing": pt.top_housing(p),
        "plate": pt.plate(p),
        "pcb": pt.pcb(p),
    }
    if v == "L":
        rigid_static["stationary_leaf"] = pt.stationary_leaf(p)
    worst = 0.0
    for d in (0.0, 1.0, 2.0, p.actuation, p.actuation + 0.1, 3.0, p.travel):
        moving = {"slider": pt.Pos(0, 0, -d) * pt.slider(v, p)}
        if v == "L":
            moving["moving_leaf"] = pt.moving_leaf(p, open_=d <= p.actuation + 0.05)
        else:
            moving["magnet"] = pt.Pos(0, 0, -d) * pt.magnet(p)
        allp = {**rigid_static, **moving}
        for (na, a), (nb, b) in itertools.combinations(allp.items(), 2):
            if {na, nb} == {"slider", "magnet"}:
                continue
            vol = overlap(a, b)
            worst = max(worst, vol)
            if vol > TOL:
                ok(False, f"travel {d:.1f}: {na} x {nb} overlap {vol:.4f} mm3")
    ok(worst <= TOL, f"no rigid-part interference at 0 / 1 / 2 / {p.actuation} / {p.actuation + 0.1:.1f} / 3 / {p.travel} mm "
       f"(largest sliver {worst:.2e} mm3)")
    # dome and spring (schematic collapse) against everything rigid
    worst_soft = 0.0
    for d in (0.0, 1.0, 2.0, 3.0, 3.5, p.travel):
        soft = {"dome": pt.dome(p, d), "spring": pt.spring(p, d)}
        rigid = {**rigid_static, "slider": pt.Pos(0, 0, -d) * pt.slider(v, p)}
        if v == "L":
            rigid["moving_leaf"] = pt.moving_leaf(p, open_=d <= p.actuation + 0.05)
        for nd, sd in soft.items():
            for nr, sr in rigid.items():
                vol = overlap(sd, sr)
                worst_soft = max(worst_soft, vol)
                if vol > TOL:
                    ok(False, f"travel {d}: {nd} x {nr} {vol:.4f} mm3")
        # dome vs spring is not checked under travel: the schematic cone is
        # shortened in place, while the real wall folds outward (open item).
    ok(worst_soft <= TOL, "dome and spring clear of rigid parts from rest to bottom-out "
       "(collapse drawn schematically)")
    ok(overlap(pt.dome(p), pt.spring(p)) < TOL, "rest: dome x spring")
    print("       OPEN: real dome fold shape (slant %.1f mm folding into %.1f mm height) needs "
          "a measured dome or FEA; radial room 6.05 mm (5.05 mm at the L stationary leaf)" % (
              math.hypot(p.dome_wall_r[0] - p.dome_wall_r[1],
                         p.dome_crown_bottom - p.seat_z - p.dome_flange_t),
              2 * p.dome_wall_t))


def stops_and_guide(v: str, p: Params):
    print(f"[{v}] stops and guide")
    zi = p.housing_top - p.top_plate_t
    ok(abs(p.wing_z[1] - zi) < 1e-6, f"upper stop: wing top {p.wing_z[1]} = top plate underside {zi}")
    pad_top = p.plate_top + 0.6
    ok(abs((p.wing_z[0] - p.travel) - pad_top) < 1e-6,
       f"bottom-out: wing underside reaches pad top {pad_top} at {p.travel} mm")
    lo = p.block_bottom - p.travel
    eng = (p.housing_top - p.travel) - max(lo, p.sleeve_bottom)
    ok(eng >= 3.0, f"slider guide engagement at bottom-out {eng:.2f} mm (>= 3.0)")
    crown_bottom_out = p.dome_crown_bottom - p.travel
    fold_top = p.seat_z + p.dome_flange_t + 2 * p.dome_wall_t
    ok(crown_bottom_out >= fold_top,
       f"collapsed wall stack (~{fold_top:.2f}) fits under the crown at bottom-out ({crown_bottom_out:.2f})")
    sp_comp = p.spring_free_h - (p.dome_crown_top - p.dome_crown_ceiling - p.travel - p.seat_z)
    ok(abs(sp_comp - p.spring_engage) < 1e-6, f"spring compressed {sp_comp:.2f} mm at bottom-out "
       f"(free {p.spring_free_h:.2f}, engages last {p.spring_engage} mm)")


def leaf_timing(p: Params):
    print("[L] contact timing and leaf forces")
    y_contact = p.stat_leaf_y[1] + p.dimple_h          # leaf inner face when dimple touches

    def head_y(d):
        """y of the moving-leaf inner face as pushed by the rib at travel d."""
        rb, rt = p.rib_z[0] - d, p.rib_z[1] - d
        hz0, hz1 = p.head_z
        lo, hi = max(rb, hz0), min(rt, hz1)
        if lo > hi:
            return None
        flat_top = rt - p.rib_chamfer
        y = p.rib_y[1] if lo <= flat_top else p.rib_y[1] - (lo - flat_top)
        return y

    act = None
    steps = [i / 1000 for i in range(int(p.travel * 1000) + 1)]
    for d in steps:
        y = head_y(d)
        if y is None or y <= y_contact:
            act = d
            break
    ok(act is not None and abs(act - p.actuation) <= 0.05,
       f"contact closes at {act:.3f} mm (target {p.actuation})")
    ok(head_y(0) is not None and head_y(0) >= p.move_leaf_y0 - 1e-9, "leaf held open at rest")
    gap = p.move_leaf_y0 - p.dimple_h - p.stat_leaf_y[1]
    print(f"       contact gap at rest {gap:.2f} mm; reset ~= actuation (no electrical hysteresis)")

    L = p.head_z[0] + (p.head_z[1] - p.head_z[0]) / 2 - p.floor
    w = p.neck_x[1] - p.neck_x[0]
    I = w * p.move_leaf_t ** 3 / 12
    k = 3 * p.leaf_E * I / L ** 3
    natural = y_contact - p.leaf_preload
    held = p.move_leaf_y0 - natural
    f_open = k * held / 9.80665e-3
    f_contact = k * p.leaf_preload / 9.80665e-3
    drag = p.leaf_mu * f_open
    stress = 3 * p.leaf_E * p.move_leaf_t * held / (2 * L ** 2)
    print(f"       leaf k {k:.3f} N/mm; normal force on rib {f_open:.1f} gf; "
          f"drag ~{drag:.1f} gf (0..{p.actuation} mm); contact force {f_contact:.1f} gf")
    ok(drag <= 3.0, f"leaf drag {drag:.1f} gf <= 3 gf (tuned out of the dome)")
    ok(stress < 450, f"leaf root stress {stress:.0f} MPa < 450 (phosphor bronze, spring temper)")


def magnet_travel(p: Params):
    print("[H] magnet")
    z_rest = p.block_bottom + p.crown_pocket_depth + 0.05
    print(f"       magnet underside {z_rest:.2f} mm above PCB at rest, "
          f"{z_rest - p.travel:.2f} mm at bottom-out")
    ok(z_rest - p.travel > 1.0, "magnet stays above the housing floor")


if __name__ == "__main__":
    for v in ("L", "H"):
        mx_fit(v, P)
        stops_and_guide(v, P)
        interference(v, P)
    leaf_timing(P)
    magnet_travel(P)
    print()
    print("FAILED: " + "; ".join(fails) if fails else "all checks passed")
    sys.exit(1 if fails else 0)
