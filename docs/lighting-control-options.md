# Lighting control options

Options note — **not** a final lighting design or BOM. The gateway (Pi 5) remains the experiment orchestrator. Lighting hardware is still TBD (wavelength LEDs, blackbody/lamps, grating sweep, beam rotation).

Wiring and heat-sink plan for the blue LEDs on hand: [lighting-excitation.md](lighting-excitation.md).

Terms: [glossary.md](glossary.md). Gantry vendor IO notes: [vendors/sovol-sv08.md](vendors/sovol-sv08.md).

```mermaid
flowchart TB
  gateway[Gateway_Pi5_orchestrator]
  camera[Camera_USB]
  gantry[Gantry_SPI-XI_Klipper]
  lighting[Lighting_TBD]
  gateway --> camera
  gateway --> gantry
  gateway -->|"direct GPIO/USB or via gantry"| lighting
  gantry -.->|"optional PWM/stepper/aux MCU"| lighting
```

## Who owns the experiment

The **gateway** issues lighting commands in the same session as camera capture and gantry motion. Remote access already lands on the Pi; do not put experiment sequencing only on the gantry UI.

## Can the gantry drive lighting?

**Yes, for many cases, without replacing the SV08 MCU firmware with a custom non-Klipper binary.** SPI-XI already runs **Klipper** on the main and toolhead MCUs. From the gateway, Moonraker/G-code can drive:

| Mechanism | Typical use |
|-----------|-------------|
| `[fan_generic]` / `[output_pin]` (incl. PWM) | LED-driver enable/dim, lamp relay/SSR, shutter |
| Spare fan / EXP pins | Extra digital or PWM channels (after a live pin audit) |
| `[neopixel]` (where appropriate) | Addressable LED chains |
| Stepper / extra stepper | Grating angle, beam rotation, filter wheels |
| Extra `[mcu]` (e.g. Pico with Klipper) | More GPIO while staying in the Moonraker path |

Always audit pins against the live `/home/sovol/printer_data/config/printer.cfg` (see [spi-xi.md](spi-xi.md)) before wiring. Pin names and free IO differ by board revision and stock config.

## Custom firmware vs another controller

| Path | Verdict |
|------|---------|
| Keep Klipper; add config + macros | **Preferred** for simple PWM/digital/stepper lighting |
| Add an **extra Klipper MCU** (Pico, etc.) | **Preferred** when the SV08 boards lack free pins but G-code timing is enough |
| Replace SV08 MCU firmware with one-off lighting firmware | **Avoid** — loses the motion stack and host integration |
| Separate lighting controller on the **gateway** (GPIO, USB DAC/relay, dedicated MCU not under Klipper) | **Use when** channel count, analog quality, hard real-time, or safety interlocks exceed spare SV08 pins / PWM suitability |

So: we do **not** need custom non-Klipper firmware on the Sovol boards to explore lighting. We **may** need another controller (extra Klipper MCU or Pi-attached) if the modality outgrows spare IO.

## GFP wavelength targets

The first target is GFP in *Drosophila* eggs. These are spectral targets for picking parts, not chosen parts. The LED supplies the **excitation** light. The GFP **emission** is the green signal the camera records.

| Element | Target | Why |
|---------|--------|-----|
| Excitation LED | Blue, about **470 nm** (465–490 nm) | EGFP absorbs most strongly at 488 nm. 470 nm LEDs are common. |
| Excitation filter (in front of the LED) | Blue band-pass, for example **470/40** | Blue LEDs also emit some green light, which would pass the emission filter and raise the background. |
| GFP emission | Peak about **507–510 nm** | The signal |
| Emission filter (camera filter flange) | Green band-pass, about **525/50** (about 500–550 nm) | Blocks reflected excitation light, which is far brighter than the emission |

Notation: 525/50 means centred at 525 nm, 50 nm wide.

These numbers assume EGFP or a similar variant (S65T and its descendants), which most current fly lines carry. Wild-type GFP absorbs best at 395 nm and only weakly near 475 nm, so confirm the variant from the fly stock's description before buying an LED. The deep-red LEDs on hand don't excite GFP.

## Candidate modalities (inventory only)

| Modality | Likely actuation | Notes |
|----------|------------------|-------|
| Discrete wavelength LEDs + drivers | PWM / digital from gantry or Pi | Lab already cataloged assorted LEDs, deep-red LEDs, LED driver PSUs |
| Blackbody / broadband lamp | Relay/SSR, dimmer, or shutter | Thermal/safety interlocks may push toward a dedicated controller |
| Grating to sweep wavelengths | Stepper (angle) | Natural fit for Klipper stepper or aux MCU |
| Rotate beam around target | Stepper / rotator | Same as grating — motion-like |
| Filter / polarizer swap | Stepper or servo | Align with modular mount work on Bringup |

No BOM or part picks in this document.

## Decision rule

1. Define required channels, update rates, and safety needs for the chosen modality.
2. Pin-audit SPI-XI (`printer.cfg` + board silkscreen).
3. If spare PWM/digital/stepper capacity fits → drive via gantry Klipper from the gateway.
4. If not → add an aux Klipper MCU **or** a Pi-attached lighting controller; gateway still orchestrates.
5. Do not flash custom non-Klipper firmware onto the SV08 motion MCUs for lighting alone.
