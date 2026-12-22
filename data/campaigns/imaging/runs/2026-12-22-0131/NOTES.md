# Star centring and X/Y homing return, 21 December 2026

Two short runs on the Siemens star of the calibration card, at about 17:19 and 17:31 PST (01:19 and 01:31 UTC on 22 December). Run on the gateway (`robocam`) from prototype scripts, before `center-target` was added to the camera package. The scripts are kept here under `tools/`. This run is named after the start of the second part.

## Result

The star's centre is at **X 220.975, Y 319.855** in absolute gantry coordinates, centred to within 1.4 px. The calibration card mosaics and edge seek that followed ([2026-12-22-0258](../2026-12-22-0258/)) started from this position and found the star again within 0.06 mm.

| Preview | What it shows |
|---------|---------------|
| [preview.png](preview.png) | All seven frames, contrast-stretched. The cross marks the frame centre. |

Full-resolution final frames and the downscaled step frames stay on the gateway (see `bulk` in [manifest.json](manifest.json)).

## Parts

| Part | Start (PST) | Homed | What it did | Result |
|------|-------------|-------|-------------|--------|
| [center](center/) | 17:19 | No | Declared the current spot as X150 Y150. Moved +2 mm in X and +2 mm in Y to measure the image shift per mm (J), then moved to centre the star. | J = [[−83.68, −0.82], [2.55, 80.48]] px/mm; star centred to (−1.4, −1.1) px after a (−1.66, +2.06) mm move |
| [home](home/) | 17:31 | Yes (exactly `G28 X Y`) | Measured how far homing moved the toolhead from the MCU step counters, returned to the computed start, then re-centred the star in two steps. | Return missed by +579 px (about 7 mm in X); re-centred at X 220.975, Y 319.855 |

## Conditions

| Item | Value |
|------|-------|
| Target | Commonlands "36 FocusCard" (printed Siemens star), face up on the build plate |
| Light | Ambient room light after sunset |
| Camera | Uranus-M PRO, RAW8, 15 s, gain 500. Step frames saved downscaled to 960 × 543; final frames full 3856 × 2180. |
| Motion | X/Y only, never Z. 10 mm/s for small moves, 50 mm/s for the return. Gantry `max_accel` 40000 (no cap yet). 1 s settle, no backlash approach. Motors released with `M84` after each part. Nozzle heater target 0 throughout. |
| Software | Prototype scripts in `center/tools/` and `home/tools/` (`star_center.py` is the same in both), on the camera package at `ca2d7a5` |

## What we learned

- **The 2 mm calibration was short:** 83.7 px/mm in X and 80.5 px/mm in Y, against 87.1 and 87.3 measured later over long baselines in the mosaics. Backlash takes up part of a short move. Later commands approach every point from −X/−Y and measure the scale over longer moves.
- **X lost about 7 mm at 40000 mm/s².** After homing, the return to the computed start missed the star by 7.06 mm in X (and 0.02 mm in Y). The scripts ran at the gantry's full acceleration. Since then every camera command caps acceleration at 500 mm/s², the gantry's `max_accel` is 1000, and homing has repeated within 0.06 mm.
- **Homing X/Y with exactly `G28 X Y` marks Z homed at 0** (from `[homing_override]`), which is false, so `M84` at the end is required to clear it.
- **The step counters measure the homing travel** (+134.09, +40.16 mm here), which is how a pre-homing position is recovered.

These lessons went into the camera package as `center-target` (`95efd1b`) and the acceleration cap (`50a5a68`).
