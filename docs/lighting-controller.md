# Lighting controller: design draft (23 December 2026)

**Planning only. Nothing here is built, ordered or loaded on the gantry.** Items marked *placeholder* are starting points to discuss, not decisions. Terms: [glossary.md](glossary.md). Parts on hand: [parts-inventory.md](parts-inventory.md).

## Direction

Agreed so far:

- A Raspberry Pi Pico replaces the Sovol toolhead board. The print head is gone, so its heater, temperature sensor, fans, extruder motor and probe no longer apply.
- The Pico controls LED banks. A bank is one wavelength at one fixed position.
- LEDs are on only during image capture. On/off only, no PWM; image brightness is set by camera exposure and gain.
- The controller will ride on the camera mount. Where and how is for later.
- Possible later controls: raise or lower the lights, tilt a reflector, rotate the light assembly.

## Toolhead cable

One cable reaches the toolhead board: four wires and a shield, split into two plugs. From Sovol's cable drawing and board diagram, and matched to photo `IMG_8505`.

| Wire | Carries | Plug |
|------|---------|------|
| Red | 24 V (check with a meter) | 2-pin, 2.54 mm (XH) |
| Black, beside red | Ground | 2-pin |
| Green | USB D+ | 3-pin, 2.0 mm (PH) |
| Black, between green and white | USB ground (shield) | 3-pin, centre |
| White | USB D− | 3-pin |

- Wires are 22 AWG, marked 3 A. The cable is about 1.64 m long.
- There is no 5 V wire. The Pico needs a 24 V to 5 V converter.
- Pin numbers swap between the two ends of the cable. Go by colour.
- 24 V must never touch the Pico or its USB pins.

## Toolhead adapter board (*placeholder*)

A new board takes the toolhead board's place. It accepts the printer's 24 V and USB plugs and carries the Pico, the 5 V converter and four LED drivers. KiCad schematic: [toolhead-adapter.pdf](../instrument/lighting/schematic/toolhead-adapter.pdf).

```text
24 V ── fuse, 3 A max ─┬─ 5 V buck module ──► micro-USB pigtail ──► Pico (power)
                       ├─ four BuckPucks (220 µF) ──► LED headers ──► LED banks
                       └─ 24 V expansion header
USB (green, white, shield) ──────► micro-USB pigtail ──► Pico (data)
Pico GP2–GP5 ── optocoupler + transistor, one per bank ──► BuckPuck CTL
```

| Header | Type | Pins |
|--------|------|------|
| J1, 24 V in | XH 2-pin, lifted from the toolhead board | +24 V, ground |
| J2, USB in | PH 3-pin, lifted from the toolhead board | D−, shield, D+ |
| J11–J14, LED banks 1–4 | 1×3 pin header | LED+, open, LED− |
| J20, 24 V out | 4-pin | +24 V, +24 V, ground, ground |
| J21, 5 V out | 4-pin | +5 V, +5 V, ground, ground |
| J22, LED banks 5–8 | 5-pin | ground, GP6–GP9 |
| J23, motion | 14-pin | ground, GP10–GP22 |
| J24, sensors | 5-pin | 3.3 V, ground, GP26–GP28 |

- J11–J14 and J20–J24 are standard 2.54 mm pin headers. They aren't keyed: mark pin 1 on each, and label J20 (24 V) and J21 (5 V) clearly.
- The 24 V input is keyed by its XH connector.

### Protoboard build

The prototype goes on 2.54 mm protoboard.

| Part | Size | Pins |
|------|------|------|
| BuckPuck 3021-D-E | 21 × 21 mm, 11 mm tall; allow 23.1 × 23.1 mm | One row of 7 places at 2.5 mm; the place beside VIN− is empty. 0.76 mm square: check they fit the holes |
| 5 V buck module | 17.5 × 12.3 mm (measured) | Four corner pads on a 15.24 × 7.62 mm grid position (6 × 3 pitches). Pads are about 14.8 × 8.3–8.5 mm apart (estimated from the listing photo), so each is about 0.4–0.5 mm off; check on the part |

BuckPuck figures are from the [datasheet](https://www.luxeonstar.com/wp-content/uploads/documentation/buckpuck.pdf), pages 2 and 8.
- Lifting J1 and J2 means the toolhead board can't go back in unless headers are refitted. Matching new parts would be JST B2B-XH-A and B3B-PH-K-S; check the pin spacing first.
- **5 V supply:** a CN3903 buck module, on order (Amazon B0F1WB3LJ5). The seller lists 5.5–28 V in, fixed 5 V out, under 1.5 A. The Pico is designed for at most 200 mA (estimate). Meter the 24 V line before connecting, and don't hot-plug: 28 V leaves little margin.
- The Pico gets power and data through its own USB socket. Unplug the pigtail before connecting a computer.
- The LEDs run from 24 V through the BuckPucks, not from the 5 V converter. All four banks draw roughly 1.5 A or less at 24 V (estimate).
- The optocoupler and transistor stage is the one in [lighting-excitation.md](lighting-excitation.md), repeated per bank. It is needed because a BuckPuck with a loose CTL wire turns fully on.

## LED banks (*placeholder*)

Seven BuckPucks are on hand, so up to seven banks. LEDs in one bank are in series and share one current. The adapter board carries four, of three LEDs each, on GP2–GP5: blue, lime, green and red-orange. The colour choice is a placeholder.

| LED | On hand | Maximum current | Possible use |
|-----|---------|-----------------|--------------|
| Blue 470 nm | 3 | 1000 mA | GFP excitation |
| Cyan 505 nm | 3 | 1000 mA | Overlaps GFP emission; low priority |
| Green 530 nm | 3 | 1000 mA | Focus and exposure |
| Lime 567 nm | 3 | 1000 mA | Focus |
| Amber 590 nm | 4 | 700 mA | Threshold tests |
| Red-orange 617 nm | 4 | 700 mA | Control that shouldn't excite GFP |
| Deep red 655 nm | 4 | 700 mA | Second control |

A BuckPuck gives 700 mA ±10%, which can pass the 700 mA limit. Turn those banks down at CTL.

## Pico pins (*placeholder*)

| Pins | Use |
|------|-----|
| GP2–GP9 | LED banks 1–8 |
| GP10–GP13 | Motor 1, height: step, direction, enable, home switch |
| GP14–GP17 | Motor 2, reflector tilt |
| GP18–GP21 | Motor 3, rotation |
| GP22 | Motor driver setup line (TMC2209 UART, shared) |
| GP26 | Z limit switch |
| GP27, GP28 | Spare, for example a light sensor |

Motion idea: stepper motors with a screw or worm drive, which hold position unpowered and don't jitter during an exposure. Keep rotation under one turn so the wires don't wind up.

## Firmware (*placeholder*)

Klipper on the Pico, built from Sovol's source, which includes the original Pico (RP2040) but not the Pico 2. The Pico then takes the place of `[mcu extra_mcu]`, and the gateway switches LEDs through Moonraker as it does for motion.

- LED changes are scheduled at least 0.1 s ahead, in order with gantry moves.
- `maximum_mcu_duration` (5 s at most) shuts the LEDs off if the gantry host stops responding. It also shuts Klipper down.
- A capture program that crashes needs a separate Klipper timer to turn the LEDs off.
- If the Pico fails, the gantry stops too, as with the toolhead board today.

The alternative is our own firmware: more exact timing, but Klipper can't talk to it without extra software.

## What the swap would change

Gantry config:

- Remove: `extruder`, `tmc2209 extruder`, `verify_heater extruder`, its thermistor, `fan0`, `fan1`, `hotend_fan`, `adxl345`, `resonance_tester`, `probe`, `z_offset_calibration`.
- **Z endstop:** `[stepper_z]` uses `probe:z_virtual_endstop`, so Klipper won't start without a replacement. Planned: a normally closed switch at the top of Z.
- Macros `M109` and `PROBE_CALIBRATE` rename commands that would no longer exist, which also stops Klipper from starting.
- The toolhead board's `excitation_led` output is no longer needed.

Our code:

- `instrument/camera/src/fluorcam_camera/stage.py` checks and zeroes the extruder heater before every run. It would fail without an extruder.
- `instrument/gateway/src/health/` expects an extruder temperature.

## Open questions

The lens comes first, because it sets the room left for lights: [lens-options.md](lens-options.md).

1. Which wavelengths and positions make up the first banks?
2. Which movement comes first: height, reflector tilt or rotation?
3. Where does the Z limit switch mount, and what does it touch?
4. How long can one exposure be? This sets the LED time limit.
5. Does the capture need tighter timing than Klipper gives?
6. Which drivers and supplies ride on the camera mount, and how much do they weigh?

## Next steps (to choose from)

| Step | Needs | Answers |
|------|-------|---------|
| Meter the toolhead cable: 24 V and end-to-end wires | Meter | Confirms the wiring table |
| Light one blue LED by hand: BuckPuck, heat sink, 24 V bench supply | Parts on hand | Current, temperature, settling time |
| Sketch the first LED positions around the camera | Mount mock-up | Questions 1 and 2 |
| Flash a Pico and switch one LED on the bench | Pico, optocoupler, transistor, resistors | Firmware choice, fail-off behaviour |
| Update our code to run without an extruder | Nothing | Clears the way for the swap |
| Swap the toolhead board for the Pico | All of the above, and a Z limit switch | – |

Sources: [Sovol SV08 files](https://github.com/Sovol3d/SV08) (`Motherboard/Extra_PIN_definition.pdf`; `PDF/22线材Wire/JXHSV08-08019-g(转接板数据线).pdf`), [Klipper v0.12](https://github.com/Klipper3d/klipper/tree/v0.12.0), LED pages linked from [vendors/luxeon-star-led-parts.md](vendors/luxeon-star-led-parts.md).
