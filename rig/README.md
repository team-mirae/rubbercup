# Force–displacement rig

A vertical press that drives a probe on a 200 g load cell into one switch and logs
force against travel, down and up, with the switch's contact state and Hall
output on the same samples. Stepper and Tr8 × 2 lead screw (0.625 µm steps),
HX711 at 80 SPS, Raspberry Pi Pico firmware, logging in Python on the zimaboard.
Target: 0.1 gf and ≈ 5 µm.

![rig](img/rig_iso.png)

| | |
|---|---|
| [design.md](design.md) | architecture, resolution budget, safety, open items |
| [bom.md](bom.md) | parts to buy, with specs and quantities, and the printed parts |
| [wiring.md](wiring.md) | Pico pin map, driver, HX711, Hall sensor, switches |
| [calibration.md](calibration.md) | bring-up, force, compliance and delay, reference runs |

## Layout

| Path | |
|---|---|
| `cad/rig_params.py` | every rig dimension; bought parts marked [CHECK] / [MEASURE] |
| `cad/rig_parts.py` | frame, carriage, mounts, fixtures and tips (build123d) |
| `cad/rig_check.py` | fit checks: reach, drive, fixtures, interference (exit 1 on failure) |
| `cad/rig_build.py` | STEP + STL per printed part, assembly STEP, renders |
| `firmware/rig_fw/rig_fw.ino` | Pico firmware: motion, sampling, safety, line protocol |
| `firmware/sim/` | runs the same firmware on the host against a simulated rig |
| `host/rig.py` | command line: home, goto, live, calibration, measure, summary, plot |
| `host/curves.py` | corrections and the `data/curves` CSV format |
| `host/rigio.py` | serial / simulator transport and protocol |
| `img/` | renders of the current design |

## CAD

Same toolchain as `cad/` (build123d, `uv sync` once from the repo root):

```
cd rig/cad
uv run python rig_check.py          # ~1 min
uv run python rig_build.py out      # printed parts to out/printed/, renders to out/img/
```

Frame: z = 0 is the base board's top, +z up; y = 0 is the probe axis, the column
is at +y; x along the column's width.

## Firmware

Built with the Arduino IDE or `arduino-cli` and the Earle Philhower
**arduino-pico** core (board "Raspberry Pi Pico"), from `firmware/rig_fw/`.
Hold BOOTSEL while plugging the Pico in the first time.
It has so far only run in the simulator, not on an RP2040.

Simulator (any Linux host with g++):

```
make -C rig/firmware/sim
python rig/host/rig.py --sim topre --home measure --switch test --sample sim --from-mm 128 --data /tmp/curves
```

Worlds: `topre` (an invented tactile curve with contact and Hall output), `anvil`
(stiff block at 135 mm, for `cal-compliance --from-mm 134`), `spring` (25 gf/mm).

## Host (zimaboard)

Standard-library Python 3; plots use Pillow from the repo's uv environment
(`uv run python rig/host/rig.py ...`). The Pico shows up as `/dev/ttyACM0`; the
user needs to be in the `uucp` group (Arch) to open it.

```
python rig/host/rig.py info
python rig/host/rig.py home
python rig/host/rig.py goto 120                     # mm below home
python rig/host/rig.py live                         # force readout
python rig/host/rig.py cal-force --from-mm 140      # pocket scale under the probe
python rig/host/rig.py cal-compliance --from-mm 134 # steel anvil under the probe
python rig/host/rig.py measure --switch rubbercupH --sample proto1 --runs 5 --from-mm 120
python rig/host/rig.py summary data/curves/rubbercupH_proto1_*.csv
python rig/host/rig.py plot data/curves/topre45_*.csv data/curves/rubbercupH_*.csv -o cmp.png
```

`measure` touches the switch, backs off 0.5 mm, re-tares, and strokes at
0.2 mm/s down to 120 gf (or 4.6 mm past touch), dwells 0.5 s and comes back up,
once per run. Later runs start from the last touch, so `--from-mm` is only needed
the first time. `summary` gives peak and valley force, tactile drop, actuation and
reset points, bottom-out and hysteresis.
