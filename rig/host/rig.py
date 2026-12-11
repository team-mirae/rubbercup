#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Mirae Research
# SPDX-License-Identifier: Apache-2.0
"""Rubbercup force rig: run it from the zimaboard and write data/curves CSVs.

    python rig/host/rig.py --port /dev/ttyACM0 info
    python rig/host/rig.py home
    python rig/host/rig.py goto 120            # stage to 120 mm below home
    python rig/host/rig.py live                # force readout, Ctrl-C to stop
    python rig/host/rig.py cal-force           # pocket scale under the probe
    python rig/host/rig.py cal-compliance      # steel anvil under the probe
    python rig/host/rig.py measure --switch rubbercupH --sample proto1 --runs 5
    python rig/host/rig.py summary data/curves/rubbercupH_proto1_20261211-01.csv
    python rig/host/rig.py plot data/curves/rubbercupH_proto1_20261211-0*.csv -o out.png

`--sim [topre|anvil|spring]` runs any of these against the simulator in
rig/firmware/sim (build it with `make -C rig/firmware/sim`).
Standard library only; `plot` and `measure` plots need Pillow (in the repo's uv env).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import statistics
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import curves  # noqa: E402
from curves import Calibration  # noqa: E402
from rigio import Rig, RigError, kv  # noqa: E402

REPO = HERE.parent.parent
DATA = REPO / "data" / "curves"
CAL = HERE / "calibration.json"
STATE = HERE / "state.json"


# ---- helpers -----------------------------------------------------------------------
def load_cal(args) -> Calibration:
    p = Path(args.cal)
    if p.exists():
        return Calibration.load(p)
    if args.sim:
        return Calibration(counts_per_gf=-8600.0)  # the simulator's gain
    print(f"note: {p} not found, using defaults (run cal-force first)", file=sys.stderr)
    return Calibration()


def load_state() -> dict:
    return json.loads(STATE.read_text()) if STATE.exists() else {}


def save_state(**kw) -> None:
    s = load_state()
    s.update(kw)
    STATE.write_text(json.dumps(s, indent=2) + "\n")


def connect(args) -> Rig:
    return Rig.sim(args.sim) if args.sim else Rig.open(args.port, args.baud)


def ensure_homed(rig: Rig, args) -> dict:
    info = rig.info()
    if info.get("homed") != "1":
        if not args.home:
            raise RigError("rig is not homed: run `home` first, or pass --home")
        print("homing ...")
        rig.cmd("HOME", timeout=120)
        info = rig.info()
    return info


def mm(cal: Calibration, z: int) -> float:
    return z / cal.steps_per_mm


def steps(cal: Calibration, x_mm: float) -> int:
    return int(round(x_mm * cal.steps_per_mm))


def vstep(cal: Calibration, mm_s: float) -> int:
    return max(1, int(round(mm_s * cal.steps_per_mm)))


def ask_float(prompt: str) -> float | None:
    while True:
        s = input(prompt).strip()
        if not s:
            return None
        try:
            return float(s)
        except ValueError:
            print("  a number, or Enter to finish")


# ---- commands ----------------------------------------------------------------------
def c_info(args):
    with connect(args) as rig:
        for k, v in rig.info().items():
            print(f"{k:10s} {v}")


def c_home(args):
    with connect(args) as rig:
        print(rig.cmd("HOME", timeout=120)[0])


def c_goto(args):
    cal = load_cal(args)
    with connect(args) as rig:
        ensure_homed(rig, args)
        # arm the force limit around the current reading, so the probe stops
        # if it runs into something on the way
        rig.mean(20, tare=True)
        rig.cmd(f"LIMIT {int(abs(cal.counts_per_gf) * args.limit_gf)}")
        z = rig.move(steps(cal, args.mm), vstep(cal, args.speed))
        print(f"at {mm(cal, z):.4f} mm")


def c_live(args):
    cal = load_cal(args)
    with connect(args) as rig:
        tare, sd = rig.mean(40, tare=True)
        print(f"tare {tare:.0f} counts (sd {sd / abs(cal.counts_per_gf):.3f} gf). Ctrl-C to stop.")
        rig.write("STREAM 1")
        last = 0.0
        try:
            while True:
                line = rig.readline(1.0)
                if not line or not line.startswith("D "):
                    continue
                if time.monotonic() - last < 0.2:
                    continue
                last = time.monotonic()
                f = line.split()
                force = (int(f[3]) - tare) / cal.counts_per_gf
                print(f"\r{force:9.2f} gf  z={mm(cal, int(f[2])):9.4f} mm  contact={f[5]}  "
                      f"hall={int(f[4]) * cal.hall_mv_per_count:6.0f} mV ", end="", flush=True)
        except KeyboardInterrupt:
            print()
        finally:
            rig.stop_stream()


def c_cal_force(args):
    """Fit counts per gf from known loads. scale: probe pushes on a pocket scale
    (compression, the measuring direction). hang: weights hung from the probe
    holder's clamp screw (tension, so the sign flips)."""
    cal = load_cal(args)
    pts: list[tuple[float, float]] = []
    with connect(args) as rig:
        ensure_homed(rig, args)
        input("Probe clear of everything? Enter to tare. ")
        tare, sd = rig.mean(80, tare=True)
        print(f"tare {tare:.0f} counts, sd {sd:.0f} counts")
        if args.method == "scale":
            print("Put the scale under the probe, tare the scale, then jog the probe onto it.")
            if not args.from_mm:
                raise RigError("pass --from-mm (stage position just above the scale pan)")
            rig.cmd(f"LIMIT {int(abs(cal.counts_per_gf) * 220)}")
            rig.move(steps(cal, args.from_mm), vstep(cal, 5))
            r = kv(rig.cmd(f"TOUCH {vstep(cal, 0.5)} {int(abs(cal.counts_per_gf) * 1)} "
                           f"{steps(cal, args.from_mm + 20)}", timeout=120)[0])
            ztouch = int(r["pos"])
            for target in args.loads:
                # creep up on the target force in small steps
                z = ztouch
                while True:
                    m, _ = rig.mean(8)
                    f = (m - tare) / cal.counts_per_gf
                    if f >= target * 0.97:
                        break
                    z += max(2, steps(cal, (target - f) * max(cal.compliance_mm_per_gf, 0.0005) * 0.5))
                    rig.move(z, vstep(cal, 0.1))
                time.sleep(1.0)
                m, sd = rig.mean(80)
                g = ask_float(f"  ~{(m - tare) / cal.counts_per_gf:.1f} gf here. Scale reading in g "
                              "(Enter to skip): ")
                if g is not None:
                    pts.append((g, m - tare))
            rig.move(ztouch - steps(cal, 2), vstep(cal, 1))
        else:
            print("Hang each weight from the probe holder, steady it, then type its mass.")
            while True:
                g = ask_float("  mass in g (Enter when done): ")
                if g is None:
                    break
                time.sleep(2.0)
                m, sd = rig.mean(80)
                pts.append((-g, m - tare))      # tension: negative force
                print(f"    {m - tare:.0f} counts, sd {sd:.0f}")
    if len(pts) < 2:
        raise RigError("need at least two loads")
    # least squares through zero
    k = sum(g * c for g, c in pts) / sum(g * g for g, _ in pts)
    res = [c / k - g for g, c in pts]
    cal.counts_per_gf = k
    cal.notes["force"] = {"method": args.method, "date": dt.date.today().isoformat(),
                          "points": [[g, round(c)] for g, c in pts],
                          "max_residual_gf": round(max(abs(r) for r in res), 3)}
    cal.save(Path(args.cal))
    print(f"counts_per_gf = {k:.1f}, worst residual {max(abs(r) for r in res):.3f} gf -> {args.cal}")


def _stroke(rig: Rig, cal: Calibration, ztop: int, zend: int, v_mm_s: float,
            stop_gf: float, dwell_s: float, tare: float):
    stop_counts = int(abs(cal.counts_per_gf) * stop_gf)
    v = vstep(cal, v_mm_s)
    reply, samples = rig.cmd(f"STROKE {ztop} {zend} {v} {v} {stop_counts} {int(dwell_s * 1000)}",
                             timeout=30)
    return kv(reply), samples


def _fit(xs, ys):
    mx, my = statistics.fmean(xs), statistics.fmean(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    return my - b * mx, b


def c_cal_compliance(args):
    """Drive the probe into a steel anvil at two speeds. Down-stroke slope of
    stage position against force is the compliance; the gap between down and
    up lines is 2 v tau + lost motion, so two speeds give both."""
    cal = load_cal(args)
    if not args.from_mm:
        args.from_mm = load_state().get("anvil_from_mm")
    if args.from_mm is None:
        raise RigError("pass --from-mm (stage position just above the anvil)")
    results = []
    with connect(args) as rig:
        ensure_homed(rig, args)
        rig.cmd(f"LIMIT {int(abs(cal.counts_per_gf) * args.stop_gf * 1.3)}")
        rig.move(steps(cal, args.from_mm), vstep(cal, 5))
        tare, _ = rig.mean(40, tare=True)
        r = kv(rig.cmd(f"TOUCH {vstep(cal, 0.5)} {int(abs(cal.counts_per_gf) * 2)} "
                       f"{steps(cal, args.from_mm + 10)}", timeout=120)[0])
        ztouch = int(r["pos"])
        # start just clear of the anvil; the stroke reverses on force long
        # before zend, since the loop is stiff (tens of µm at full load)
        ztop = ztouch - steps(cal, 0.05)
        zend = ztouch + steps(cal, 0.5)
        rig.cmd(f"ZMAX {zend}")
        rig.move(ztop, vstep(cal, 0.5))
        tare, _ = rig.mean(40, tare=True)
        for v in args.speeds:
            for rep in range(args.reps):
                info, samples = _stroke(rig, cal, ztop, zend, v, args.stop_gf, 0.2, tare)
                rows = [(s.t_us, s.z, s.raw, s.hall, s.contact, s.phase) for s in samples]
                lo, hi = args.stop_gf * 0.15, args.stop_gf * 0.85
                line = {}
                for ph in (0, 2):
                    sel = [(r[2] - tare) / cal.counts_per_gf for r in rows if r[5] == ph]
                    zz = [mm(cal, r[1]) for r in rows if r[5] == ph]
                    pairs = [(f, z) for f, z in zip(sel, zz) if lo <= f <= hi]
                    if len(pairs) < 10:
                        raise RigError("too few points in the fit range: raise --stop-gf?")
                    line[ph] = _fit([p[0] for p in pairs], [p[1] for p in pairs])
                fmid = (lo + hi) / 2
                gap = (line[0][0] + line[0][1] * fmid) - (line[2][0] + line[2][1] * fmid)
                results.append((v, line[0][1], line[2][1], gap))
                print(f"  {v:.2f} mm/s  slope down {line[0][1] * 1000:.3f} up {line[2][1] * 1000:.3f}"
                      f" µm/gf  gap {gap * 1000:.2f} µm")
        rig.move(ztouch - steps(cal, 3), vstep(cal, 2))
    save_state(anvil_from_mm=args.from_mm)
    C = statistics.fmean([r[1] for r in results])
    by_v: dict[float, list[float]] = {}
    for v, _, _, g in results:
        by_v.setdefault(v, []).append(g)
    vs = sorted(by_v)
    g1, g2 = statistics.fmean(by_v[vs[0]]), statistics.fmean(by_v[vs[-1]])
    tau = (g2 - g1) / (2 * (vs[-1] - vs[0]))          # s
    lost = g1 - 2 * vs[0] * tau
    cal.compliance_mm_per_gf = C
    cal.delay_ms = tau * 1000
    cal.lost_motion_mm = max(0.0, lost)
    cal.notes["compliance"] = {"date": dt.date.today().isoformat(), "speeds": vs,
                               "runs": [[round(x, 6) for x in r] for r in results],
                               "lost_motion_fit_mm": round(lost, 5)}
    cal.save(Path(args.cal))
    print(f"compliance {C * 1000:.3f} µm/gf, ADC delay {tau * 1000:.1f} ms, "
          f"lost motion {lost * 1000:.2f} µm -> {args.cal}")
    if lost < -0.002:
        print("warning: negative lost motion; check the delay fit (more reps, wider speed gap)")


def next_run(prefix: str) -> int:
    n = 0
    for p in DATA.glob(prefix + "-*.csv"):
        m = re.search(r"-(\d+)\.csv$", p.name)
        if m:
            n = max(n, int(m.group(1)))
    return n + 1


def c_measure(args):
    cal = load_cal(args)
    if not re.fullmatch(r"[A-Za-z0-9.+-]+", args.switch + args.sample):
        raise RigError("switch and sample names: letters, digits, . + - only (no _ or spaces)")
    from_mm = args.from_mm
    state = load_state()
    if from_mm is None and "last_touch_mm" in state:
        from_mm = state["last_touch_mm"] - 1.0
    if from_mm is None:
        raise RigError("pass --from-mm (stage position just above the switch); "
                       "later runs start from the last touch")
    day = dt.datetime.now().strftime("%Y%m%d")
    prefix = f"{args.switch}_{args.sample}_{day}"
    (DATA / "raw").mkdir(parents=True, exist_ok=True)
    made = []
    with connect(args) as rig:
        info = ensure_homed(rig, args)
        rig.cmd(f"LIMIT {int(abs(cal.counts_per_gf) * args.stop_gf * 1.3)}")
        rig.move(steps(cal, from_mm), vstep(cal, 5))
        tare, sd = rig.mean(40, tare=True)
        r = kv(rig.cmd(f"TOUCH {vstep(cal, 0.5)} {int(abs(cal.counts_per_gf) * cal.contact_gf)} "
                       f"{steps(cal, from_mm + 6)}", timeout=120)[0])
        ztouch = int(r["pos"])
        save_state(last_touch_mm=mm(cal, ztouch))
        ztop = ztouch - steps(cal, args.clear)
        zend = ztouch + steps(cal, args.travel_max + cal.compliance_mm_per_gf * args.stop_gf)
        rig.cmd(f"ZMAX {zend + steps(cal, 0.3)}")
        print(f"touch at {mm(cal, ztouch):.3f} mm; strokes from {mm(cal, ztop):.3f} to at most "
              f"{mm(cal, zend):.3f} mm, {args.speed} mm/s, stop at {args.stop_gf} gf")
        try:
            for k in range(args.runs):
                rig.move(ztop, vstep(cal, 1))
                time.sleep(args.rest)
                tare, sd = rig.mean(40, tare=True)
                info_s, samples = _stroke(rig, cal, ztop, zend, args.speed, args.stop_gf,
                                          args.dwell, tare)
                run = next_run(prefix)
                name = f"{prefix}-{run:02d}"
                rows = [(s.t_us, s.z, s.raw, s.hall, s.contact, s.phase) for s in samples]
                curves.write_raw(DATA / "raw" / f"{name}.raw.csv", samples)
                pts = curves.process(rows, tare, cal, args.add_gf)
                curves.write_curve(DATA / f"{name}.csv", pts)
                summ = curves.summarise(pts, bottom_gf=args.bottom_gf)
                meta = {"switch": args.switch, "sample": args.sample, "run": run,
                        "time": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
                        "firmware": info.get("fw"), "speed_mm_s": args.speed,
                        "stop_gf": args.stop_gf, "dwell_s": args.dwell, "add_gf": args.add_gf,
                        "tare_counts": tare, "tare_sd_gf": sd / abs(cal.counts_per_gf),
                        "touch_stage_mm": mm(cal, ztouch), "stroke": info_s,
                        "calibration": cal.__dict__, "summary": summ, "note": args.note}
                (DATA / "raw" / f"{name}.json").write_text(json.dumps(meta, indent=2) + "\n")
                made.append(DATA / f"{name}.csv")
                print(f"{name}: " + ", ".join(f"{k}={v}" for k, v in summ.items()))
        finally:
            rig.move(ztouch - steps(cal, 3), vstep(cal, 2))
    if made and not args.no_plot:
        out = DATA / "raw" / f"{prefix}.png"
        try:
            curves.plot([(p.stem, curves.read_curve(p)) for p in made], out,
                        title=f"{args.switch} {args.sample} {day}")
            print(f"plot: {out}")
        except ImportError:
            print("no plot: Pillow is not installed here (run with `uv run python ...`)")


def c_process(args):
    """Re-run the corrections on saved raw files (e.g. after recalibrating)."""
    cal = load_cal(args)
    for raw in args.raw:
        raw = Path(raw)
        meta = json.loads(raw.with_name(raw.name.replace(".raw.csv", ".json")).read_text())
        rows = curves.read_raw(raw)
        pts = curves.process(rows, meta["tare_counts"], cal, meta.get("add_gf", 0.0))
        out = DATA / raw.name.replace(".raw.csv", ".csv")
        curves.write_curve(out, pts)
        print(out, curves.summarise(pts))


def c_summary(args):
    for p in args.csv:
        s = curves.summarise(curves.read_curve(Path(p)), bottom_gf=args.bottom_gf)
        print(Path(p).name)
        for k, v in s.items():
            print(f"  {k:20s} {v}")


def c_plot(args):
    cs = [(Path(p).stem, curves.read_curve(Path(p))) for p in args.csv]
    curves.plot(cs, Path(args.out), title=args.title or "", xmax=args.xmax, ymax=args.ymax)
    print(args.out)


def main(argv=None):
    global DATA
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", default="/dev/ttyACM0")
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--sim", nargs="?", const="topre", help="use the simulator (topre, anvil, spring)")
    ap.add_argument("--cal", default=str(CAL), help="calibration file")
    ap.add_argument("--home", action="store_true", help="home first if needed")
    ap.add_argument("--data", default=str(DATA), help="where curve CSVs go (default data/curves)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("info").set_defaults(fn=c_info)
    sub.add_parser("home").set_defaults(fn=c_home)
    p = sub.add_parser("goto")
    p.add_argument("mm", type=float)
    p.add_argument("--speed", type=float, default=5.0, help="mm/s")
    p.add_argument("--limit-gf", type=float, default=50.0, help="stop if the force changes this much")
    p.set_defaults(fn=c_goto)
    sub.add_parser("live").set_defaults(fn=c_live)

    p = sub.add_parser("cal-force")
    p.add_argument("--method", choices=["scale", "hang"], default="scale")
    p.add_argument("--from-mm", type=float)
    p.add_argument("--loads", type=float, nargs="+", default=[20, 50, 100, 150], help="gf (scale method)")
    p.set_defaults(fn=c_cal_force)

    p = sub.add_parser("cal-compliance")
    p.add_argument("--from-mm", type=float)
    p.add_argument("--speeds", type=float, nargs="+", default=[0.02, 0.2], help="mm/s")
    p.add_argument("--reps", type=int, default=3)
    p.add_argument("--stop-gf", type=float, default=150.0)
    p.set_defaults(fn=c_cal_compliance)

    p = sub.add_parser("measure")
    p.add_argument("--switch", required=True, help="e.g. rubbercupH, topre45")
    p.add_argument("--sample", required=True, help="which unit, e.g. proto1")
    p.add_argument("--runs", type=int, default=3)
    p.add_argument("--from-mm", type=float, help="stage mm just above the switch (first time)")
    p.add_argument("--speed", type=float, default=0.2, help="mm/s, both directions")
    p.add_argument("--stop-gf", type=float, default=120.0, help="reverse at this force")
    p.add_argument("--travel-max", type=float, default=4.6, help="mm past touch, hard stop")
    p.add_argument("--clear", type=float, default=0.5, help="mm above touch to start from")
    p.add_argument("--dwell", type=float, default=0.5, help="s at the bottom")
    p.add_argument("--rest", type=float, default=2.0, help="s between strokes")
    p.add_argument("--add-gf", type=float, default=0.0, help="add to every force (e.g. plunger weight)")
    p.add_argument("--bottom-gf", type=float, default=100.0, help="bottom-out threshold for the summary")
    p.add_argument("--note", default="")
    p.add_argument("--no-plot", action="store_true")
    p.set_defaults(fn=c_measure)

    p = sub.add_parser("process")
    p.add_argument("raw", nargs="+", help="data/curves/raw/*.raw.csv")
    p.set_defaults(fn=c_process)
    p = sub.add_parser("summary")
    p.add_argument("csv", nargs="+")
    p.add_argument("--bottom-gf", type=float, default=100.0)
    p.set_defaults(fn=c_summary)
    p = sub.add_parser("plot")
    p.add_argument("csv", nargs="+")
    p.add_argument("-o", "--out", default="curves.png")
    p.add_argument("--title")
    p.add_argument("--xmax", type=float, default=4.5)
    p.add_argument("--ymax", type=float)
    p.set_defaults(fn=c_plot)

    args = ap.parse_args(argv)
    DATA = Path(args.data)
    try:
        args.fn(args)
    except RigError as e:
        sys.exit(f"error: {e}")


if __name__ == "__main__":
    main()
