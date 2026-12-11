# SPDX-FileCopyrightText: 2026 Mirae Research
# SPDX-License-Identifier: Apache-2.0
"""rubbercup design parameters.

All lengths in mm. Global frame: z = 0 is the PCB top surface, +z up,
+y is "north" (the MX contact-pin side), origin on the switch centre.

Values marked [MX] come from the Cherry MX interface (plate, footprint,
keycap mount). Values marked [MEASURE] are placeholders until real parts
(Topre domes and springs) are measured on the rig.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Params:
    # ---- MX interface -------------------------------------------------
    plate_top: float = 5.0          # [MX] plate top above PCB top
    plate_t: float = 1.5            # [MX] plate thickness
    plate_cutout: float = 14.0      # [MX]
    unit: float = 19.05             # [MX] key pitch
    pcb_t: float = 1.6              # [MX]
    housing_top: float = 11.6       # [MX] housing top above PCB top
    flange: float = 15.6            # [MX] outer width at the plate
    stem_h: float = 3.7             # [MX] height of the + above the slider platform
    stem_w: float = 4.0             # [MX] + span
    stem_x_arm: float = 1.27        # [MX] thickness of the arm lying along X
    stem_y_arm: float = 1.08        # [MX] thickness of the arm lying along Y
    pin_len: float = 3.3            # [MX] pin length below PCB top
    pin_w: float = 1.2              # contact pin cross-section (fits Ø1.5 holes / hotswap)
    pin_t: float = 0.5
    pin1: tuple = (-3.81, 2.54)     # [MX]
    pin2: tuple = (2.54, 5.08)      # [MX]
    post_d: float = 3.9             # [MX] centre post (Ø4.0 hole)
    post_len: float = 3.0

    # ---- travel -------------------------------------------------------
    travel: float = 4.0
    actuation: float = 2.2          # Topre-like
    reset: float = 1.6              # Topre-like (H: firmware; L: ~= actuation)

    # ---- bottom housing ----------------------------------------------
    body: float = 13.9              # below-plate body width (14.0 cutout)
    flange_t: float = 0.8           # sits on the plate: z 5.0..5.8
    wall: float = 0.9
    floor: float = 1.0
    seat_d: float = 10.1            # dome locating recess
    seat_depth: float = 0.3
    stop_pad_x: tuple = (4.6, 6.05) # bottom-out pads under the slider wings
    stop_pad_y: float = 2.6
    stop_pad_bottom: float = 3.0   # hung off the E/W walls, clear of the dome
    clip_w: float = 5.0             # plate clip wedge (N/S faces)
    clip_protrusion: float = 0.3
    clip_ramp_bottom: float = 2.2
    peg_d: float = 1.0              # top/bottom housing locating pegs
    peg_h: float = 0.6
    peg_xy: tuple = (7.35, 4.0)

    # ---- top housing ---------------------------------------------------
    top_size: float = 13.0          # outer width at the top (taper from flange)
    top_plate_t: float = 1.0
    bore: float = 7.2               # slider guide, rounded square
    bore_r: float = 0.7
    sleeve_out: float = 8.8
    sleeve_bottom: float = 4.4      # guide sleeve reaches into the bottom housing
    wing_slot_y: float = 2.5
    rib_slot_x: tuple = (-1.45, -0.55)
    rib_slot_top: float = 8.9

    # ---- slider (rest position) ---------------------------------------
    block: float = 7.0
    block_r: float = 0.6
    block_bottom: float = 6.8       # bottom face at rest
    crown_pocket_d: float = 5.4
    crown_pocket_depth: float = 0.4
    wing_x: tuple = (3.5, 5.2)
    wing_y: float = 2.2
    wing_z: tuple = (9.6, 10.6)     # wing top meets the top plate underside = upper stop
    # L: actuator rib on the north face, holds the moving leaf open
    rib_x: tuple = (-1.3, -0.7)
    rib_y: tuple = (3.4, 5.65)
    rib_z: tuple = (6.8, 8.7)
    rib_chamfer: float = 0.3
    # H: magnet pocket (axial NdFeB disc)
    magnet_d: float = 3.0
    magnet_h: float = 2.0
    magnet_fit: float = 0.1

    # ---- dome [MEASURE] ------------------------------------------------
    dome_flange_od: float = 10.0
    dome_flange_id: float = 7.2
    dome_flange_t: float = 0.6
    dome_wall_t: float = 0.5        # normal thickness of the collapsing cone
    dome_wall_r: tuple = (4.8, 2.6) # outer radius at base / at crown
    dome_crown_bottom: float = 6.3  # short solid crown on a tall collapsing cone
    dome_crown_top: float = 7.2     # = slider pocket ceiling at rest
    dome_crown_od: float = 5.2
    dome_crown_id: float = 3.6      # recess that locates the spring top
    dome_crown_ceiling: float = 0.6

    # ---- conical spring [MEASURE] ---------------------------------------
    spring_r: tuple = (3.0, 1.5)    # mean radius base / top
    spring_wire: float = 0.25
    spring_engage: float = 1.0      # spring only works in the last 1 mm of travel
    spring_turns: float = 4.5

    # ---- leaves (L) ------------------------------------------------------
    leaf_base_z: float = 0.2
    leaf_top_z: float = 7.6
    stat_leaf_x: tuple = (0.9, 3.4)
    stat_leaf_y: tuple = (5.05, 5.25)
    move_leaf_t: float = 0.12       # phosphor bronze, thin for low drag
    move_leaf_y0: float = 5.65      # inner face of the moving leaf, held open
    neck_x: tuple = (-0.4, 0.8)
    head_x: tuple = (-1.4, 1.9)
    head_z: tuple = (6.4, 7.6)
    dimple_x: tuple = (0.9, 1.9)
    dimple_z: tuple = (6.8, 7.4)
    dimple_h: float = 0.2
    leaf_preload: float = 0.15      # pre-bend past the stationary face
    foot_w: float = 1.0
    foot_z: tuple = (0.3, 0.5)
    leaf_E: float = 110e3           # N/mm², phosphor bronze
    leaf_mu: float = 0.3            # leaf-on-POM friction, rough

    @property
    def seat_z(self) -> float:
        return self.floor - self.seat_depth

    @property
    def spring_free_h(self) -> float:
        ceiling_underside = self.dome_crown_top - self.dome_crown_ceiling
        return ceiling_underside - (self.travel - self.spring_engage) - self.seat_z


P = Params()
