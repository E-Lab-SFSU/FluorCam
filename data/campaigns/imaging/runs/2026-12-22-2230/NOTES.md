# FA 12 mm lens trial and refocus of the original lens, 22 December 2026

A trial of an FA 12 mm 1.2" lens on the camera, from about 13:45 to 14:33 PST (21:45–22:33 UTC). Run on the gateway (`robocam`) over Tailscale SSH, with an operator at the gantry. The FA lens never came into focus, so the original lens went back on and was refocused. This run is named after the start of that last sweep (f).

## Result

**The FA 12 mm lens did not focus at any height tried.** Two problems stacked up. The iris was fully closed for the first three sweeps. Once it was open, the lens sat too far from the sensor with the extender fitted, and too close without it. A spacer between the two lengths should work. The extender's thickness was not recorded.

**The original lens is back in focus about 0.5 mm above the session start** (sweep f: best +121.5 mm, with raw scores flat from +119.5 to +121.5 mm). That matches where sweep d of [2026-12-22-0049](../2026-12-22-0049/) left it. The star now sits up and to the left of the frame centre, so the camera or lens probably shifted in the mount during the swaps.

| Preview | What it shows |
|---------|---------------|
| [preview.png](preview.png) | Original lens at best focus (sweep f), contrast-stretched |
| [preview-fa12.png](preview-fa12.png) | Six FA 12 mm and original-lens frames, labelled, each contrast-stretched |

Full-resolution frames stay on the gateway (see `bulk` in [manifest.json](manifest.json)).

## Conditions

| Item | Value |
|------|-------|
| Target | Commonlands "36 FocusCard" (printed Siemens star), face up on the build plate |
| Light | Ambient afternoon room light. The operator's shadow sometimes fell on the card. |
| Camera | Uranus-M PRO, RAW8, full frame 3856 × 2180, gain 210, offset 6. Exposure from `auto-expose` (or fixed, per part below). |
| Motion | Z only; X/Y never commanded. No Z stop: each part declares its start with `SET_KINEMATIC_POSITION` and releases with `M84`. 5 mm/s, acceleration capped at 500 mm/s². Nozzle heater target 0 throughout. |
| Clearance | The operator measured, at −200 mm on the running total, about 160 mm from the FA lens front to the bed and 100 mm from the bottom of the camera mount to the bed. The mount hits the bed before the lens does. The mount-to-bed gap was about 300 mm at the session start. |
| Software | Camera package at `7e59789`. The Z steps ran from [zsteps/zsteps.py](zsteps/zsteps.py), an inline script using the package. |

## Parts

Heights are a running total of commanded Z moves since the session start, which was where sweep d of 2026-12-22-0049 left the camera. Sweep f landed within about 0.5 mm of that start, so the total held up.

| Part | Start (PST) | Lens setup | Command | Range (session mm) | Parked | Notes |
|------|-------------|------------|---------|--------------------|--------|-------|
| [a](sweeps/a/) | 13:45 | FA 12, extender, iris closed, ring as found | `focus-sweep --up-mm 10 --down-mm 300` | +10 to −240 | −210.5 | Score rose as the card grew in the frame, not with sharpness |
| [b](sweeps/b/) | 13:50 | same | `--up-mm 0 --down-mm 89` | −210.5 to −220.5 | −210.5 | One coarse step, then flat |
| [c](sweeps/c/) | 13:54 | ring fully CCW | `--up-mm 20 --down-mm 20` | −220.5 to −190.5 | −200 | Shallow peak, still blurred |
| frames | 14:02–14:06 | ring fully CW | `grab-mean` | −200 | | Same blur at the card, and hand-held at 30 and 15 mm |
| [d](sweeps/d/) | 14:09 | iris opened, ring half-way | `--up-mm 30 --down-mm 90` | −290 to −190 | −290 | Score still rising at the −90 mm limit (mount about 10 mm above the bed) |
| raise | 14:12 | | Z +40 | | −250 | |
| frames | 14:12–14:15 | ring half-way, +1/8, +1/4 CW, fully CCW | `grab-mean` | −250 | | No visible change; hand-held at 30 mm also blurred |
| [e](sweeps/e/) | 14:21 | extender removed, ring fully CCW | `--up-mm 150 --down-mm 20` | −260 to −220 | −241 | Shallow peak at +9, blurred; ring fully CW worse |
| [zsteps](zsteps/) | 14:25 | ring fully CCW | [zsteps.py](zsteps/zsteps.py) | −241 to −121 | −121 | Blur stays about the same in pixels as the card shrinks |
| [f](sweeps/f/) | 14:30 | original lens | `--up-mm 160 --down-mm 10` | −131 to +29 | +0.5 | In focus |

Each sweep directory holds `log.csv` (raw and drift-corrected scores, mean brightness), `run.log` and `summary.json`. `dz` in those files is relative to that sweep's own start.

## What we learned

- **A closed iris looks like a focus fault.** At its smallest aperture the lens blurred the star by about the same amount from 15 mm to 370 mm. Turning the focus ring end to end changed almost nothing. With the iris open, auto-exposure dropped from 0.78 s to 0.036 s.
- **With the extender, the FA lens sat too far from the sensor.** It focused closer than the mount allows: the score kept rising to the lowest safe height, and a hand-held card at 30 mm was still blurred.
- **Without the extender, it sat too close.** Fully counter-clockwise (the close-focus end, by elimination) gave the best image at every height, still blurred. Fully clockwise was worse, and raising the camera 120 mm did not help.
- **The focus score can't stand in for looking at the frame when focus is far off.** It rises as the card fills more of the crop, so sweeps a and e reported peaks on blurred images. Check the parked frame by eye.
- **One shaken reference frame skews the drift correction.** In sweep f the closing reference scored 25% low, so the correction scaled the 0.5 mm pass up by as much as 24%. Single frames at dz +119 and +122 also scored 35–50% low. The likely cause is vibration while people worked at the gantry. The pick still lands inside the plateau.

## Open items

- The extender's thickness, and the C-mount spacing the FA 12 mm lens needs on this camera (17.53 mm flange to sensor), before trying the lens again
- Re-centre the star (`center-target`) after the lens swaps
- A Z stop, so focus heights are reproducible without a running total
