# Wiring

All logic runs at 3.3 V from the Pico; the RP2040's pins are **not 5 V tolerant**.
The 12 V supply feeds the motor driver only. One ground: tie the 12 V supply's
ground, the driver's ground and the Pico's ground at the driver, and run nothing
else on the motor ground wire.

## Pico pin map

| Pico GPIO | Pin # | To | Notes |
|---|---|---|---|
| GP2 | 4 | TMC2209 STEP | |
| GP3 | 5 | TMC2209 DIR | flip `DIR_DOWN` in the firmware if `goto` moves the wrong way |
| GP4 | 6 | TMC2209 EN | active low |
| GP10 | 14 | HX711 SCK (PD_SCK) | |
| GP11 | 15 | HX711 DOUT | |
| GP14 | 19 | home switch NC contact | switch COM to GND; open (HIGH) = tripped |
| GP15 | 20 | stop button NC contact | button's other side to GND; open (HIGH) = pressed |
| GP16 | 21 | switch under test, one pin | the other pin to GND; LOW = closed |
| GP26 / ADC0 | 31 | DRV5055 OUT | |
| 3V3(OUT) | 36 | TMC2209 VIO, HX711 VCC/VDD, DRV5055 VCC | |
| VBUS | 40 | HX711 VCC only on boards with separate VCC and VDD (see below) | 5 V from USB |
| GND | 38 etc. | all grounds | |

Inputs use the Pico's internal pull-ups; no resistors needed for the switches.

## TMC2209 (StepStick, standalone)

| Driver pin | To |
|---|---|
| VM, GND | 12 V supply, with 100 µF across them at the driver |
| VIO, GND | Pico 3V3, GND |
| STEP, DIR, EN | GP2, GP3, GP4 |
| MS1, MS2 | both to VIO: **16 microsteps** (many modules pull them down, which gives 8) |
| A1/A2, B1/B2 | motor coil 1, coil 2 (check pairs with a meter: a coil reads a few ohms) |
| UART/PDN | leave as the module has it (standalone) |

Set the current low with the module's Vref potentiometer: ≈ 0.4 A rms is
enough to lift the carriage, and less current means less force if something goes
wrong. The relation between Vref and current depends on the module's sense
resistors; use the module's own table. Never unplug the motor with the driver
powered.

## HX711 and load cell

| Load cell wire (usual colours, check your cell's sheet) | HX711 |
|---|---|
| red, excitation + | E+ |
| black, excitation − | E− |
| green, signal + | A+ |
| white, signal − | A− |

If the force comes out negative when you press the probe, that is fine: the
calibration's sign takes care of it. Swapping A+ and A− flips it if you prefer.

**Sample rate**: the firmware expects 80 SPS. The HX711's RATE pin (pin 15)
selects 10 SPS when low and 80 SPS when high. Many cheap green boards tie it to
ground: on those, cut the trace or lift the pin and tie it to DVDD (pin 16).
`rig.py info` reports the measured rate (`rate_mhz`, ≈ 80000 when right).

**Supply**:
- Board with one VCC pin (the common green one): feed it 3.3 V. Its regulator then
  runs in dropout and the cell sees ≈ 3 V, which the budget in design.md assumes.
- Board with separate VCC (analog) and VDD (digital): VCC to VBUS (5 V), VDD to
  3V3. The cell then gets ≈ 4.3 V, ≈ 40 % more signal, and DOUT stays at 3.3 V.
  Never feed VDD from 5 V: DOUT would then drive the Pico at 5 V.

Keep the load cell leads short, twisted or shielded (shield to E− at the HX711
end only), and away from the motor and driver wires. Put 0.1 µF across the
HX711 supply at the board.

## Hall sensor (DRV5055, TO-92)

Flat face up in the `hall_sled`, leads down the groove. Facing the flat side,
leads down: 1 = VCC, 2 = GND, 3 = OUT. VCC to 3V3 with 0.1 µF to GND at the
sensor, OUT to GP26. Output sits at half the supply (≈ 1.65 V) with no field and
moves 60 mV per mT (A1 version at 3.3 V).

## Switches

- **Home**: roller micro switch on the endstop mount; COM to GND, NC to GP14. The
  carriage plate's top edge presses the roller near the top of travel.
- **Stop**: NC contact between GP15 and GND. Pressing it opens the circuit; the
  firmware stops the motor and refuses to start a stroke until it is released.
- **Switch under test**: for an MX-pin switch (rubbercup-L, MX, Topre with MX
  pins), solder or clip thin wires to the two pins under the fixture: one to GP16,
  one to GND. rubbercup-H has no contacts; use the Hall sensor.
