# Licensing

rubbercup (design sources, generated models, docs) is Copyright 2026 Mirae Research
and licensed under **Apache-2.0** (`LICENSE`, `NOTICE`). Apache-2.0 was picked over
MIT for its explicit patent grant, which matters for a hardware design. Switching to MIT is a one-file change as long as
every contributor so far agrees.

## What is published vs. what is tooling

| Published in this repo | Tooling only (installed by `uv sync`, never committed) |
|---|---|
| `cad/*.py` (our code), STEP/STL/PNG it generates, docs | build123d, OCP/OpenCASCADE, numpy, scipy, Pillow, … |

The designs import build123d at build time; nothing from any dependency is copied
into the repo or into the generated STEP/STL files. Generated geometry is our own
output, not a derivative of the CAD kernel.

## Dependency audit (2026-12-11, `uv run pip-licenses --from=mixed`)

**Python packages: all permissive.**
- Apache-2.0: build123d 0.14.0, cadquery-ocp-novtk 8.0.1.1 (OCP bindings), ocpsvg,
  ocp_gordon, anytree, bd_materials, threejs-materials, requests, asttokens
- MIT / BSD / ISC / PSF / MIT-CMU: numpy, scipy, ezdxf, lib3mf, svgpathtools,
  svgelements, svgwrite, trianglesolver, Pillow (MIT-CMU), ipython and its deps,
  typing_extensions (PSF-2.0), and the rest of the tree
- MPL-2.0 (weak, file-level copyleft): certifi (CA bundle, pulled in by requests)

**Native libraries bundled inside the `cadquery-ocp-novtk` wheel** (from its SBOM):

| Library | License | Note |
|---|---|---|
| OpenCASCADE (libTK*) | LGPL-2.1 with OCCT exception | dynamically linked kernel; weak copyleft |
| FreeImage | GPL-2/3 **or** FreeImage Public License | used under FIPL (weak copyleft) |
| FreeType | FTL **or** GPL-2 | used under FTL (BSD-style) |
| LibRaw | LGPL-2.1 **or** CDDL-1.0 | weak copyleft |
| libgomp | GPL-3 with GCC Runtime Library Exception | exception covers use |
| OpenEXR/IlmBase, libjpeg-turbo, libpng, libtiff, libwebp, OpenJPEG, jxrlib, JasPer, lcms2, fontconfig, fmt, bzip2, xz, libuuid | BSD / MIT / IJG / zlib-style / public domain | permissive |

No package forces strong copyleft on the designs. The weak-copyleft pieces are
runtime libraries of the tooling, used unmodified and not redistributed here, so
they put no obligations on Apache-2.0 or MIT publication.

**Not used, on purpose:** OpenSCAD and FreeCAD (GPL/LGPL applications), VTK-based
viewers (the `-novtk` OCP wheel is used; previews come from our own `cad/render.py`,
numpy + Pillow only).

## If we ever ship the tooling
Shipping a bundled environment (e.g. a container image or a frozen app) would
redistribute OCCT and the other LGPL/FIPL/CDDL libraries. That is allowed, but then
their license texts and the LGPL relinking terms must ship alongside. Not needed for
publishing the designs.

## Rerun
```
uv sync
uv run pip-licenses --from=mixed --order=license
```
