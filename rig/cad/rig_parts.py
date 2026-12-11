# SPDX-FileCopyrightText: 2026 Mirae Research
# SPDX-License-Identifier: Apache-2.0
"""Force-displacement rig geometry (build123d).

Printed parts and reference shapes of the bought parts, in the rig frame
(see rig_params.py). Parts that ride on the carriage are modelled with the
MGN12H block centre at z = 0 and placed with carriage(zc).
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

from build123d import Box, Cone, Cylinder, Part, Plane, Polygon, Pos, Rot, extrude

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "cad"))
from parts import MIN, box, cyl  # noqa: E402  (shared helpers from the switch CAD)
from params import P  # noqa: E402

from rig_params import R, RigParams  # noqa: E402


def ycyl(d, y0, y1, x=0.0, z=0.0) -> Part:
    """Cylinder along +y from y0 to y1."""
    return Pos(x, y0, z) * Rot(-90, 0, 0) * Cylinder(d / 2, y1 - y0, align=MIN)


def xcyl(d, x0, x1, y=0.0, z=0.0) -> Part:
    """Cylinder along +x from x0 to x1."""
    return Pos(x0, y, z) * Rot(0, 90, 0) * Cylinder(d / 2, x1 - x0, align=MIN)


def hexagon(af, z0, z1, x=0.0, y=0.0, rot=0.0) -> Part:
    r = af / math.sqrt(3)
    pts = [(r * math.cos(math.radians(60 * i + rot)), r * math.sin(math.radians(60 * i + rot)))
           for i in range(6)]
    return Pos(x, y, 0) * extrude(Plane.XY.offset(z0) * Polygon(*pts, align=None), amount=z1 - z0)


def rib_yz(x0, x1, pts) -> Part:
    """Prism from a polygon given as (y, z) points, spanning x0..x1."""
    return extrude(Plane.YZ.offset(x0) * Polygon(*pts, align=None), amount=x1 - x0)


# ==========================================================================
# Bought parts (reference shapes)
# ==========================================================================
def base_board(r: RigParams = R) -> Part:
    return box(-r.base_x / 2, r.base_x / 2, r.base_y0, r.base_y0 + r.base_y, -r.base_t, 0)


def column(r: RigParams = R) -> Part:
    x0, y0 = r.col_x0 - r.col_w / 2, r.col_y0
    c = box(x0, x0 + r.col_w, y0, y0 + r.col_d, 0, r.col_h)
    s, d = r.col_slot, r.col_slot_depth
    for xs in (x0 + 10, x0 + 30):                      # front and back slots
        c -= box(xs - s / 2, xs + s / 2, y0 - 0.1, y0 + d, -0.1, r.col_h + 0.1)
        c -= box(xs - s / 2, xs + s / 2, y0 + r.col_d - d, y0 + r.col_d + 0.1, -0.1, r.col_h + 0.1)
    for xs in (x0, x0 + r.col_w):                       # side slots
        c -= box(xs - d, xs + d, y0 + 10 - s / 2, y0 + 10 + s / 2, -0.1, r.col_h + 0.1)
    return c


def column_feet(r: RigParams = R) -> Part:
    """Three cast 2020 corner brackets, drawn as plain angles."""
    x0, x1 = r.col_x0 - r.col_w / 2, r.col_x0 + r.col_w / 2
    y0, y1 = r.col_y0, r.col_y0 + r.col_d
    t = 3.0
    f = box(x0 - 20, x0, y0, y1, 0, t) + box(x0 - t, x0, y0, y1, 0, 20)
    f += box(x1, x1 + 20, y0, y1, 0, t) + box(x1, x1 + t, y0, y1, 0, 20)
    f += box(r.col_x0 - 10, r.col_x0 + 10, y1, y1 + 20, 0, t) + \
        box(r.col_x0 - 10, r.col_x0 + 10, y1, y1 + t, 0, 20)
    return f


def rail(r: RigParams = R) -> Part:
    y1 = r.col_y0
    return box(-r.rail_w / 2, r.rail_w / 2, y1 - r.rail_h, y1, r.rail_z0, r.rail_z0 + r.rail_len)


def block(r: RigParams = R) -> Part:
    y1 = r.col_y0
    b = box(-r.blk_w / 2, r.blk_w / 2, y1 - r.blk_h, y1 - 4.0, -r.blk_l / 2, r.blk_l / 2)
    return b - box(-r.rail_w / 2 - 0.2, r.rail_w / 2 + 0.2, y1 - r.rail_h - 0.2, y1, -30, 30)


def coupler_z(r: RigParams = R) -> tuple:
    """Coupler bottom and top: the motor shaft fills the upper half."""
    *_, top = _mm_z(r)
    z1 = top - r.motor_shaft_l + r.coupler_l / 2
    return z1 - r.coupler_l, z1


def screw_z(r: RigParams = R) -> tuple:
    """Lead screw ends: the top end fills the lower half of the coupler."""
    z1 = coupler_z(r)[0] + r.coupler_l / 2 - 1.0
    return z1 - r.screw_len, z1


def lead_screw(r: RigParams = R) -> Part:
    return cyl(r.screw_d, *screw_z(r), r.screw_x, r.screw_y)


def lead_nut(r: RigParams = R) -> Part:
    """Anti-backlash nut, flange on top of the carriage tab (carriage frame)."""
    z1 = r.cp_z[0] + r.nut_tab_t
    n = cyl(r.nut_flange_d, z1, z1 + r.nut_flange_t, r.screw_x, r.screw_y)
    n += cyl(r.nut_body_d, z1 + r.nut_flange_t - (r.nut_body_l + r.nut_flange_t), z1,
             r.screw_x, r.screw_y)
    return n - cyl(r.screw_d, z1 - 40, z1 + 10, r.screw_x, r.screw_y)


def _mm_z(r: RigParams):
    """Motor-mount heights: (lower plate bottom, lower plate top, top plate bottom, top)."""
    top = r.col_h
    tp0 = top - r.mm_plate_t
    lp1 = tp0 - r.mm_gap
    return lp1 - r.mm_plate_t, lp1, tp0, top


def motor(r: RigParams = R) -> Part:
    *_, top = _mm_z(r)
    w = r.motor_w
    m = box(r.screw_x - w / 2, r.screw_x + w / 2, r.screw_y - w / 2, r.screw_y + w / 2,
            top, top + r.motor_l)
    m += cyl(r.motor_boss_d, top - r.motor_boss_h, top, r.screw_x, r.screw_y)
    m += cyl(r.motor_shaft_d, top - r.motor_shaft_l, top, r.screw_x, r.screw_y)
    return m


def coupler(r: RigParams = R) -> Part:
    return cyl(r.coupler_d, *coupler_z(r), r.screw_x, r.screw_y)


def fixed_bearing(r: RigParams = R) -> Part:
    """KFL08 under the lower plate, long axis along y, plus two shaft collars."""
    lp0, lp1, *_ = _mm_z(r)
    k = box(r.screw_x - r.kfl_w / 2, r.screw_x + r.kfl_w / 2,
            r.screw_y - r.kfl_l / 2, r.screw_y + r.kfl_l / 2, lp0 - 4.0, lp0)
    k += cyl(r.kfl_hub_d + 6, lp0 - r.kfl_t, lp0, r.screw_x, r.screw_y)
    k += cyl(16.0, lp0 - r.kfl_t - 9.0, lp0 - r.kfl_t - 0.2, r.screw_x, r.screw_y)  # collar
    k += cyl(16.0, lp1 + 0.2, lp1 + 9.2, r.screw_x, r.screw_y)                       # collar
    return k - cyl(r.screw_d, lp0 - 40, lp1 + 40, r.screw_x, r.screw_y)


def load_cell(r: RigParams = R) -> Part:
    """Straight bar cell in the carriage frame; free end towards -y (probe)."""
    y0, y1 = r.probe_ahead, r.probe_ahead + r.cell_l
    z0 = -r.cell_drop
    c = box(-r.cell_w / 2, r.cell_w / 2, y0, y1, z0, z0 + r.cell_t)
    for e in r.cell_hole_ends:
        for y in (y0 + e, y1 - e):
            c -= cyl(3.0, z0 - 0.1, z0 + r.cell_t + 0.1, 0, y)
    # double-binocular bending hole, across the bar
    ym = (y0 + y1) / 2
    c -= xcyl(3.0, -r.cell_w, r.cell_w, ym - 2.5, z0 + r.cell_t / 2)
    c -= xcyl(3.0, -r.cell_w, r.cell_w, ym + 2.5, z0 + r.cell_t / 2)
    c -= box(-r.cell_w, r.cell_w, ym - 2.5, ym + 2.5, z0 + r.cell_t / 2 - 0.6, z0 + r.cell_t / 2 + 0.6)
    return c


def probe_tip(r: RigParams = R) -> Part:
    """Ø6 steel dowel, flat end (carriage frame)."""
    z0 = -r.tip_below_blk
    return cyl(r.tip_d, z0, z0 + r.tip_len)


def bias_mass(r: RigParams = R) -> Part:
    """~180 g steel block on the carriage front (carriage frame)."""
    y1 = r.cp_front
    return box(-24.0, -4.0, y1 - 25.0, y1, -20.0, 25.0)


def micro_switch(r: RigParams = R) -> Part:
    zs = _endstop_z(r)
    x0 = -10.0 - 1.0 - r.sw_w
    y0 = r.cp_front - 4.0
    s = box(x0, x0 + r.sw_w, y0, y0 + r.sw_l, zs, zs + r.sw_h)
    s += box(x0 + 1.0, x0 + r.sw_w - 1.0, y0 + 4.0, y0 + 9.0, zs - 3.0, zs)   # lever + roller
    return s


def anvil(r: RigParams = R) -> Part:
    """Ground steel block (e.g. a 1-2-3 block or gauge block) for the compliance test."""
    return box(-12.5, 12.5, -12.5, 12.5, 0, 25.0)


# ==========================================================================
# Printed parts: carriage
# ==========================================================================
def carriage_plate(r: RigParams = R) -> Part:
    y0, y1 = r.cp_front, r.cp_front + r.cp_t
    z0, z1 = r.cp_z
    tx0, tx1 = r.screw_x - 14.5, r.screw_x + 14.5
    p = box(r.cp_x[0], max(r.cp_x[1], tx1), y0, y1, z0, z1)
    # block screws, M3 from the front, counterbored
    hx, hz = r.blk_holes
    for sx in (1, -1):
        for sz in (1, -1):
            p -= ycyl(r.m3_clear, y0 - 0.1, y1 + 0.1, sx * hx / 2, sz * hz / 2)
            p -= ycyl(6.0, y0 - 0.1, y0 + 3.2, sx * hx / 2, sz * hz / 2)
    # lead-nut tab with ribs
    t0, t1 = z0, z0 + r.nut_tab_t
    p += box(tx0, tx1, r.screw_y - 13.0, y0 + 0.01, t0, t1)
    for xr in ((tx0, tx0 + 3.0), (tx1 - 3.0, tx1)):
        p += rib_yz(xr[0], xr[1], [(y0 + 0.01, t1 - 0.01), (y0 + 0.01, t1 + 24.0),
                                   (r.screw_y + 4.0, t1 - 0.01)])
    p -= cyl(r.nut_body_d + 0.4, t0 - 0.1, t1 + 0.1, r.screw_x, r.screw_y)
    for k in range(4):
        a = math.radians(45 + 90 * k)
        p -= cyl(r.insert_d, t0 + 1.0, t1 + 0.1,
                 r.screw_x + r.nut_pcd / 2 * math.cos(a), r.screw_y + r.nut_pcd / 2 * math.sin(a))
    # cell mount: two M3 from the back into inserts in the mount
    zc = -r.cell_drop - 7.5
    for x in (-5.0, 5.0):
        p -= ycyl(r.m3_clear, y0 - 0.1, y1 + 0.1, x, zc)
    # bias mass: two M5 bolts
    for z in (-12.0, 12.0):
        p -= ycyl(r.m5_clear, y0 - 0.1, y1 + 0.1, -19.0, z)
    return p


def cell_mount(r: RigParams = R) -> Part:
    y1 = r.cp_front
    y0 = y1 - r.cell_mount_d
    z1 = -r.cell_drop
    m = box(-8.0, 8.0, y0, y1, z1 - 15.0, z1)
    # cell bolts: inserts from the top, at the cell's fixed-end holes
    for e in r.cell_hole_ends:
        m -= cyl(r.insert_d, z1 - 6.0, z1 + 0.1, 0, y1 - e)
    # inserts from the back face for the plate screws
    for x in (-5.0, 5.0):
        m -= ycyl(r.insert_d, y1 - 7.0, y1 + 0.1, x, z1 - 7.5)
    return m


def probe_holder(r: RigParams = R) -> Part:
    z1 = -r.cell_drop
    z0 = z1 - r.holder_h
    ye = r.probe_ahead
    h = box(-7.0, 7.0, -6.0, ye + max(r.cell_hole_ends) + 3.0, z0, z1)
    h -= cyl(r.tip_d + 0.1, z0 - 0.1, z1 + 0.1)                     # tip bore
    for e in r.cell_hole_ends:                                       # cell bolts
        h -= cyl(r.insert_d, z1 - 6.0, z1 + 0.1, 0, ye + e)
    # M3 clamp screw along x with a nut slot open to the bottom
    zm = z0 + r.holder_h / 2
    h -= xcyl(r.m3_clear, 0, 7.1, 0, zm)
    a = r.tip_d / 2 + 0.5
    h -= box(a, a + r.m3_nut_t + 0.2, -r.m3_nut_af / 2 - 0.1, r.m3_nut_af / 2 + 0.1,
             z0 - 0.1, zm + r.m3_nut_af / math.sqrt(3) + 0.1)
    return h


def carriage_parts(r: RigParams = R) -> dict:
    """Everything that rides on the block, in the carriage frame."""
    return {
        "block": (block(r), (110, 110, 118)),
        "carriage_plate": (carriage_plate(r), "slider"),
        "cell_mount": (cell_mount(r), "slider"),
        "load_cell": (load_cell(r), (190, 192, 196)),
        "probe_holder": (probe_holder(r), "slider"),
        "probe_tip": (probe_tip(r), (90, 90, 96)),
        "lead_nut": (lead_nut(r), "metal"),
        "bias_mass": (bias_mass(r), (70, 72, 78)),
    }


# ==========================================================================
# Printed parts: frame
# ==========================================================================
def motor_mount(r: RigParams = R) -> Part:
    lp0, lp1, tp0, top = _mm_z(r)
    y1 = r.col_y0
    yf = r.screw_y - 25.0
    xa, xb = r.screw_x - 23.0, r.screw_x + 23.0
    b = box(-4.0, xb, y1 - 6.0, y1, r.rail_z0 + r.rail_len + 2.0, top)          # back plate
    b += box(xa, xb, yf, y1, tp0, top)                                             # motor plate
    b += box(xa, xb, yf, y1, lp0, lp1)                                             # bearing plate
    for xs in ((xa, xa + 5.0), (xb - 5.0, xb)):                                    # side walls
        b += box(xs[0], xs[1], yf, y1, lp0, top)
    # motor: boss and four M3
    b -= cyl(r.motor_boss_d + 0.6, tp0 - 0.1, top + 0.1, r.screw_x, r.screw_y)
    h = r.motor_hole_pitch / 2
    for sx in (1, -1):
        for sy in (1, -1):
            b -= cyl(r.m3_clear, tp0 - 0.1, top + 0.1, r.screw_x + sx * h, r.screw_y + sy * h)
    # bearing: hub clearance and two M5 along y
    b -= cyl(r.kfl_hub_d + 1.0, lp0 - 0.1, lp1 + 0.1, r.screw_x, r.screw_y)
    for sy in (1, -1):
        b -= cyl(r.m5_clear, lp0 - 0.1, lp1 + 0.1, r.screw_x, r.screw_y + sy * r.kfl_hole_pitch / 2)
    # column bolts: M5 into T-nuts in both front slots
    for x in (0.0, 20.0):
        for z in ((r.rail_z0 + r.rail_len + 2.0 + lp0) / 2, (lp1 + tp0) / 2):
            b -= ycyl(r.m5_clear, y1 - 6.1, y1 + 0.1, x, z)
            if x == 0.0:      # relief in the side wall for the head and the key
                b -= ycyl(10.0, yf - 0.1, y1 - 6.0, x, z)
    return b


def _endstop_z(r: RigParams) -> float:
    """Switch body bottom: the plate's top edge presses the roller 3 mm
    below the switch when the block is 4 mm short of the rail's upper end."""
    return r.blk_zc_range[1] - 4.0 + r.cp_z[1] + 3.0


def endstop_mount(r: RigParams = R) -> Part:
    zs = _endstop_z(r) + r.sw_h
    xw = -10.0
    y0 = r.cp_front - 4.0
    m = box(xw - 7.0, xw, r.col_y0 + 2.0, r.col_y0 + 18.0, zs - 12.0, zs + 6.0)   # on the side face
    m -= xcyl(r.m5_clear, xw - 7.1, xw + 0.1, r.col_y0 + 10.0, zs - 3.0)
    m += box(xw - 1.0 - r.sw_w, xw, y0, r.col_y0 + 2.01, zs, zs + 6.0)            # arm
    for k in (0, 1):                                                                # M2 switch screws
        y = y0 + (r.sw_l - r.sw_hole_pitch) / 2 + k * r.sw_hole_pitch
        m -= cyl(2.2, zs - 0.1, zs + 6.1, xw - 1.0 - r.sw_w / 2, y)
    return m


# ==========================================================================
# Printed parts: fixtures and tips
# ==========================================================================
def _ears(r: RigParams, z1=5.0, half=None) -> Part:
    half = half or r.fx_size / 2
    e = box(-half - 12.0, half + 12.0, -10.0, 10.0, 0, z1)
    for sx in (1, -1):
        e -= cyl(8.0, -0.1, z1 + 0.1, sx * (half + 6.0), 0)   # M4 + penny washer: ±1.7 mm play
    return e


def switch_fixture(r: RigParams = R) -> Part:
    """MX plate and emulated PCB for one switch. Open north and south so the
    switch and any wiring stay visible; channel underneath for the Hall sled
    and the pin wires."""
    a = r.fx_size / 2
    zf = r.fx_pcb_top
    zp1 = zf + P.plate_top
    zp0 = zp1 - P.plate_t
    f = box(-a, a, -a, a, 0, zf) + _ears(r)
    f -= box(-r.fx_channel_w / 2, r.fx_channel_w / 2, -a - 0.1, a + 0.1, -0.1, zf - P.pcb_t)
    # PCB holes: centre post, contact pins, 5-pin plate pegs
    f -= cyl(4.0, zf - P.pcb_t - 0.1, zf + 0.1)
    for (x, y) in (P.pin1, P.pin2):
        f -= cyl(1.6, zf - P.pcb_t - 0.1, zf + 0.1, x, y)
    for x in (-5.08, 5.08):
        f -= cyl(1.9, zf - P.pcb_t - 0.1, zf + 0.1, x, 0)
    # E/W walls and the plate
    for sx in (1, -1):
        f += box(min(sx * a, sx * (a - 5.0)), max(sx * a, sx * (a - 5.0)), -a, a, zf - 0.01, zp0 + 0.01)
    f += box(-a, a, -a, a, zp0, zp1) - box(-P.plate_cutout / 2, P.plate_cutout / 2,
                                          -P.plate_cutout / 2, P.plate_cutout / 2, zp0 - 0.1, zp1 + 0.1)
    return f


def hall_face_z(r: RigParams = R) -> float:
    """Top of the Hall sensor: just under the switch's centre-post tip."""
    return r.fx_pcb_top - P.post_len - r.hall_gap


def hall_sled(r: RigParams = R) -> Part:
    a = r.fx_size / 2
    zt = hall_face_z(r)
    hw, bw = r.sled_head_w / 2, r.sled_w / 2
    yh = -r.sled_head_l + r.to92_l / 2 + 1.0
    s = box(-hw, hw, yh, r.to92_l / 2 + 0.8, 0.2, zt)
    s += box(-bw, bw, -a, yh + 0.01, 0.2, zt)
    s += box(-10.0, 10.0, -a - 3.0, -a, 0.2, zt)                      # grip, stops on the fixture
    s -= box(-r.to92_w / 2, r.to92_w / 2, -r.to92_l / 2, r.to92_l / 2, zt - r.to92_t, zt + 0.1)
    s -= box(-1.6, 1.6, -a - 3.1, -r.to92_l / 2 + 0.01, zt - 1.2, zt + 0.1)   # lead groove
    return s


def _dome_dz(r: RigParams) -> float:
    """Switch-CAD z to fixture z: the dome seat floor lands on df_seat_z."""
    return r.df_seat_z - P.seat_z


def dome_fixture(r: RigParams = R) -> Part:
    top = r.df_seat_z + P.seat_depth
    f = cyl(r.df_d, 0, top) + _ears(r, half=r.df_d / 2)
    f -= cyl(P.seat_d, r.df_seat_z, top + 0.1)
    for sx in (1, -1):
        f -= cyl(r.insert_d, top - 6.0, top + 0.1, sx * 13.0, 0)
    return f


def _sleeve_z(r: RigParams):
    dz = _dome_dz(r)
    pb = P.block_bottom + dz                     # plunger bottom at rest
    b0 = pb + 0.9                                # bore starts above the crown
    st = b0 + 9.0                                # sleeve top
    return pb, b0, st


def dome_sleeve(r: RigParams = R) -> Part:
    base = r.df_seat_z + P.seat_depth
    pb, b0, st = _sleeve_z(r)
    s = cyl(r.df_d - 4.0, base, base + 3.0) + cyl(22.0, base, st)
    s -= cyl(14.0, base - 0.1, b0)                                   # room for the dome
    s -= cyl(r.df_bore, b0 - 0.1, st + 0.1)
    s -= box(-3.0, 3.0, -12.0, -5.0, base + 1.0, b0 - 1.0)           # window to watch the dome
    for sx in (1, -1):
        s -= cyl(r.m3_clear, base - 0.1, base + 3.1, sx * 13.0, 0)
    return s


def dome_plunger(r: RigParams = R) -> Part:
    """Stands in for the slider: crown pocket below, bottom-out flange on top
    that lands on the sleeve after P.travel."""
    pb, b0, st = _sleeve_z(r)
    f0 = st + P.travel
    p = cyl(r.df_plunger_d, pb, f0 + 0.01) + cyl(r.df_flange_d, f0, f0 + 2.0)
    p -= cyl(P.crown_pocket_d, pb - 0.1, pb + P.crown_pocket_depth)
    return p


def tip_mx(r: RigParams = R) -> Part:
    """Ø6 shank with an MX + socket, presses the stem directly (no keycap).
    Printed upright in resin; tip frame: socket floor at z = 0."""
    c = 0.05
    t = cyl(9.0, -3.8, 4.0) + cyl(r.tip_d, 4.0, 4.0 + 14.0)
    t -= box(-P.stem_w / 2 - c, P.stem_w / 2 + c, -P.stem_x_arm / 2 - c, P.stem_x_arm / 2 + c, -3.9, 0)
    t -= box(-P.stem_y_arm / 2 - c, P.stem_y_arm / 2 + c, -P.stem_w / 2 - c, P.stem_w / 2 + c, -3.9, 0)
    return t


def tip_center(r: RigParams = R) -> Part:
    """Ø6 shank with a cone, for centring a fixture's post hole under the probe."""
    return Pos(0, 0, 0) * Cone(0.4, 3.0, 6.0, align=MIN) + cyl(r.tip_d, 6.0, 6.0 + 18.0)


# ==========================================================================
# Assembly
# ==========================================================================
def frame_parts(r: RigParams = R) -> dict:
    return {
        "base_board": (base_board(r), (214, 196, 160)),
        "column": (column(r), (176, 180, 186)),
        "column_feet": (column_feet(r), (150, 152, 158)),
        "rail": (rail(r), (150, 150, 158)),
        "lead_screw": (lead_screw(r), (205, 170, 110)),
        "motor": (motor(r), (60, 62, 68)),
        "coupler": (coupler(r), (190, 192, 196)),
        "fixed_bearing": (fixed_bearing(r), (120, 122, 130)),
        "motor_mount": (motor_mount(r), "housing"),
        "endstop_mount": (endstop_mount(r), "housing"),
        "micro_switch": (micro_switch(r), (40, 40, 44)),
    }


def rig(zc: float, r: RigParams = R, fixture: str = "switch") -> dict:
    """Whole rig with the block centre at zc."""
    out = dict(frame_parts(r))
    for name, (s, col) in carriage_parts(r).items():
        out[name] = (Pos(0, 0, zc) * s, col)
    if fixture == "switch":
        out["switch_fixture"] = (switch_fixture(r), "housing2")
        out["hall_sled"] = (hall_sled(r), "dome")
    elif fixture == "dome":
        out["dome_fixture"] = (dome_fixture(r), "housing2")
        out["dome_sleeve"] = (dome_sleeve(r), "housing")
        out["dome_plunger"] = (dome_plunger(r), "slider")
    elif fixture == "anvil":
        out["anvil"] = (anvil(r), (90, 90, 96))
    return out


def tip_z(zc: float, r: RigParams = R) -> float:
    return zc - r.tip_below_blk


# printed parts, by name: (function, print orientation note)
PRINTED = {
    "carriage_plate": (carriage_plate, "flat on its back face; PETG or PLA+, 5 walls, 40 % infill"),
    "cell_mount": (cell_mount, "on its bottom face; 100 % infill (it is in the force path)"),
    "probe_holder": (probe_holder, "upside down (cell face on the bed); 100 % infill"),
    "motor_mount": (motor_mount, "on its back plate; 5 walls, 40 % infill"),
    "endstop_mount": (endstop_mount, "on the side-face pad"),
    "switch_fixture": (switch_fixture, "on its base; SLA resin, or FDM with a 0.2 mm nozzle for the cut-out"),
    "hall_sled": (hall_sled, "on its base"),
    "dome_fixture": (dome_fixture, "on its base; SLA resin"),
    "dome_sleeve": (dome_sleeve, "upright; SLA resin, ream the bore to 7.25 mm"),
    "dome_plunger": (dome_plunger, "upright, flange down; SLA resin"),
    "tip_mx": (tip_mx, "socket up; SLA resin"),
    "tip_center": (tip_center, "point up; any"),
}
