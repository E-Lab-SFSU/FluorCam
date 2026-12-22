# Focus on the Siemens star, 21 December 2026

First Z focus session for the camera on the gantry. Run on the gateway (`robocam`) over Tailscale SSH, from about 16:10 to 16:53 PST (00:10–00:53 UTC on 22 December). This run is named after the start of the final sweep (d).

## Result

Best focus is **about 122 mm above the camera's starting height** (sweep d: −1.8 mm by parabola fit, −2.5 mm by best sample). Depth of focus is about 4 mm. The camera was left at −2.5 mm with the motors released.

| Preview | What it shows |
|---------|---------------|
| [preview.png](preview.png) | Best frame, downscaled, contrast-stretched |
| [preview-center-1to1.png](preview-center-1to1.png) | Star centre at full resolution, contrast-stretched |

Full-resolution frames stay on the gateway (see `bulk` in [manifest.json](manifest.json)).

## Conditions

| Item | Value |
|------|-------|
| Target | Printed Siemens star on the bed |
| Light | Ambient room light only (no excitation lighting yet). It faded through the session (sunset 16:55 PST). |
| Camera | Uranus-M PRO, RAW8, full frame 3856×2180 |
| Exposure (sweep d) | 5 s, gain 459, offset 6, chosen by `auto-expose` |
| Gantry | No Z stop: never homed. Each sweep declares its start with `SET_KINEMATIC_POSITION` and releases with `M84`. Z only, 5 mm/s. Nozzle heater target 0 throughout. |
| Print head | Detached, on the bench, still wired to the toolhead board |

## Sweeps

Heights are relative to the camera's height before sweep a. That start is not a repeatable reference until the gantry has a Z stop.

| Sweep | Start | Best | Score | Notes |
|-------|-------|------|-------|-------|
| [a](sweeps/a/) | 0 | +100 (limit) | old | Envelope ±100 mm. Sharpness still rising at the limit. |
| [b](sweeps/b/) | +100 | +117.9 (fit) | old | Light rising during the run, biasing low |
| [c](sweeps/c/) | +116.5 | +124.8 (fit) | old | Light fell 36% in 4 minutes, biasing high (see below) |
| [d](sweeps/d/) | +124.0 | **+122.2** (fit) | corrected | Light fell 19%; measured drift +0.2% / +0.1% per pass |

Sweeps a and b ran from prototype scripts. Sweeps c and d ran `python -m fluorcam_camera focus-sweep` at commits `e5119d4` and `e946239`.

## What we learned

- **Fading light biased the old score.** It used 2×2 binning and divided by mean². At fixed focus it rose 70% for a 7× drop in light, because noise read as edges ([noise test](../2026-12-22-0044/)). Each pass scans upward in Z, so the bias pushed the best point up (sweep c) or down (sweep b, rising light).
- **The corrected score** uses 4×4 binning and divides by contrast² (98th − 2nd percentile). At fixed focus it rises 3% for a 5× drop in light and still falls 4% / 13% for 1 / 2 px of blur ([noise test](../2026-12-22-0044/)). Each fine pass is also bracketed by a reference measurement for drift. Sweep d lands between the two biased results, as expected.
- **The 0.5 mm pass is finer than the data can resolve**: samples from −2.5 to −1.0 mm agree within 0.3%. A 1 mm final step would do.
- **The image moves sideways a little with Z** (the star shifts up-right between c and d). The camera or gantry axis is probably not quite vertical.
- **Ambient light needs 5 s at gain 380–460**, near the auto-exposure ceiling, and is gone after sunset. Repeatable sweeps need steady light until the instrument has its own illumination.

## Open items

- A Z stop (or other Z reference), so a focus height can be recorded and reused
- Persistent nozzle-heater lockout in `printer.cfg` (still only off at runtime)
- A repeat of sweep d in steady light, with `--fine-mm 2 1`
