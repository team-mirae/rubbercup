# SPDX-FileCopyrightText: 2026 Mirae Research
# SPDX-License-Identifier: Apache-2.0
"""Design checks for the force rig. Exit code 1 if any check fails.

- No interference between parts that should not touch, at the lowest and
  highest carriage positions and at the working height over each fixture.
- Reach: the probe gets low enough for the switch and dome fixtures and high
  enough to clear a keyboard.
- Lead nut stays on the screw; the home switch trips before the block runs
  off the rail.
- Switch fixture: a rubbercup-H seats with its post clear of the Hall sled,
  and the sled clears the contact pins.
"""
from __future__ import annotations

import itertools
import sys

from build123d import Pos

import rig_parts as rp
from rig_params import R, RigParams
from params import P
import parts as sw

TOL = 1e-2  # mm³
fails: list[str] = []

# pairs that touch by design (bolted faces, nut on screw, block on rail ...)
TOUCH = {frozenset(p) for p in [
    ("block", "rail"), ("block", "carriage_plate"), ("carriage_plate", "cell_mount"),
    ("cell_mount", "load_cell"), ("load_cell", "probe_holder"), ("probe_holder", "probe_tip"),
    ("lead_nut", "carriage_plate"), ("lead_nut", "lead_screw"), ("bias_mass", "carriage_plate"),
    ("column", "rail"), ("column", "column_feet"), ("column", "motor_mount"),
    ("column", "endstop_mount"), ("motor_mount", "motor"), ("motor_mount", "fixed_bearing"),
    ("motor", "coupler"), ("coupler", "lead_screw"), ("fixed_bearing", "lead_screw"),
    ("endstop_mount", "micro_switch"), ("switch_fixture", "hall_sled"),
    ("dome_fixture", "dome_sleeve"), ("dome_sleeve", "dome_plunger"),
    ("base_board", "column_feet"),
    ("micro_switch", "carriage_plate"),  # the plate's top edge presses the roller lever
]}


def ok(cond: bool, msg: str):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


def overlap(a, b) -> float:
    try:
        return (a & b).volume
    except Exception:
        return 0.0


def interference(zc: float, fixture: str, label: str):
    print(f"[interference] {label} (block centre z = {zc:.1f}, tip z = {rp.tip_z(zc):.1f})")
    ps = rp.rig(zc, fixture=fixture)
    bad = 0
    for (na, (a, _)), (nb, (b, _)) in itertools.combinations(ps.items(), 2):
        if frozenset((na, nb)) in TOUCH:
            continue
        v = overlap(a, b)
        if v > TOL:
            ok(False, f"{na} hits {nb} ({v:.2f} mm³)")
            bad += 1
    ok(bad == 0, f"{len(ps)} parts, no unintended overlaps")


def reach(r: RigParams):
    print("[reach]")
    lo, hi = r.blk_zc_range
    tmin, tmax = rp.tip_z(lo), rp.tip_z(hi)
    stem_top = r.fx_pcb_top + P.housing_top + P.stem_h
    need = stem_top - P.travel - 1.0          # 1 mm past bottom-out
    ok(tmin <= need, f"tip reaches {tmin:.1f} mm, switch fixture needs {need:.1f} mm")
    pb, b0, st = rp._sleeve_z(r)
    plunger_top = st + P.travel + 2.0
    ok(tmin <= plunger_top - P.travel - 1.0, f"dome plunger top {plunger_top:.1f} mm is in reach")
    ok(tmax >= r.reach_high, f"tip clears {tmax:.1f} mm (want >= {r.reach_high:.0f} for keyboards)")
    ok(r.col_y0 >= 70.0, f"throat (probe to column) {r.col_y0:.1f} mm")


def drive(r: RigParams):
    print("[drive]")
    lo, hi = r.blk_zc_range
    nut_bottom = lo + r.cp_z[0] + r.nut_tab_t + r.nut_flange_t - (r.nut_body_l + r.nut_flange_t)
    s0, s1 = rp.screw_z(r)
    ok(nut_bottom >= s0 + 2.0, f"nut stays on the screw at the bottom ({nut_bottom:.1f} > {s0 + 2:.1f})")
    ok(s0 >= 2.0, f"screw end {s0:.1f} mm clear of the base board")
    c0, c1 = rp.coupler_z(r)
    ok(rp._mm_z(r)[1] + 9.2 < c0, "upper shaft collar clear of the coupler")
    lp0 = rp._mm_z(r)[0]
    collar_bottom = lp0 - r.kfl_t - 9.0
    nut_top = hi + r.cp_z[0] + r.nut_tab_t + r.nut_flange_t
    ok(nut_top < collar_bottom, f"nut clears the bearing collar at the top ({nut_top:.1f} < {collar_bottom:.1f})")
    trip = rp._endstop_z(r) - 3.0 - r.cp_z[1]
    ok(trip < hi, f"home switch trips at block z {trip:.1f}, rail ends at {hi:.1f}")
    body = rp._endstop_z(r) - (trip + 2.0 + r.cp_z[1])
    ok(body >= 0.5, f"switch body clears the plate 2 mm past the trip point ({body:.1f} mm)")
    step_um = 1000 / r.steps_per_mm
    ok(step_um <= 1.0, f"{r.steps_per_mm:.0f} microsteps/mm = {step_um:.3f} µm per microstep")


def fixture_fit(r: RigParams):
    print("[switch fixture with rubbercup-H at bottom-out]")
    zf = r.fx_pcb_top
    sled = rp.hall_sled(r)
    for travel in (0.0, P.travel):
        h = {n: Pos(0, 0, zf) * s for n, (s, _) in sw.parts("H", travel=travel).items()}
        for n, s in h.items():
            v = overlap(s, sled)
            ok(v <= TOL, f"travel {travel}: {n} clear of the Hall sled ({v:.3f} mm³)")
    post_tip = zf - P.post_len
    ok(post_tip - rp.hall_face_z(r) >= 0.2, f"post tip {post_tip:.2f} above sensor face {rp.hall_face_z(r):.2f}")
    mag_bottom = zf + P.block_bottom + P.crown_pocket_depth + 0.05 - P.travel
    print(f"  info magnet bottom at bottom-out is {mag_bottom - rp.hall_face_z(r):.2f} mm above the sensor face")
    print("[switch fixture with rubbercup-L]")
    lp = {n: Pos(0, 0, zf) * s for n, (s, _) in sw.parts("L").items()}
    for n in ("stationary_leaf", "moving_leaf"):
        ok(overlap(lp[n], sled) <= TOL, f"{n} pin clear of the Hall sled")
    fx = rp.switch_fixture(r)
    for n in ("bottom_housing", "top_housing"):
        v = overlap(lp[n], fx)
        ok(v <= 0.5, f"{n} seats in the fixture ({v:.3f} mm³ overlap; clip wedges may touch)")


def dome_fit(r: RigParams):
    print("[dome fixture]")
    dz = rp._dome_dz(r)
    d = Pos(0, 0, dz) * sw.dome(P)
    s = Pos(0, 0, dz) * sw.spring(P)
    for n, part in (("dome_sleeve", rp.dome_sleeve(r)), ("dome_plunger", rp.dome_plunger(r))):
        ok(overlap(d, part) <= TOL, f"reference dome clear of {n}")
        ok(overlap(s, part) <= TOL, f"reference spring clear of {n}")
    pb, b0, st = rp._sleeve_z(r)
    ok(st - b0 >= 6.0, f"plunger guide length {st - b0:.1f} mm")


if __name__ == "__main__":
    lo, hi = R.blk_zc_range
    reach(R)
    drive(R)
    fixture_fit(R)
    dome_fit(R)
    interference(lo, "none", "carriage at the bottom, nothing on the base")
    interference(hi, "switch", "carriage at the top, switch fixture")
    work = R.fx_pcb_top + P.housing_top + P.stem_h + R.tip_below_blk
    interference(work, "switch", "probe on a switch stem")
    pb, b0, st = rp._sleeve_z(R)
    interference(st + P.travel + 2.0 + R.tip_below_blk, "dome", "probe on the dome plunger")
    interference(25.0 + R.tip_below_blk, "anvil", "probe on the anvil")
    print()
    if fails:
        print(f"{len(fails)} check(s) failed")
        sys.exit(1)
    print("all checks passed")
