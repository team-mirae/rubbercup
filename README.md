# rubbercup

A keyboard switch that feels like Topre (silicone dome + conical spring) and
drops into a standard Cherry MX plate and two-pin hotswap socket.

Concept page: https://claude.ai/artifact/871bvnRCLAgnjDsgdZubYr ("Golden Switch Concept")

## Targets
| | |
|---|---|
| Feel | Topre 45 gf down- and upstroke curves, as measured (see `data/curves/`) |
| Footprint | MX 14 mm plate cut-out, Ø4 mm centre post, 2 pins at MX positions |
| Travel | 4.0 mm |
| Actuation / reset | 2.2 mm / ≈1.6 mm |
| Weights | 30 / 35 / 45 / 55 gf, by dome only |

## Variants
- **rubbercup-H**: magnet only, for Hall-effect boards. Feel-tuning platform. Modelled (v0).
- **rubbercup-L**: low-preload leaf contact, works on any MX hotswap board. Modelled (v0).
- **rubbercup-R**: magnet + sub-miniature reed, leads formed into the two pins. Not modelled yet.

See `docs/proposals.md` for the reasoning and build plan.

![rubbercup-L section at rest](docs/img/L_sec_x-1.0_rest.png)

## Build the models
```
uv sync
cd cad && uv run python check.py && uv run python build.py out
```
STEP/STL land in `cad/out/` (not committed). Details in `cad/README.md`.

## Layout
- `cad/`: parametric models, checks, exporter, renderer
- `docs/`: proposals, licensing, renders (`docs/img/`)
- `rig/`: force–displacement test rig (hardware + logging code)
- `data/curves/`: measured force curves (CSV, format in its README)

## License
Copyright 2026 Mirae Research.

Licensed under the Apache License, Version 2.0. See `LICENSE` and `NOTICE`.
Dependency audit in `docs/licensing.md`.
