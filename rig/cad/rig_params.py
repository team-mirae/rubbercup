# SPDX-FileCopyrightText: 2026 Mirae Research
# SPDX-License-Identifier: Apache-2.0
"""Force-displacement rig: design parameters.

All lengths in mm. Rig frame: z = 0 is the top of the base board, +z up.
The probe axis is x = y = 0. +y points back, towards the column; the
keyboard or fixture under test sits in front of the column (y < column).

Values marked [BUY] are dimensions of bought parts: check them against the
part you receive before printing (sellers differ). [CHECK] marks a value
that is a fair guess from photos or catalogue drawings.
"""
from dataclasses import dataclass, field


@dataclass(frozen=True)
class RigParams:
    # ---- base board (not printed: 18 mm plywood or 6 mm aluminium plate) --
    base_x: float = 300.0
    base_y: float = 260.0
    base_t: float = 18.0
    base_y0: float = -160.0         # front edge of the base board

    # ---- column: 2040 aluminium extrusion, 20 series (6 mm slot) [BUY] ---
    col_w: float = 40.0             # along x
    col_d: float = 20.0             # along y
    col_h: float = 330.0
    col_slot: float = 6.2
    col_slot_depth: float = 6.0

    # ---- linear guide: MGN12 rail + MGN12H block [BUY] -------------------
    rail_w: float = 12.0
    rail_h: float = 8.0
    rail_len: float = 200.0
    rail_z0: float = 60.0           # bottom end of the rail
    rail_pitch: float = 25.0        # M3 holes
    blk_w: float = 27.0
    blk_l: float = 45.4
    blk_h: float = 13.0             # rail bottom to block top
    blk_holes: tuple = (20.0, 20.0) # M3, x by z

    # ---- carriage plate (printed) ---------------------------------------
    cp_t: float = 8.0
    cp_x: tuple = (-24.0, 40.0)
    cp_z: tuple = (-62.0, 30.0)     # relative to the block centre
    insert_d: float = 4.2           # M3 heat-set insert hole
    m3_clear: float = 3.4
    m3_nut_af: float = 5.7          # nut trap across flats (+0.2 clearance)
    m3_nut_t: float = 2.6
    m4_clear: float = 4.5
    m5_clear: float = 5.5

    # ---- lead screw: Tr8x2 (lead 2 mm, single start), 300 mm [BUY] ------
    screw_d: float = 8.0
    screw_lead: float = 2.0
    screw_len: float = 300.0
    screw_x: float = 26.0
    screw_dy: float = 33.0          # screw axis in front of the column face
    # anti-backlash nut, flange type [BUY][CHECK]
    nut_flange_d: float = 22.0
    nut_flange_t: float = 3.5
    nut_body_d: float = 10.2
    nut_body_l: float = 15.0        # below the flange (spring section included)
    nut_pcd: float = 16.0
    nut_tab_t: float = 6.0

    # ---- top: motor, coupler, fixed bearing [BUY] -----------------------
    motor_w: float = 42.3           # NEMA 17
    motor_l: float = 40.0
    motor_hole_pitch: float = 31.0  # M3
    motor_boss_d: float = 22.0
    motor_boss_h: float = 2.0
    motor_shaft_d: float = 5.0
    motor_shaft_l: float = 22.0
    coupler_d: float = 19.0         # bellows coupler 5 mm to 8 mm
    coupler_l: float = 25.0
    kfl_l: float = 48.0             # KFL08 two-bolt flange bearing [CHECK]
    kfl_w: float = 27.0
    kfl_t: float = 11.5
    kfl_hole_pitch: float = 37.0    # M5? holes are 5.3 mm
    kfl_hub_d: float = 15.0
    mm_plate_t: float = 7.0         # motor-mount plates
    mm_gap: float = 38.0            # top plate underside to lower plate top

    # ---- load cell: TAL221 class straight bar, 200 g [BUY][CHECK] -------
    cell_l: float = 47.0            # along y
    cell_w: float = 12.0            # along x
    cell_t: float = 6.0             # along z (= load direction, holes run along z)
    cell_hole_ends: tuple = (4.0, 9.0)   # hole centres from each end [MEASURE]
    cell_cap_g: float = 200.0
    cell_mount_d: float = 14.0      # depth of the fixed-end block along y
    cell_drop: float = 45.0         # cell underside below the block centre

    # ---- probe ----------------------------------------------------------
    probe_ahead: float = 6.0        # probe axis in front of the cell's free end
    tip_d: float = 6.0              # dowel pin / tip shank
    tip_len: float = 30.0
    holder_h: float = 14.0
    tip_stick: float = 16.0         # tip below the holder

    # ---- homing switch: KW10/V-type micro switch, roller lever [BUY] ----
    sw_l: float = 20.0
    sw_w: float = 6.4
    sw_h: float = 10.2
    sw_hole_pitch: float = 9.5      # M2

    # ---- switch fixture (printed) ---------------------------------------
    fx_pcb_top: float = 14.0        # emulated PCB top above the base board
    fx_size: float = 44.0
    fx_mount_pitch: float = 32.0    # M4 slots along x
    fx_slot_len: float = 10.0
    fx_channel_w: float = 13.0      # under-floor channel along y
    # Hall sled: DRV5055 in TO-92 (LPG), flat face up [CHECK]
    to92_w: float = 4.2
    to92_l: float = 3.4
    to92_t: float = 1.6
    hall_gap: float = 0.3           # below the centre-post tip
    sled_w: float = 9.6
    sled_head_w: float = 4.6
    sled_head_l: float = 6.0

    # ---- bare-dome fixture (printed) ------------------------------------
    df_seat_z: float = 10.0         # dome seat floor above the base board
    df_d: float = 36.0
    df_plunger_d: float = 7.0       # = slider block across flats
    df_bore: float = 7.25
    df_flange_d: float = 12.0
    df_plunger_above: float = 6.0   # plunger top above the sleeve top at rest + travel

    # ---- reference: the keyboard height range the rig must reach ---------
    reach_low: float = 18.0         # lowest tip z needed (switch fixture, bottom-out)
    reach_high: float = 120.0       # tip z needed to clear a keyboard

    @property
    def col_y0(self) -> float:
        """Front face of the column."""
        return self.probe_ahead + self.cell_l + self.cp_t + self.blk_h

    @property
    def col_x0(self) -> float:
        """Column centre x: rail on the column's west slot (x = 0)."""
        return self.col_w / 4

    @property
    def screw_y(self) -> float:
        return self.col_y0 - self.screw_dy

    @property
    def cp_front(self) -> float:
        return self.col_y0 - self.blk_h - self.cp_t

    @property
    def blk_zc_range(self) -> tuple:
        half = self.blk_l / 2
        return (self.rail_z0 + half, self.rail_z0 + self.rail_len - half)

    @property
    def tip_below_blk(self) -> float:
        return self.cell_drop + self.holder_h + self.tip_stick

    @property
    def steps_per_mm(self) -> float:
        return 200 * 16 / self.screw_lead


R = RigParams()
