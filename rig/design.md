# Rig design (v0)

A vertical single-axis press: a probe on a load cell, driven down onto one switch
by a stepper and lead screw, logging force against position on the way down and up.
Goal: force curves good to **0.1 gf (≈ 1 mN)** and **≈ 5 µm** travel, so that
rubbercup prototypes can be compared with each other and with Topre and MX switches.

![rig](img/rig_iso.png)

## Architecture

```
 NEMA 17 ── bellows coupler ── Tr8×2 screw ── anti-backlash nut ── carriage on MGN12H
 (top)       KFL08 + 2 collars take thrust                          │
                                                                   ├─ bias mass, 180 g steel
                                                                   └─ 200 g bar load cell ── probe Ø6
                                                                                              │
                                                                     fixture on the base ── switch
 Pico (RP2040): STEP/DIR to TMC2209, HX711 at 80 SPS, Hall ADC, contact input, home + stop switches
 zimaboard: rig/host/rig.py over USB serial, writes data/curves/*.csv
```

- **Frame**: a 330 mm 2040 column on a 300 × 260 mm base board, three corner
  brackets. The rail (MGN12, 200 mm) sits in the column's front slot; the motor
  mount bolts to the top of the column and carries the motor, the KFL08 fixed
  bearing and the coupler. The screw hangs from the bearing; its lower end is free.
- **Carriage**: MGN12H block, printed plate, anti-backlash nut on a ribbed tab,
  a steel bias mass, and the load cell cantilevered forward from a printed mount.
  The probe holder clamps a Ø 6 shank 6 mm ahead of the cell's free end, so the
  probe line clears the cell bolts. Throat (column face to probe axis): 74 mm.
- **Reach**: the probe tip travels from 7.7 mm to 162 mm above the base. Fixtures
  put the switch top near 30 mm; a keyboard up to ≈ 120 mm tall also fits under it.
- **Fixtures** (printed, bolted to the base with slotted ears for ±1.7 mm of
  centring): a switch fixture that copies an MX plate (1.5 mm, 14 mm cut-out) over
  an emulated PCB with the centre-post, pin and 5-pin holes, plus a Hall sled that
  slides in under the post; and a bare-dome fixture (seat, sleeve, plunger) for
  measuring a dome and spring without a housing. `tip_center` (a cone) centres a
  fixture under the probe; `tip_mx` presses an MX stem directly, no keycap.

Renders: `img/rig_side.png`, `img/carriage.png`, `img/fixture_H_rest.png`,
`img/fixture_H_bottom.png`, `img/dome_fixture.png`. Fit checks: `cad/rig_check.py`.

### Why these choices

- **Screw, not a belt or a spring scale**: Tr8 × 2 with 16 microsteps is
  **0.625 µm per microstep**, slow and smooth enough at 0.1–0.5 mm/s without any
  gearing, and stiff in the load direction. Lead 2 mm also barely back-drives.
- **Bias mass**: switch forces push the probe up (≤ 1.5 N). The carriage with the
  mass weighs ≈ 3.3 N, so the nut and the bearing always carry load the same way
  and the screw's play never changes sides during a stroke. The anti-backlash nut
  is the second line; lost motion left over is measured and corrected.
- **Fixed bearing at the top, collars both sides**: the motor's own bearings never
  take the screw's thrust.
- **Bar cell under the carriage, probe ahead of it**: one cell, short force path,
  no lever arm between the cell and the probe line beyond the 6 mm offset (which
  only changes the calibration constant, and calibration measures that).
- **HX711 at 80 SPS**: cheap, quiet enough (below), and the rate gives a sample
  every 2.5 µm at 0.2 mm/s.
- **Pico + zimaboard**: the Pico does the real-time part (steps and samples, all
  stamped with one clock); the zimaboard does files, corrections and plots, in
  plain Python with no extra packages.

## Resolution budget

### Force

| Item | Value | Basis |
|---|---|---|
| Cell output at 200 g | 1.8–3.0 mV | 0.6–1.0 mV/V × ≈ 3.0 V excitation (HX711 board on 3.3 V) |
| Sensitivity | 9–15 µV per gf | |
| HX711 input noise, 80 SPS, gain 128 | 90 nV rms | HX711 datasheet |
| Noise in force | **0.006–0.01 gf rms** | datasheet noise over sensitivity |
| Expected in practice | ≤ 0.05 gf rms | ×2–5 for wiring, motor interference and drift |
| Target | 0.1 gf | |

Accuracy then rests on calibration (pocket scale to 0.01 g, weights as a cross
check) and on the cell's own nonlinearity and creep, which the cell's sheet gives;
for this class it is usually in the 0.05 % of full scale range, ≈ 0.1 gf.
Overload: the firmware stops any motion at 1.3 × the run's stop force; the cell's
safe overload is 150 % of 200 g.

### Travel

| Item | Value | Notes |
|---|---|---|
| Step | 0.625 µm | 2 mm lead / (200 × 16) |
| Microstep error | ≈ ±0.6 µm | ±5 % of a full step (12.5 µm), typical hybrid stepper |
| Lead error | ≈ 0.7 µm over 4 mm | rolled screw, ≈ 0.05 mm per 300 mm |
| Sample spacing | 2.5 µm | 80 SPS at 0.2 mm/s |
| ADC delay | ≈ 20–25 ms (≈ 5 µm at 0.2 mm/s) | measured and corrected |
| Compliance | 0.5–2 µm per gf (estimate) | cell bending + printed parts; measured on the anvil and corrected: at a 50 gf peak that is 25–100 µm before correction |
| Lost motion at reversal | a few µm | bias mass + anti-backlash nut; measured and corrected |
| Expected after corrections | **≈ ±5 µm** | |

The host corrects, in order: ADC delay (each force is paired with the stage
position at its own time minus the delay), lost motion on the up-stroke,
compliance (tip = stage − C × F), and the zero (travel 0 where the down-stroke
force first reaches 0.5 gf). `cal-compliance` measures C, the delay and the lost
motion together: on a rigid anvil the down and up lines are apart by
2 × speed × delay + lost motion, so two speeds separate the two.

### Contacts and Hall

- **Contact** (rubbercup-L, or any MX switch): the switch pins go to a Pico input,
  sampled with every force sample, so actuation and reset land on the curve to
  within one sample (2.5 µm at 0.2 mm/s).
- **Hall** (rubbercup-H): a DRV5055A1 sits in the sled 0.3 mm under the centre-post
  tip. With the Ø 3 × 2 magnet, the field is estimated at ≈ 2 mT at rest and
  ≈ 7.5 mT at bottom-out (the magnet's bottom is 6.55 mm above the sensor face
  there), so ≈ 120 to 450 mV above the 1.65 V midpoint, on a 0.8 mV/count ADC
  averaged 8×. That gives the switch's own Hall curve against travel, which is
  what a Hall-effect board would see (the board's sensor sits a little lower,
  under the PCB).

## Speeds and timing

- Default stroke: 0.2 mm/s both ways, 0.5 s dwell at the bottom, reversing at
  120 gf or 4.6 mm past touch, whichever comes first. 0.3 mm/s or less keeps the
  curve's shape; faster runs are fine for repeatability checks.
- Before each run the probe touches the switch at 0.5 mm/s (0.5 gf threshold),
  backs off 0.5 mm, re-tares, and strokes from there.
- All timestamps are the Pico's; position is latched when each conversion is read.

## Safety

- Firmware: force limit on every sample (1.3 × stop force), soft limit below the
  part (`ZMAX`, set per run from the touch point), home switch on the way up,
  stop button, `STOP` from the host, and an abort if the HX711 stops delivering
  for 250 ms. Motion commands are refused until the rig is homed.
- Switches are wired normally closed, so a broken wire reads as tripped.
- The screw can push far harder than the cell takes (tens of newtons even at a low
  driver current), so the cell's only protection is the firmware. Keep the stop
  button in reach on the first runs and after firmware changes. Set the driver
  current low (≈ 0.4 A rms is plenty: the motor only lifts ≈ 340 g).

## Open items

- Bought-part dimensions marked [CHECK] in `bom.md`, and the load cell's hole
  positions (`cell_hole_ends`, [MEASURE]), are from typical listings: measure the
  parts you get before printing.
- The firmware has been run only on a host-side simulator (`firmware/sim/`), not
  yet built for the RP2040 or run on hardware.
- The compliance estimate above is a guess until the first anvil run.
