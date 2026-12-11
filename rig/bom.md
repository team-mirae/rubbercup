# Parts list

Everything to buy for one rig, with the specs that matter when choosing between
listings. Quantities include the obvious spares. Dimensions marked **[CHECK]** are
what the CAD assumes: if the part you get differs, change `rig/cad/rig_params.py`
and run `rig_check.py` before printing.

Where to look: in Korea, Devicemart and Eleparts carry the electronics and
Coupang most of the hardware; AliExpress has all of it, slower. Search terms are
given where the trade name is not obvious. No prices here: they move too fast.

## Frame and motion

| # | Part | Spec | Qty | Notes |
|---|---|---|---|---|
| 1 | Aluminium extrusion | 2040, 20-series, 6 mm slot, cut to **330 mm**, ends square | 1 | the column. V-slot or T-slot both fit |
| 2 | Base board | 300 × 260 mm, 18 mm birch plywood, or 6 mm aluminium plate | 1 | plywood is fine; aluminium is flatter and stiffer |
| 3 | Rubber feet | stick-on, Ø 15–20 mm | 4 | |
| 4 | Corner bracket | 20-series cast corner bracket (2020 angle), 20 × 20 mm | 3 | column to base |
| 5 | Linear rail | **MGN12** rail, **200 mm**, with one **MGN12H** block (long), light preload (Z0/ZA) | 1 | rail holes M3 at 25 mm pitch; block W 27, L 45.4, H 13, holes 20 × 20 M3 **[CHECK]** |
| 6 | Lead screw | **Tr8 × 2** (single start, lead 2 mm), **300 mm**, rolled | 1 | search "T8 lead 2mm 300mm". Not the common lead-8 version: its steps are 4× coarser and it can back-drive under the bias mass |
| 7 | Anti-backlash nut | Tr8 × 2 nut with spring preload, flange Ø 22, 4 × Ø 3.5 holes on PCD 16, body Ø 10.2 **[CHECK]** | 1 | must match the screw's lead (2 mm) |
| 8 | Shaft coupler | bellows (or jaw) coupler, **5 mm to 8 mm**, D 19 × L 25 | 1 | bellows: no backlash, takes misalignment |
| 9 | Bearing | **KFL08** 2-bolt flange bearing, 8 mm bore, hole pitch 37 mm **[CHECK]** | 1 | fixed end at the top; takes the screw's thrust |
| 10 | Shaft collar | 8 mm bore, set-screw type | 2 | one each side of the KFL08 |
| 11 | Stepper motor | **NEMA 17**, 1.8°, 40 mm body, 5 mm shaft ≥ 20 mm long, 1.0–1.7 A/phase | 1 | any common 17HS40-class motor |
| 12 | Bias mass | steel block **20 × 25 × 45 mm** (≈ 180 g), 2 × Ø 5.5 holes 24 mm apart on the 20 × 45 face | 1 | cut from 20 × 25 flat bar. Keeps the nut loaded one way (see design.md) |
| 13 | Probe tip | hardened steel dowel pin **Ø 6 × 30 mm** (h6/m6) | 2 | flat end for the anvil and the scale; also the shank size of the printed tips |
| 14 | Home switch | miniature micro switch with roller lever, 20 × 6.4 × 10.2 mm body, 2 × M2 holes 9.5 mm apart **[CHECK]** | 2 | search "KW12 roller micro switch". Wired normally closed |
| 15 | Stop button | latching mushroom stop button, **NC** contact, 22 mm panel type, or any NC push button | 1 | wired normally closed |

## Electronics

| # | Part | Spec | Qty | Notes |
|---|---|---|---|---|
| 16 | Microcontroller | **Raspberry Pi Pico** (RP2040), Pico H or Pico with headers | 1 | USB to the zimaboard; powers the logic at 3.3 V |
| 17 | Load cell | **200 g** straight bar cell, **TAL221 class**: 47 × 12 × 6 mm aluminium, 4 × M3, rated output 0.6–1.0 mV/V, safe overload ≥ 150 % | 2 | second one is a spare: one bad overload bends it. Hole positions vary between makers: measure and set `cell_hole_ends` **[CHECK]** |
| 18 | Load cell amplifier | **HX711** board | 2 | must run at **80 SPS**: pick one with the RATE pin on a jumper or pad, or lift pin 15 and tie it to DVDD (see wiring.md). Boards with separate VCC and VDD pins (SparkFun style) give more signal |
| 19 | Stepper driver | **TMC2209** StepStick module | 1 | standalone mode (STEP/DIR), 16 microsteps |
| 20 | Capacitor | 100 µF, ≥ 25 V electrolytic | 2 | across the driver's motor supply, close to it |
| 21 | Power supply | 12 V DC, ≥ 2 A, with a matching DC jack | 1 | motor only |
| 22 | Hall sensor | **DRV5055A1QLPG** (TO-92), ratiometric, 60 mV/mT at 3.3 V | 2 | under the switch's centre post. A3 version (15 mV/mT) if you test postless switches, where the magnet comes closer |
| 23 | Capacitor | 0.1 µF ceramic | 3 | Hall supply, HX711 supply |
| 24 | Wire | 4-core shielded cable 0.5 m (load cell extension), 2-core 2 m, Dupont jumpers, a small perfboard | 1 set | keep the load cell leads short and away from the motor wires |
| 25 | USB cable | micro-USB to USB-A, data capable | 1 | Pico to zimaboard |

## Fasteners

| # | Part | Qty | Where |
|---|---|---|---|
| 26 | Heat-set insert M3, OD ≈ 4.0–4.6 mm, length 4–5 mm | 25 | printed parts (holes are Ø 4.2) |
| 27 | M3 × 8 socket head | 20 | rail to column (8), block to plate (4), nut to plate (4), motor (4) |
| 28 | M3 × 10 socket head | 6 | load cell ends (4), dome sleeve (2) |
| 29 | M3 × 12 socket head + M3 nut | 4 + 2 | cell mount to plate (2), probe clamp (1) |
| 30 | T-nut M3, 20-series slot 6 | 10 | rail |
| 31 | T-nut M5, 20-series slot 6 | 12 | brackets (6), motor mount (4), endstop mount (1) |
| 32 | M5 × 10 socket or button head | 12 | brackets (6), motor mount (4), endstop mount (1) |
| 33 | M5 × 16 + M5 nut | 2 | KFL08 to motor mount |
| 34 | M5 × 40 + M5 nut + washer | 2 | bias mass through the carriage plate |
| 35 | M2 × 12 + M2 nut | 2 | home switch |
| 36 | M4 × 16, Ø 12 penny washers, and M4 tee nuts for wood (or tapped holes in aluminium) | 4 each | fixture ears to the base: the slotted holes give ±1.7 mm to centre the fixture under the probe |
| 37 | Wood screws Ø 4 × 16, or M5 bolts through an aluminium base | 6 | brackets to base |

## Calibration tools

| # | Part | Spec | Qty | Notes |
|---|---|---|---|---|
| 38 | Pocket scale | **200 g × 0.01 g** jewellery scale, with its calibration weight | 1 | primary force reference: the probe presses it the same way it presses a switch |
| 39 | Calibration weights | 10, 20, 50, 100 g, class M1 or better, with a hook or a small hanger | 1 set | cross-check by hanging (opposite sign, same gain) |
| 40 | Steel anvil | 1-2-3 block, or any hardened ground block ≥ 25 mm thick | 1 | compliance and timing calibration |
| 41 | Dial indicator | 0.001 mm resolution, ≥ 1 mm range, with a magnetic or clamp stand | 1 | optional: checks steps per mm and lost motion directly |

## Printed parts

STLs come from `rig/cad/rig_build.py` (`out/printed/`, with `PRINTING.txt`).

| Part | Qty | Material and orientation |
|---|---|---|
| `carriage_plate` | 1 | PETG or PLA+, flat on its back face, 5 walls, 40 % infill |
| `cell_mount` | 1 | on its bottom face, 100 % infill (in the force path) |
| `probe_holder` | 1 | upside down (cell face on the bed), 100 % infill |
| `motor_mount` | 1 | on its back plate, 5 walls, 40 % infill |
| `endstop_mount` | 1 | on the side pad |
| `switch_fixture` | 1 | SLA resin, or FDM with a 0.2 mm nozzle for the plate cut-out |
| `hall_sled` | 1 | on its base |
| `dome_fixture` | 1 | SLA resin |
| `dome_sleeve` | 1 | SLA resin, upright; ream the bore to 7.25 mm |
| `dome_plunger` | 1 | SLA resin, flange down |
| `tip_mx` | 2 | SLA resin, socket up |
| `tip_center` | 1 | any |
