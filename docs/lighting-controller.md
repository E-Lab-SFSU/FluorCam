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

## Wiring (*placeholder*)

```text
24 V (red) ── fuse, 3 A max ─┬─ 24 V to 5 V converter ──► Pico VSYS
                             ├─ BuckPucks (220 µF at the input) ──► LED banks
                             └─ motor drivers, later
USB (green, white, shield) ────► Pico USB
Pico LED pins ── optocoupler + transistor, one per bank ──► BuckPuck CTL
```

- The optocoupler and transistor stage is the one in [lighting-excitation.md](lighting-excitation.md), repeated per bank. It is needed because a BuckPuck with a loose CTL wire turns fully on.
- A small adapter with matching plugs keeps the original cable uncut, so the toolhead board can go back in.
- Three blue LEDs in series draw about 0.35 A at 24 V. All banks and motors together could pass 3 A.

## LED banks (*placeholder*)

Seven BuckPucks are on hand, so up to seven banks. LEDs in one bank are in series and share one current.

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
