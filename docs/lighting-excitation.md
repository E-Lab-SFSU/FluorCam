# GFP excitation lighting: wiring and heat-sink plan

Plan for the blue LEDs and drivers on hand. **Not built or tested yet.** The controller is being redesigned around a Pico: see [lighting-controller.md](lighting-controller.md). The driver circuit and heat-sink notes here still apply. Part facts and datasheet links: [vendors/luxeon-star-led-parts.md](vendors/luxeon-star-led-parts.md). Wavelength targets: [lighting-control-options.md](lighting-control-options.md#gfp-wavelength-targets). Terms: [glossary.md](glossary.md).

## Compatibility

The parts suit GFP and work together:

| Check | Result |
|-------|--------|
| Wavelength | 460–485 nm blue, on the 465–490 nm excitation target |
| Current | BuckPuck 700 mA is within the LED's 1000 mA DC rating |
| Voltage | Three LEDs in series need about 9–11.5 V, plus the driver's margin: about 15 V or more. A 24 V supply covers it. |
| Supply current | About 0.3 A at 24 V for three LEDs at 700 mA |

## Wiring (one channel)

Three SW-12-B4 boards in series on one BuckPuck. The gateway switches it through an optocoupler. KiCad schematic: [instrument/lighting/schematic/led-excitation.pdf](../instrument/lighting/schematic/led-excitation.pdf) ([README](../instrument/lighting/README.md)).

```text
24 V supply (+) ─────────── VIN+    BuckPuck 3021-D-E-700
24 V supply (−) ─────────── VIN−
                            LED+ ── LED1 ─► LED2 ─► LED3 ── LED−
                                    (SW-12-B4 boards in series, leads ≤ 15 cm)

BuckPuck side (referenced to LED−):

  REF (5 V) ──┬──────────────── emitter ┐
              │                         2N3906 PNP
              │                         collector ── CTL
              └── opto C
                  opto E ── PNP base ── 4.7 kΩ ── LED−

Gateway side (isolated by the optocoupler, e.g. PC817):

  Gateway GPIO (3.3 V) ── 330 Ω ── opto LED anode
  Gateway GND ──────────────────── opto LED cathode
```

| Gateway GPIO | Optocoupler | PNP | CTL | LEDs |
|--------------|-------------|-----|-----|------|
| Low, floating, gateway off or cable unplugged | Off | On (base pulled to LED−) | About 4.9 V | **Off** |
| High | On | Off (base pulled to REF) | 0 V (driver's internal 1.5 kΩ) | **On, 700 mA** |

Why this shape:

- **CTL is inverted and fails on.** A floating CTL means full output, so the PNP holds the LEDs off unless the gateway actively asks for light.
- **The control ground must be common to LED−**, not VIN− (BuckPuck datasheet). The optocoupler keeps the gateway's ground out of the driver entirely.
- Gateway side: 330 Ω from 3.3 V gives about 6 mA into the optocoupler LED, within GPIO limits and enough for a PC817 to pull the PNP base.

Wiring rules from the datasheet:

- Keep the LEDs within 15 cm (6 in) of the BuckPuck output for clean pulsing. Use heavier wire for longer runs.
- If the BuckPuck input leads are longer than 45 cm (18 in), put a 220 µF / 50 V capacitor across VIN.
- Check the pin order against the labels printed on the BuckPuck case before soldering.

## Control

| Option | Use |
|--------|-----|
| Gateway GPIO (recommended first) | The gateway already runs the camera, so it can switch the LEDs on just before an exposure and off after it. That limits bleaching and heat. No gantry config change. |
| Gantry Klipper output | Possible through the same optocoupler, after the pin audit in [lighting-control-options.md](lighting-control-options.md#decision-rule). Fan-style outputs usually switch the supply voltage rather than logic level (check on the board), so size the optocoupler's LED resistor for that. |
| Dimming | Later: PWM on the GPIO (the BuckPuck takes up to 10 kHz), or a 5 kΩ potentiometer from REF to CTL as in the datasheet. With PWM, keep the period much shorter than the exposure. |

Software should turn the LEDs off after a set maximum on-time, so a crash or a forgotten "on" can't overheat them.

The other three BuckPucks allow one driver per LED instead, for example to light the sample from separate angles. Each channel then needs its own optocoupler stage.

## Heat sinks

**Each LED needs a heat sink for continuous use.** The BuckPucks don't (95% efficient, about 0.4 W lost for this channel).

| Item | Value |
|------|-------|
| Heat per LED at 700 mA | About 2.5 W (counting all electrical power as heat) |
| Junction above board | About 26 °C (10 °C/W junction to pad, 0.39 °C/W base) |
| Bare board in still air | Roughly 60–80 °C/W (estimate), a rise of 150–200 °C. Far over the 120 °C board limit. |
| Board warm-up time | Several minutes (estimate) |

Pulsed only during exposures, at about 10% average duty, a bare board would warm about 20 °C (estimate). A stuck-on LED would pass the limits within minutes, so fit heat sinks regardless.

| Requirement | Detail |
|-------------|--------|
| Heat sink | Finned aluminium or copper, in open air. Three LEDs on one sink: about 7 °C/W or better keeps the boards near 80 °C in a 30 °C room. Roughly 40 × 40 × 20 mm finned per LED, or one larger shared sink. |
| Attachment | Pressure-sensitive thermal tape (e.g. Bond-Ply 100) with at least 10 psi for 30 s, or thermal adhesive. Surfaces clean and flat. No screws: bending the base cracks the solder joints. |
| Printed parts | PLA softens at about 55–60 °C and barely conducts heat. Don't mount LEDs straight onto a printed LED tube; put a metal sink between them. |
| Stability | Blue LED output falls as the junction heats. A steady temperature keeps excitation steady between frames. |

## Safety

About 2 W of 470 nm light is a blue-light eye hazard. Don't look into the LEDs, especially outside an enclosure.

## Open items

- Supply: the gantry's 24 V supply (check its label) or a separate 24 V supply
- Gateway GPIO pin choice
- Heat-sink part and how it mounts to the LED tube ([`instrument/cad/led-tube/`](../instrument/cad/led-tube/) has no model yet)
- Excitation filter (about 470/40) and emission filter (about 525/50) to buy
- Bench test: measure LED current (0.1 Ω resistor method in the BuckPuck datasheet) and board temperature before mounting
