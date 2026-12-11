# SPDX-FileCopyrightText: 2026 Mirae Research
# SPDX-License-Identifier: Apache-2.0
"""Build the force rig: STEP + STL for every printed part, an assembly STEP
and review renders. Usage: python rig_build.py [outdir]"""
from __future__ import annotations

import sys
from pathlib import Path

from build123d import Compound, Pos, export_step, export_stl

import rig_parts as rp
from rig_params import R
from params import P
import parts as sw
from render import render

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "out")


def export():
    d = OUT / "printed"
    d.mkdir(parents=True, exist_ok=True)
    for name, (fn, note) in rp.PRINTED.items():
        shape = fn(R)
        shape.label = name
        export_step(shape, d / f"{name}.step")
        export_stl(shape, d / f"{name}.stl", tolerance=0.01, angular_tolerance=0.1)
    zc = R.fx_pcb_top + P.housing_top + P.stem_h + R.tip_below_blk
    labelled = []
    for name, (shape, _) in rp.rig(zc).items():
        shape.label = name
        labelled.append(shape)
    export_step(Compound(children=labelled, label="rubbercup-rig"), OUT / "rig_assembly.step")
    with open(d / "PRINTING.txt", "w") as f:
        for name, (_, note) in rp.PRINTED.items():
            f.write(f"{name}: {note}\n")
    print("exported", d)


def section(items, x=0.0, y=None):
    keep = sw.box(x, 400, -400, 400, -50, 500) if y is None else sw.box(-400, 400, y, 400, -50, 500)
    return [(s & keep, c) for s, c in items]


def renders():
    d = OUT / "img"
    d.mkdir(parents=True, exist_ok=True)
    work = R.fx_pcb_top + P.housing_top + P.stem_h + R.tip_below_blk
    h = {n: (Pos(0, 0, R.fx_pcb_top) * s, c) for n, (s, c) in sw.parts("H").items()}

    full = rp.rig(work)
    items = [(s, c) for s, c in full.values()] + list(h.values())
    render(items, view=(0.75, 1.0, -0.55), size=(1000, 1300),
           title="rubbercup force rig, probe on a rubbercup-H in the switch fixture").save(d / "rig_iso.png")
    render([(s, c) for n, (s, c) in full.items() if n != "base_board"] + list(h.values()),
           view=(1, 0, 0), size=(900, 1200),
           title="side view (looking along +x), keyboard side on the right").save(d / "rig_side.png")

    # carriage close-up, from above the front
    car = [(Pos(0, 0, work) * s, c) for s, c in rp.carriage_parts(R).values()]
    car += [(full["rail"][0] & sw.box(-50, 50, 0, 120, work - 70, work + 40), full["rail"][1]),
            (full["lead_screw"][0] & sw.box(-50, 80, 0, 120, work - 90, work + 40), full["lead_screw"][1])]
    render(car, view=(0.7, 1.0, -0.45), size=(1000, 900),
           title="carriage: MGN12H, plate, anti-backlash nut, bar cell, probe, bias mass").save(d / "carriage.png")

    # switch fixture with rubbercup-H, section through the centre (north left)
    for travel, tag in ((0.0, "rest"), (P.travel, "bottom")):
        hs = {n: (Pos(0, 0, R.fx_pcb_top) * s, c) for n, (s, c) in sw.parts("H", travel=travel).items()}
        tz = R.fx_pcb_top + P.housing_top + P.stem_h - travel
        tip = Pos(0, 0, tz) * rp.tip_mx(R)
        items = [(rp.switch_fixture(R), "housing2"), (rp.hall_sled(R), "dome"), (tip, "slider")] + list(hs.values())
        keep = sw.box(-0.0, 60, -60, 60, -1, 60)
        render([(s & keep, c) for s, c in items], view=(1, 0, 0), size=(900, 760), scale=22,
               center=(-1, 14), title=f"switch fixture + Hall sled, rubbercup-H travel {travel} mm, "
                                     f"MX tip on the stem (section x = 0)").save(d / f"fixture_H_{tag}.png")

    # dome fixture with the reference dome and spring, section
    dz = rp._dome_dz(R)
    items = [(rp.dome_fixture(R), "housing2"), (rp.dome_sleeve(R), "housing"),
             (rp.dome_plunger(R), "slider"), (Pos(0, 0, dz) * sw.dome(P), "dome"),
             (Pos(0, 0, dz) * sw.spring(P), "spring")]
    keep = sw.box(0, 60, -60, 60, -1, 60)
    render([(s & keep, c) for s, c in items], view=(1, 0, 0), size=(800, 700), scale=20,
           center=(0, 18), title="bare-dome fixture: seat, sleeve, plunger (reference dome until measured)"
           ).save(d / "dome_fixture.png")
    print("rendered", d)


if __name__ == "__main__":
    export()
    renders()
