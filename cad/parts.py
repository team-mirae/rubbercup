# SPDX-FileCopyrightText: 2026 Mirae Research
# SPDX-License-Identifier: Apache-2.0
"""rubbercup part geometry (build123d).

Every function returns a part in the global frame (see params.py) at the
rest position. Variants: "L" (leaf contact) and "H" (Hall, magnet only).
"""
from __future__ import annotations

import math

from build123d import (
    Align, Axis, Box, Circle, Cone, Cylinder, Helix, Location, Plane, Polygon,
    Pos, RectangleRounded, Rot, Solid, Part, extrude, loft, sweep,
)

from params import P, Params

MIN = (Align.CENTER, Align.CENTER, Align.MIN)


def box(x0, x1, y0, y1, z0, z1) -> Part:
    """Axis-aligned box from corner ranges."""
    return Pos((x0 + x1) / 2, (y0 + y1) / 2, z0) * Box(x1 - x0, y1 - y0, z1 - z0, align=MIN)


def rrect_prism(w, r, z0, z1) -> Part:
    return extrude(Plane.XY.offset(z0) * RectangleRounded(w, w, r), amount=z1 - z0)


def cyl(d, z0, z1, x=0.0, y=0.0) -> Part:
    return Pos(x, y, z0) * Cylinder(d / 2, z1 - z0, align=MIN)


def mirror_x(shape):
    return shape.mirror(Plane.YZ)


def mirror_y(shape):
    return shape.mirror(Plane.XZ)


# --------------------------------------------------------------------------
# Bottom housing
# --------------------------------------------------------------------------
def bottom_housing(variant: str, p: Params = P) -> Part:
    h = box(-p.body / 2, p.body / 2, -p.body / 2, p.body / 2, 0, p.plate_top)
    h += box(-p.flange / 2, p.flange / 2, -p.flange / 2, p.flange / 2,
             p.plate_top, p.plate_top + p.flange_t)
    top = p.plate_top + p.flange_t
    inner = p.body - 2 * p.wall
    h -= rrect_prism(inner, 0.5, p.floor, top)

    # centre post
    h += cyl(p.post_d, -p.post_len, 0)
    # dome locating recess
    h -= cyl(p.seat_d, p.seat_z, p.floor)
    # bottom-out pads under the slider wings (E and W)
    for s in (1, -1):
        x0, x1 = p.stop_pad_x
        pad = box(x0, x1, -p.stop_pad_y / 2, p.stop_pad_y / 2, p.stop_pad_bottom, p.plate_top + 0.6)
        h += pad if s > 0 else mirror_x(pad)

    # plate clips: ramped wedges on the N and S faces, flat top catches the plate
    pt_bottom = p.plate_top - p.plate_t
    prof = Polygon(
        (p.body / 2 - 0.01, p.clip_ramp_bottom),
        (p.body / 2 + p.clip_protrusion, pt_bottom - 0.05),
        (p.body / 2 + p.clip_protrusion, pt_bottom),
        (p.body / 2 - 0.01, pt_bottom),
        align=None,
    )
    clip = extrude(Plane.YZ.offset(-p.clip_w / 2) * prof, amount=p.clip_w)
    h += clip
    h += mirror_y(clip)

    # locating holes for the top-housing pegs
    px, py = p.peg_xy
    for sx in (1, -1):
        for sy in (1, -1):
            h -= cyl(p.peg_d + 0.1, top - p.peg_h - 0.1, top, sx * px, sy * py)

    if variant == "L":
        h -= leaf_cutouts(p)
    return h


def leaf_cutouts(p: Params = P) -> Part:
    """Slots, groove and pin holes for the two leaves (clearance 0.05-0.1)."""
    c = 0.05
    x0, x1 = p.stat_leaf_x
    y0, y1 = p.stat_leaf_y
    cut = box(x0 - c, x1 + c, y0 - c, y1 + c, p.leaf_base_z - c, p.floor + 0.01)
    # moving leaf neck slot
    my0 = p.move_leaf_y0
    cut += box(p.neck_x[0] - c, p.neck_x[1] + c, my0 - c, my0 + p.move_leaf_t + c,
               p.leaf_base_z - c, p.floor + 0.01)
    # foot groove (open from above so the leaf drops in)
    cut += foot_bar(p, grow=0.1, z0=p.foot_z[0] - 0.05, z1=p.floor + 0.01)
    # pin holes through the floor
    for (px, py) in (p.pin1, p.pin2):
        cut += box(px - p.pin_w / 2 - c, px + p.pin_w / 2 + c,
                   py - p.pin_t / 2 - c, py + p.pin_t / 2 + c, -0.01, p.floor)
    return cut


def foot_bar(p: Params, grow=0.0, z0=None, z1=None) -> Part:
    """Horizontal strip from the moving-leaf neck to pin 1."""
    z0 = p.foot_z[0] if z0 is None else z0
    z1 = p.foot_z[1] if z1 is None else z1
    ax, ay = (p.neck_x[0] + p.neck_x[1]) / 2, p.move_leaf_y0 + p.move_leaf_t / 2
    bx, by = p.pin1
    length = math.hypot(ax - bx, ay - by) + p.foot_w + 2 * grow
    ang = math.degrees(math.atan2(ay - by, ax - bx))
    bar = Box(length, p.foot_w + 2 * grow, z1 - z0, align=MIN)
    return Pos((ax + bx) / 2, (ay + by) / 2, z0) * Rot(0, 0, ang) * bar


# --------------------------------------------------------------------------
# Top housing
# --------------------------------------------------------------------------
def top_housing(p: Params = P) -> Part:
    z0 = p.plate_top + p.flange_t
    z1 = p.housing_top
    outer = loft([Plane.XY.offset(z0) * RectangleRounded(p.flange, p.flange, 0.8),
                  Plane.XY.offset(z1) * RectangleRounded(p.top_size, p.top_size, 0.8)])
    zi = z1 - p.top_plate_t
    taper = (p.flange - p.top_size) / (z1 - z0)
    w0 = p.flange - 2 * p.wall
    wi = w0 - taper * (zi - z0)
    inner = loft([Plane.XY.offset(z0) * RectangleRounded(w0, w0, 0.5),
                  Plane.XY.offset(zi) * RectangleRounded(wi, wi, 0.5)])
    t = outer - inner
    # slider opening through the top plate
    t -= rrect_prism(p.bore, p.bore_r, zi - 0.1, z1 + 0.1)

    # guide sleeve, reaching down into the bottom housing
    sleeve = rrect_prism(p.sleeve_out, 1.1, p.sleeve_bottom, zi) - \
        rrect_prism(p.bore, p.bore_r, p.sleeve_bottom - 0.1, zi + 0.1)
    # wing slots E/W (full sleeve height, closed above by the top plate)
    for s in (1, -1):
        slot = box(p.bore / 2 - 0.2, p.sleeve_out / 2 + 0.2,
                   -p.wing_slot_y / 2, p.wing_slot_y / 2, p.sleeve_bottom - 0.1, zi)
        sleeve -= slot if s > 0 else mirror_x(slot)
    # north slot for the L actuator rib (harmless on H)
    sleeve -= box(p.rib_slot_x[0], p.rib_slot_x[1], p.bore / 2 - 0.2, p.sleeve_out / 2 + 0.2,
                  p.sleeve_bottom - 0.1, p.rib_slot_top)
    t += sleeve

    # locating pegs into the bottom-housing flange
    px, py = p.peg_xy
    for sx in (1, -1):
        for sy in (1, -1):
            t += cyl(p.peg_d, z0 - p.peg_h, z0 + 0.01, sx * px, sy * py)
    return t


# --------------------------------------------------------------------------
# Slider
# --------------------------------------------------------------------------
def slider(variant: str, p: Params = P) -> Part:
    zt = p.housing_top
    s = rrect_prism(p.block, p.block_r, p.block_bottom, zt)
    # MX + stem
    s += box(-p.stem_w / 2, p.stem_w / 2, -p.stem_x_arm / 2, p.stem_x_arm / 2, zt - 0.01, zt + p.stem_h)
    s += box(-p.stem_y_arm / 2, p.stem_y_arm / 2, -p.stem_w / 2, p.stem_w / 2, zt - 0.01, zt + p.stem_h)
    # wings: retention (upper stop) and bottom-out
    for sgn in (1, -1):
        w = box(p.wing_x[0] - 0.01, p.wing_x[1], -p.wing_y / 2, p.wing_y / 2, *p.wing_z)
        s += w if sgn > 0 else mirror_x(w)
    # pocket that centres the dome crown
    s -= cyl(p.crown_pocket_d, p.block_bottom - 0.01, p.block_bottom + p.crown_pocket_depth)

    if variant == "L":
        x0, x1 = p.rib_x
        y0, y1 = p.rib_y
        z0, z1 = p.rib_z
        rib = box(x0, x1, y0, y1, z0, z1)
        # chamfer the top-north edge so the leaf is cammed back open on return
        c = p.rib_chamfer
        wedge = extrude(Plane.YZ.offset(x0 - 0.01) * Polygon(
            (y1 - c, z1 + 0.01), (y1 + 0.01, z1 + 0.01), (y1 + 0.01, z1 - c), align=None),
            amount=(x1 - x0) + 0.02)
        s += rib - wedge
    elif variant == "H":
        d = p.magnet_d + p.magnet_fit
        z0 = p.block_bottom + p.crown_pocket_depth - 0.01
        s -= cyl(d, z0, z0 + p.magnet_h + 0.1)
    return s


def magnet(p: Params = P) -> Part:
    z0 = p.block_bottom + p.crown_pocket_depth + 0.05
    return cyl(p.magnet_d, z0, z0 + p.magnet_h)


# --------------------------------------------------------------------------
# Dome and spring (reference shapes; the dome is also the mould core shape)
# --------------------------------------------------------------------------
def dome(p: Params = P, travel: float = 0.0) -> Part:
    """Dome at a given travel. At rest it is the moulded shape; under travel the
    crown moves down with the slider and the cone is redrawn shorter. That is a
    schematic of the collapse (it does not conserve the wall length), good
    enough for clearance checks and section views."""
    z = p.seat_z
    d = cyl(p.dome_flange_od, z, z + p.dome_flange_t) - \
        cyl(p.dome_flange_id, z - 0.01, z + p.dome_flange_t + 0.01)
    zb = z + p.dome_flange_t
    zc = max(p.dome_crown_bottom - travel, zb + 2 * p.dome_wall_t)
    shift = zc - p.dome_crown_bottom
    h = zc - zb
    r0, r1 = p.dome_wall_r
    theta = math.atan2(r0 - r1, h)
    dt = min(p.dome_wall_t / math.cos(theta), r1 - 0.2)
    wall = Pos(0, 0, zb) * Cone(r0, r1, h, align=MIN) - \
        Pos(0, 0, zb - 0.001) * Cone(r0 - dt, r1 - dt, h + 0.002, align=MIN)
    d += wall
    d += cyl(2 * r0, zb - 0.01, zb + 0.01) - cyl(p.dome_flange_id, zb - 0.1, zb + 0.1)
    crown = cyl(p.dome_crown_od, p.dome_crown_bottom - 0.01, p.dome_crown_top) - \
        cyl(p.dome_crown_id, p.dome_crown_bottom - 0.1, p.dome_crown_top - p.dome_crown_ceiling)
    d += Pos(0, 0, shift) * crown
    return d


def spring_compression(p: Params, travel: float) -> float:
    return max(0.0, travel - (p.travel - p.spring_engage))


def spring(p: Params = P, travel: float = 0.0) -> Part:
    h = p.spring_free_h - spring_compression(p, travel) - p.spring_wire
    r0, r1 = p.spring_r
    pitch = h / p.spring_turns
    cone_angle = -math.degrees(math.atan2(r0 - r1, h))
    z0 = p.seat_z + p.spring_wire / 2
    path = Helix(pitch, h, r0, center=(0, 0, z0), cone_angle=cone_angle)
    start = path @ 0
    tangent = path % 0
    section = Plane(origin=start, z_dir=tangent) * Circle(p.spring_wire / 2)
    return sweep(section, path=path)


# --------------------------------------------------------------------------
# Leaves (L)
# --------------------------------------------------------------------------
def stationary_leaf(p: Params = P) -> Part:
    x0, x1 = p.stat_leaf_x
    y0, y1 = p.stat_leaf_y
    leaf = box(x0, x1, y0, y1, p.leaf_base_z, p.leaf_top_z)
    px, py = p.pin2
    leaf += box(px - p.pin_w / 2, px + p.pin_w / 2, py - p.pin_t / 2, py + p.pin_t / 2,
                -p.pin_len, p.leaf_base_z + 0.01)
    return leaf


def moving_leaf(p: Params = P, open_: bool = True) -> Part:
    """Moving leaf. open_=True: held open by the rib (rest); False: closed on the
    stationary leaf. Modelled as a rigid flip of the upper part, which is enough
    for clearance checks; the real leaf bends along the neck."""
    y0 = p.move_leaf_y0
    t = p.move_leaf_t
    neck = box(p.neck_x[0], p.neck_x[1], y0, y0 + t, p.leaf_base_z, p.head_z[0] + 0.01)
    head = box(p.head_x[0], p.head_x[1], y0, y0 + t, *p.head_z)
    dimple = box(p.dimple_x[0], p.dimple_x[1], y0 - p.dimple_h, y0 + 0.01, *p.dimple_z)
    upper = head + dimple
    if not open_:
        gap = y0 - p.dimple_h - p.stat_leaf_y[1]
        upper = Pos(0, -gap, 0) * upper
    leaf = neck + upper
    leaf += foot_bar(p)
    px, py = p.pin1
    leaf += box(px - p.pin_w / 2, px + p.pin_w / 2, py - p.pin_t / 2, py + p.pin_t / 2,
                -p.pin_len, p.foot_z[1])
    return leaf


# --------------------------------------------------------------------------
# Reference: plate and PCB
# --------------------------------------------------------------------------
def plate(p: Params = P) -> Part:
    u = p.unit
    return box(-u / 2, u / 2, -u / 2, u / 2, p.plate_top - p.plate_t, p.plate_top) - \
        box(-p.plate_cutout / 2, p.plate_cutout / 2, -p.plate_cutout / 2, p.plate_cutout / 2,
            p.plate_top - p.plate_t - 0.1, p.plate_top + 0.1)


def pcb(p: Params = P) -> Part:
    u = p.unit
    b = box(-u / 2, u / 2, -u / 2, u / 2, -p.pcb_t, 0)
    b -= cyl(4.0, -p.pcb_t - 0.1, 0.1)
    for (x, y) in (p.pin1, p.pin2):
        b -= cyl(1.5, -p.pcb_t - 0.1, 0.1, x, y)
    return b


def parts(variant: str, p: Params = P, travel: float = 0.0) -> dict[str, tuple[Part, str]]:
    """Assembly at a given travel (slider moved down, dome and spring compressed
    schematically)."""
    down = Pos(0, 0, -travel)
    out = {
        "bottom_housing": (bottom_housing(variant, p), "housing"),
        "top_housing": (top_housing(p), "housing2"),
        "slider": (down * slider(variant, p), "slider"),
        "dome": (dome(p, travel), "dome"),
        "spring": (spring(p, travel), "spring"),
    }
    if variant == "L":
        closed = travel > p.actuation + 0.05
        out["stationary_leaf"] = (stationary_leaf(p), "metal")
        out["moving_leaf"] = (moving_leaf(p, open_=not closed), "metal2")
    else:
        out["magnet"] = (down * magnet(p), "magnet")
    return out
