# Force curves

One CSV per run: `<switch>_<sample>_<YYYYMMDD>-<run>.csv`, e.g. `topre45_rf91ubk-F_20261211-01.csv`.

Columns:
| column | unit | notes |
|---|---|---|
| `travel_mm` | mm | 0 = at rest, 4.0 = bottom |
| `force_gf` | gf | tare-corrected |
| `dir` | `down` / `up` | |
| `t_ms` | ms | since run start |
| `contact` | 0 / 1 | optional: switch contacts closed (rig's contact input) |
| `hall_mV` | mV | optional: Hall sensor under the switch (rig's DRV5055) |

Files written by the rig (`rig/host/rig.py measure`) have all six columns. Travel 0
is where the down-stroke force first reaches 0.5 gf; samples before it (probe
still in the air) have negative travel. Readers should use the columns by name.

`raw/` holds, per run, the firmware samples as received (`.raw.csv`), the settings
and calibration used (`.json`) and a plot per measuring session (`.png`).
`rig.py process raw/<run>.raw.csv` rebuilds a curve after recalibrating.
