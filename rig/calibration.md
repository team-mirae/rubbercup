# Calibration

Do these once after building, then again after changing the cell, the probe
holder or anything in the force path. Results go to `rig/host/calibration.json`
(not committed; every curve's `raw/*.json` keeps a copy of the calibration it
used, and `rig.py process` re-applies a new one to old raw files).

All commands run from the repo root on the zimaboard:
`python rig/host/rig.py [--port /dev/ttyACM0] <command>`.

## 0. Bring-up

1. `info`: check `fw`, `home_sw=0`, `estop=0`, and `rate_mhz` ≈ 80000. 10000 means
   the HX711's RATE pin is low (wiring.md).
2. Press the home switch by hand and run `info` again: `home_sw=1`. Same for the stop
   button (`estop=1`, released after).
3. `home`. The carriage goes up to the switch, backs off, touches again slowly and
   stops 0.5 mm below it. If it goes down instead, flip `DIR_DOWN` in the firmware.
4. `live`, then press the probe up gently with a finger: the number should change
   smoothly with no jumps. The tare's spread (printed at the start) should be
   ≤ 0.05 gf once the cell is calibrated.

## 1. Force: counts per gf

**Scale (primary).** The probe presses a 0.01 g pocket scale exactly as it presses
a switch, so the cell is calibrated in the direction and the load path it is used in.

1. Put the scale on the base under the probe; switch it on and tare it with nothing on it.
2. `goto` to a few mm above the pan (`goto 140`, then smaller steps).
3. `cal-force --method scale --from-mm <that position>`. The rig tares the cell,
   touches the pan, then creeps up to ≈ 20, 50, 100 and 150 gf; at each, read the
   scale once it settles and type the reading in g.
4. Check the printed worst residual: ≤ 0.1 gf is good. If it is larger, look for the
   pan rocking or the scale's own creep (read it at the same delay each time).

**Hanging weights (cross-check).** Hang 10, 20, 50, 100 g from the probe holder's
clamp screw with a light hook; run `cal-force --method hang` and type each mass.
Hanging loads the cell in tension, so the sign flips; the fit takes care of that.
The gain should agree with the scale's within ≈ 0.2 %. A bigger gap means one of
the two references is off, or the cell is nonlinear around zero.

The scale's own accuracy sets the floor: check it with its calibration weight first.

## 2. Compliance, ADC delay and lost motion

Put the steel anvil on the base under the probe, with the flat Ø 6 steel dowel in
the holder. Then:

```
python rig/host/rig.py goto <a few mm above the anvil>
python rig/host/rig.py cal-compliance --from-mm <that position>
```

It strokes into the anvil at 0.02 and 0.2 mm/s, three times each, to 150 gf, and
fits stage position against force on the way down and up:

- the slope is the rig's **compliance** C (µm per gf): how far the probe gives way
  under load. A steel anvil barely moves, so the slope is the rig itself;
- the gap between the down and up lines is 2 × speed × delay + lost motion, so the
  two speeds give the **ADC delay** (≈ 20–25 ms expected) and the **lost motion**.

The three repeats at each speed should agree within ≈ 0.5 µm on the gap. A
negative lost motion means the delay fit is off: run more repeats.

## 3. Dial indicator check (optional, recommended once)

With the indicator's tip on top of the carriage plate:

1. `goto 100`, zero the indicator, `goto 101`, read: 1.000 mm ± 0.003. Repeat at a
   few heights to see the screw's lead error.
2. `goto 101`, `goto 100.5`, `goto 101`: the reading should return to the same
   value within the fitted lost motion.

## 4. Reference runs

Measure one switch you know well, e.g. a stock Topre 45 g or an MX Red, ten times:

```
python rig/host/rig.py measure --switch topre45 --sample ref1 --runs 10 --from-mm <just above>
python rig/host/rig.py summary data/curves/topre45_ref1_*.csv
```

Peak force should repeat within ≈ 0.2 gf and the actuation point within ≈ 10 µm.
Keep this switch as the rig's reference and re-run it whenever something changes.

## What each run records

`measure` writes, per stroke:
- `data/curves/<switch>_<sample>_<YYYYMMDD>-<run>.csv`: the curve (format in
  `data/curves/README.md`);
- `data/curves/raw/<same>.raw.csv`: firmware samples as received;
- `data/curves/raw/<same>.json`: settings, tare, calibration used, summary;
- `data/curves/raw/<switch>_<sample>_<YYYYMMDD>.png`: the runs of that command, plotted.
