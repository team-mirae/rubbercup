# rubbercup: build proposals

Status: draft, 2026-12-11.

## Shared by every variant: the feel stack
Slider → silicone dome → conical spring, as in Topre. Only the sensing differs.

- **Prototype domes:** cut individual cups from a spare Topre dome sheet and reuse
  its conical springs. Fastest way to real Topre feel.
- **Production domes:** compression-moulded silicone or LSR in a CNC aluminium
  mould. Tune with wall angle/thickness and Shore A; weight variants by durometer.
- **Conical spring:** made to order by a spring maker, spec copied from a measured
  Topre spring.
- **First unknown:** dome + spring stack height against the MX housing's internal
  height. Measure before drawing anything.

## Sensing options

### rubbercup-H: Hall only (magnet in slider, no electrical parts)
- For magnetic (Hall-effect) PCBs; actuation/reset set in firmware.
- + Simplest switch, nothing touches the slider except the dome, so the
  closest feel match. Analog travel for free.
- − Does not work on ordinary MX hotswap boards.
- Use it as the feel-tuning platform even if L or R is the final product.

### rubbercup-L: leaf contact
- MX-style stamped leaf pair, slider leg with a smooth low-angle ramp, minimum preload.
- + Works on every MX hotswap board. Proven, cheap parts.
- − The leaf adds drag and a small force step around actuation. Measure it and
  take it out of the dome; expect "within a few gf", not exact.

### rubbercup-R: reed (the concept)
- NdFeB magnet in the slider; reed capsule in the bottom housing; its leads are
  formed into the two pins.
- Size is solvable: Littelfuse MITI-7L / MISM-7 are 7 × 1.8 mm glass, and Standex
  makes a 3.7 mm reed. The capsule need not span the pins; it can lie along a side
  wall with the leads routed to the pin positions.
- + No contact friction; magnetic hysteresis gives the reset point.
  Also readable on Hall boards.
- − Glass vs bottom-out shock (cushion or pot it); reeds are binned by AT, so the
  magnet must suit a narrow AT band; higher part cost; lead forming and glass
  insertion are hard to do by hand at volume; the magnet's pull on the reed blades
  must be tuned out of the dome.

### Rejected
- **Carbon pill under the dome** (classic rubber dome): closes near the bottom only;
  Topre actuates mid-travel.
- **Active sensor in the switch** (Hall IC, 2-wire current sensors): cannot be powered
  from a passive two-pin matrix position without changing the board.
- **Capacitive in the switch**: needs a sensing PCB, defeats MX hotswap.

## Keycap interface
The pawl-and-retracting-stem dual mount from the concept is deferred:
sub-millimetre features, separate from feel, and a lot of tuning.
- v1: MX `+` stem only (Topre has shipped MX-stem sliders before, e.g. the NovaTouch).
- v2: swappable snap-in slider tops (MX `+` / Topre).
- v3: the pawl mechanism, tried first as a 3:1 scale print.

## Plan
0. **Measure.** Build the force–displacement rig (`rig/`): load cell + HX711 on a
   stepper-driven lead screw. Capture Realforce/HHKB 45 gf down- and upstrokes.
   That data defines "exact".
1. **Frankenswitch.** Gut a linear MX switch, remove its spring, fit a harvested
   Topre dome + spring. Answers fit, leaf contribution, stack height.
2. **Printed housings** (SLA resin), one cavity design: H first, then L. R is
   tested on the bench first (magnet + reed on the rig) before it gets housing space.
3. **Custom domes**: mould, durometer sweep, match the measured curve.
4. **Moulded housings**: quotes from switch OEMs / injection moulders.
