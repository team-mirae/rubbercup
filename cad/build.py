# SPDX-FileCopyrightText: 2026 Mirae Research
# SPDX-License-Identifier: Apache-2.0
"""Build rubbercup-L and rubbercup-H: STEP + STL per part, assembly STEP,
review renders. Usage: python build.py [outdir]"""
from __future__ import annotations

import sys
from pathlib import Path

from build123d import Compound, export_step, export_stl

from params import P
import parts as pt
from render import render

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "out")

# parts made by this project (dome/spring are reference shapes until measured)
FAB = {
    "L": ["bottom_housing", "top_housing", "slider", "stationary_leaf", "moving_leaf", "dome", "spring"],
    "H": ["bottom_housing", "top_housing", "slider", "dome", "spring", "magnet"],
}


def export(variant: str):
    d = OUT / f"rubbercup-{variant}"
    d.mkdir(parents=True, exist_ok=True)
    ps = pt.parts(variant)
    labelled = []
    for name in FAB[variant]:
        shape, _ = ps[name]
        shape.label = name
        labelled.append(shape)
        export_step(shape, d / f"{name}.step")
        export_stl(shape, d / f"{name}.stl", tolerance=0.005, angular_tolerance=0.1)
    asm = Compound(children=labelled, label=f"rubbercup-{variant}")
    export_step(asm, d / f"rubbercup-{variant}_assembly.step")
    print("exported", d)


def section_items(variant, travel, keep):
    items = [(s & keep, c) for s, c in pt.parts(variant, travel=travel).values()]
    items += [(pt.plate() & keep, "plate"), (pt.pcb() & keep, "pcb")]
    return items


def renders(variant: str):
    d = OUT / "img"
    d.mkdir(parents=True, exist_ok=True)
    ps = pt.parts(variant)
    # exterior
    items = [(s, c) for s, c in ps.values()] + [(pt.plate(), "plate"), (pt.pcb(), "pcb")]
    render(items, view=(-1, 1.3, -0.8), size=(900, 800),
           title=f"rubbercup-{variant} in plate and PCB").save(d / f"{variant}_iso.png")
    # exploded
    lift = {"pcb": -6, "bottom_housing": 0, "stationary_leaf": 3, "moving_leaf": 3, "spring": 9,
            "dome": 14, "magnet": 26, "slider": 26, "top_housing": 20}
    exp = [(pt.Pos(0, 0, lift.get(n, 0)) * s, c) for n, (s, c) in ps.items()]
    exp.append((pt.Pos(0, 0, -6) * pt.pcb(), "pcb"))
    render(exp, view=(-1, 1.3, -0.5), size=(800, 1100),
           title=f"rubbercup-{variant} exploded").save(d / f"{variant}_exploded.png")
    # sections: north is on the left (view along +x)
    cuts = {"L": [(-1.0, "rib and leaf head"), (1.4, "contact dimple")], "H": [(0.0, "centre")]}
    for x, what in cuts[variant]:
        keep = pt.box(x, 20, -20, 20, -10, 25)
        for travel in (0.0, P.actuation, P.travel):
            tag = {0.0: "rest", P.actuation: "actuation", P.travel: "bottom"}[travel]
            render(section_items(variant, travel, keep), view=(1, 0, 0), size=(760, 760),
                   scale=38, center=(-0.5, 5.5),
                   title=f"rubbercup-{variant} section x={x} ({what}), travel {travel} mm "
                         f"- north left; dome collapse schematic").save(
                d / f"{variant}_sec_x{x:+.1f}_{tag}.png")
    print("rendered", variant)


if __name__ == "__main__":
    for v in ("L", "H"):
        export(v)
        renders(v)
