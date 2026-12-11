# CAD

Parametric models of **rubbercup-L** (leaf contact, any MX hotswap board) and
**rubbercup-H** (magnet only, Hall-effect boards), in build123d (Python, Apache-2.0)
on the OpenCASCADE kernel. Headless: no GUI needed.

```
uv sync                                # once, from the repo root
cd cad
uv run python check.py                 # design checks, exit 1 on failure (~20 s)
uv run python build.py out             # STEP + STL per part, assembly STEP, renders (~2 min)
```

| File | |
|---|---|
| `params.py` | every dimension, with [MX] interface values and [MEASURE] placeholders |
| `parts.py` | part geometry; `parts(variant, travel=…)` gives the assembly at any travel |
| `check.py` | MX fit, interference across travel, stops, guide length, L contact timing and leaf forces |
| `build.py` | exports to `out/rubbercup-{L,H}/` and renders to `out/img/` |
| `render.py` | tiny z-buffer renderer (numpy + Pillow) for previews |

Frame: z = 0 is the PCB top, +y is north (pin side). Renders of the current design
are copied to `docs/img/`.

## Design summary (v0)

- **Housing**: MX-compatible, 13.9 mm body through a 14 mm plate cutout, flange on
  the plate, 11.6 mm above the PCB, Ø3.9 centre post, two pins at MX positions.
  Top housing carries a guide sleeve that reaches into the bottom housing, so the
  slider has 3.2 mm of guide engagement even at bottom-out.
- **Slider**: 7.0 mm rounded-square block, MX `+` stem, side wings for the upper
  stop (against the top plate) and a hard bottom-out on pads at 4.0 mm travel.
  A shallow pocket centres the dome crown.
- **Feel**: silicone dome (tall collapsing cone, short solid crown) over a conical
  spring that only works in the last 1.0 mm.
- **L**: phosphor-bronze leaf pair at the north wall. A rib on the slider holds the
  moving leaf 0.2 mm open; the rib top passes the leaf head at 2.2 mm and the leaf
  closes. Thin 0.12 mm leaf: ~2.8 gf drag before actuation, ~4 gf contact force.
  No electrical hysteresis (reset ≈ actuation).
- **H**: Ø3 × 2 mm axial NdFeB magnet pressed into the slider; actuation/reset set
  in the keyboard firmware.

## Open items
- **Dome and spring are placeholders** until real Topre parts are measured. The
  collapse is drawn schematically (cone shortened in place); the real wall folds
  outward and needs a measured dome or FEA. Radial room: 6.05 mm, 5.05 mm next to
  the L stationary leaf.
- **H magnet distance**: 3.25 mm above the PCB at bottom-out (plus the 1.0 mm floor
  between magnet and sensor). Check field strength against the target Hall board,
  and whether that board wants the centre post removed.
- **Plate clips** are plain wedges; they need relief slots to flex in a moulded part.
- **Top/bottom housing join**: locating pegs only (glue or heat-stake for prototypes);
  moulded parts need snap latches.
- **Leaf**: stamping drawing, pre-bend, gold plating spec; pin cross-section 1.2 × 0.5 mm
  to be checked against a real hotswap socket.
- **Printing**: SLA resin at 25–50 µm is the realistic way to print these; FDM
  will not hold the stem or the leaf slots.
