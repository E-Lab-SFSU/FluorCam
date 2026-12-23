# Camera

Camera control that runs on the **gateway** (Raspberry Pi 5). Hardware is the Player One Uranus-M PRO (**mono** IMX585). Full control stack (SDK / Picamera2 / OpenCV backends for exposure, gain, stills, raw burst) will grow under `src/`. Today: `grab-mean`, `auto-expose`, `focus-sweep`, `center-target`, `mosaic`, `stitch` and `read-qr`.

**Campaign 2 (imaging):** wiki [Campaign-Imaging](https://github.com/E-Lab-SFSU/FluorCam/wiki/Campaign-Imaging) · published runs [data/campaigns/imaging/](../../data/campaigns/imaging/) (first-light is a phase of this campaign).

Terms: [docs/glossary.md](../../docs/glossary.md). Instrument layout: [../README.md](../README.md). Vendor notes: [docs/vendors/player-one-uranus-m-pro.md](../../docs/vendors/player-one-uranus-m-pro.md).

## Hardware on the gateway

Observed on the Pi (`robocam@robocam`) with `lsusb` on 11 December 2026:

| Field | Value |
|-------|--------|
| Model | Player One Uranus-M PRO |
| USB ID | `a0a0:5855` |
| Bus / device | Bus 002 Device 002 |

The camera is attached to the gateway over **USB** (not to the gantry). Mechanical parts live under [`../cad/player-one/`](../cad/player-one/) and [`../cad/camera-mount/`](../cad/camera-mount/).

```bash
lsusb | grep -i 'player one\|a0a0:5855'
```

## Smoke test: grab one frame + mean intensity

Because the sensor is **mono**, “average color” here means **mean gray / mean intensity** (printed `mean_r/g/b` are the same value).

### 1. Install Player One Camera SDK (once)

```bash
cd ~/src/FluorCam
bash scripts/install-playerone-sdk.sh
. ~/fluorcam-data/sdk/playerone/env.sh
```

That fetches the latest Linux SDK from [Player One software](https://player-one-astronomy.com/service/software/), installs `libPlayerOneCamera.so` under `~/fluorcam-data/sdk/playerone/`, writes `env.sh` (`PLAYERONE_SDK_LIB` / `LD_LIBRARY_PATH`), and installs udev rules. Optional: `SYSTEM=1` also installs into `/usr/local/lib`.

### 2. Install this package

```bash
cd ~/src/FluorCam
python3 -m venv ~/fluorcam-data/live/camera-test/venv
~/fluorcam-data/live/camera-test/venv/bin/pip install -e './instrument/camera[dev]'
```

### 3. Grab and average

```bash
~/fluorcam-data/live/camera-test/venv/bin/python -m fluorcam_camera grab-mean \
  --save /tmp/fluorcam-frame.png
```

Useful flags: `--exposure-us 50000`, `--gain 100`, `--auto` (auto exposure first), `--raw16`, `--offset 6`, `--max-side 512` (smaller ROI), `--json`, `--lib /path/to/libPlayerOneCamera.so`.

## Exposure and gain

The instrument has no illumination of its own yet, so captures rely on ambient light, and the right settings change with the room. `auto-expose` finds them and prints them as JSON:

```bash
~/fluorcam-data/live/camera-test/venv/bin/python -m fluorcam_camera auto-expose --save /tmp/ae.png
```

It brings the 99th-percentile brightness to 70% of full scale, leaving headroom so highlights don't clip. Brightness is treated as proportional to exposure × 10^(gain/200), because gain is in 0.1 dB steps. It usually settles in 3–5 frames. The policy comes from the camera's own presets (`POAGetGainsAndOffsets`):

| Setting | Value | Why |
|---------|-------|-----|
| Base gain | 210 | High conversion gain (HCG) and unity gain (1 e/ADU): low read noise with good dynamic range. Exposure varies first at this gain. |
| Longest exposure | 5 s (`--auto-max-exposure-us`) | Above this, gain rises instead. |
| Highest gain | 500 (`--auto-max-gain`) | The vendor's lowest-read-noise point. More gain adds no signal-to-noise. |
| Shortest exposure | 100 µs | Below this, gain drops toward 0 (highest dynamic range). |
| Offset | 3 / 6 / 120 at gain 0 / 210 / 500 | Vendor black-level presets for the chosen gain. Override with `--offset`. |

If the light is out of range, the command says the scene is too dark or too bright and keeps the last settings. The camera's built-in auto exposure isn't used: it caps exposure at 1 s and controls mean brightness rather than highlights.

`--raw16` captures the sensor's full 12 bits, left-aligned in 16 (the low 4 bits are always 0). RAW8 is the default.

On 21 December 2026, the Siemens star under ambient room light needed 5 s at gain 376.

## Focus sweep (Z on the gantry)

`focus-sweep` moves the gantry in Z, scores each frame for sharpness and parks the camera at the best focus. Point the camera at a sharp target first, such as a Siemens star. Run it on the gateway:

```bash
. ~/fluorcam-data/sdk/playerone/env.sh
~/fluorcam-data/live/camera-test/venv/bin/python -m fluorcam_camera focus-sweep \
  --up-mm 100 --down-mm 20 --out ~/fluorcam-data/live/focus-sweep-$(date +%F)
```

The gantry has **no Z stop yet**, so the command works relative to where the camera is now:

| Rule | Behavior |
|------|----------|
| Homing | Never homes. It declares the start position with `SET_KINEMATIC_POSITION` and releases the motors with `M84` at the end. It ignores a "homed" Z unless `--trust-z-homing` is given: any `G28` marks Z homed at 0 (`set_position_z: 0` in `[homing_override]`), which is false until there is a Z stop. |
| Envelope | `--up-mm` / `--down-mm` are required. It never sends a target outside them. |
| Axes | Z only. It never commands X or Y. |
| Checks | Each move runs at 5 mm/s by default, waits for completion and checks Klipper's reported Z. Any error stops the sweep and releases the motors. |
| Heater | It refuses to start unless the nozzle heater target is 0, and sets it to 0 again before moving. |
| Acceleration | Capped at `--accel` (default 500 mm/s²) for the run and restored at the end. The gantry's stock 40000 mm/s² jolts the loosely mounted camera. |

Unless `--exposure-us` is given, the command auto-exposes once before the first move. It then holds those settings for the whole sweep so the frames are comparable.

The search runs a 10 mm coarse walk in the improving direction, then 2 mm and 0.5 mm grids around the best point. Fine grids and the final park are approached from below to take up backlash.

Ambient light drifts during a sweep. On 21 December 2026 it fell 36% in 4 minutes, and the first version of the metric read the extra noise as sharper focus. Two corrections handle this now:

| Correction | How | Measured effect |
|------------|-----|-----------------|
| Noise-robust score | Gradient energy over the central crop, binned 4×4 (16× less noise variance), divided by contrast² (98th − 2nd percentile). Contrast scales with the light and cancels the black-level offset. | At fixed focus, a 3× drop in light raises the score 3% (the old 2×2, mean² score: +70%). 1 px of blur lowers it 4%. |
| Drift bracketing | Each fine pass measures a reference Z (the current best) before and after the grid. Every sample is divided by the drift interpolated linearly in time. | `log.csv` keeps both the raw `sharpness` and the `corrected` value used to pick the best. The log prints the drift per pass. |

The output directory holds `log.csv` (raw and drift-corrected scores, mean brightness), a preview per step, `final_full.png` and `summary.json`. If the best point sits on the envelope edge, `at_limit` is true and the real peak may lie beyond it. Re-run with a wider envelope from the new position.

On 21 December 2026, the Siemens star came into focus about 118 mm above the camera's starting height, with roughly 4 mm of depth of focus. Without a Z reference, that height can't be repeated yet.

## Clearance at the front of the printer

With the current camera mount, the camera may hit the printer frame at the front (low Y) when Z is near its maximum. This isn't a problem at normal testing heights. The commands can't check for it, because Z is never homed and its height isn't known. When Z is near the top, keep the camera away from the front, and don't run a full-bed card search: by default it sweeps to about Y 3.

## Centre the target (X/Y on the gantry)

`center-target` moves the gantry in X/Y until the Siemens star sits in the middle of the frame:

```bash
python -m fluorcam_camera center-target --out ~/fluorcam-data/live/center-$(date +%F)
python -m fluorcam_camera center-target --home-xy --out …                    # also report absolute XY
python -m fluorcam_camera center-target --home-xy --goto 220.98 319.86 --out …  # a stored card position
```

1. Find the star centre: a least-squares intersection of the spoke edges, re-solved on a window centred on the star (about 1 px on synthetic stars).
2. Calibrate with two 2 mm moves (+X, +Y) to get pixels per mm and the camera's rotation. Skip this with `--calibration` and an earlier `summary.json`.
3. Move to centre it, and repeat until it is within `--tolerance-px` (default 10).

| Rule | Behavior |
|------|----------|
| Z | Never commanded. |
| Homing | Without `--home-xy`, never homes and works relative to where the camera is. With it, sends exactly `G28 X Y` (a bare `G28` homes Z through `[homing_override]`). It then returns to the start point, using the MCU step counters to measure the homing travel, or goes to `--goto`. |
| Envelope | Every move stays within `--envelope-mm` (default 15) of the start or `--goto` point. Each move is checked against Klipper's reported position. Single corrections over `--max-step-mm` are refused. |
| End | Always `M84`: any `G28` marks Z homed at 0, which is false. |
| Heater | Refuses to start unless the nozzle heater target is 0. |
| Acceleration | Capped at `--accel` (default 500 mm/s²) before any move, `G28 X Y` included, and restored at the end. At the stock 40000 mm/s², X sensorless homing slipped and the camera was likely knocked off axis. |

Exposure is auto-exposed once before any move, unless `--exposure-us` is given. Output: `summary.json` (move, final offset, px/mm, µm/px, and the absolute `target_center_xy` when homed), `log.json`, a preview per step and `final_full.png`.

On 21 December 2026 the scale was 12.2 µm/px on the card (field about 47 × 27 mm). The camera is rotated 1–2° from the gantry axes. After `G28 X Y` the star centre was at X 220.98, Y 319.86. X homing slipped about 7 mm against the stop (Y was clean), so treat stored XY as a starting point and let the command re-centre.

## Mosaic of the card (X/Y on the gantry)

`mosaic` steps the camera over a grid of overlapping tiles centred on where it is now, and `stitch` assembles them and measures the card. Capture runs on the gateway with numpy only. Stitching needs OpenCV (`pip install -e './instrument/camera[mosaic]'`) and is meant for the workstation, on the mirrored live data.

```bash
# gateway: plan only, then capture (centre on the star first with center-target)
python -m fluorcam_camera mosaic --calibration ~/fluorcam-data/live/xy-center-2026-12-21/summary.json \
  --width-mm 110 --height-mm 80 --out ~/fluorcam-data/live/mosaic-$(date +%F) --dry-run
python -m fluorcam_camera mosaic --calibration … --width-mm 110 --height-mm 80 --raw16 --out …

# workstation: stitch, measure, and check against the card's nominal size
python -m fluorcam_camera stitch ~/fluorcam-data/live/mosaic-… --expect-mm 85.6 54
```

| Rule | Behavior |
|------|----------|
| Z | Never commanded. |
| Grid | Covers `--width-mm` × `--height-mm` (gantry X × Y) with at least `--overlap` (default 0.30). The calibration J only lays out the grid. Plans reaching past `--max-envelope-mm` (default 30) from the start are refused. `--dry-run` prints the plan without touching the camera or gantry. |
| Vibration | The camera sits loosely in its mount and the mount rings after a move. Acceleration drops to `--accel` (default 500 mm/s²) for the run and is restored at the end. The gantry dwells `--settle-s` (default 5 s) before every frame. Each tile's sharpness is logged, so a blurred frame stands out. |
| Backlash | Every tile is approached from −X/−Y (`--backlash-mm`, default 0.5). |
| Homing | None by default (relative to the start). `--home-xy --goto X Y` sends exactly `G28 X Y`, and every target is then also checked against the gantry's XY range. |
| End | Returns to the start, restores acceleration, `M84`. |

`stitch` places each tile from its stage offset and refines the placement by phase correlation of the overlaps. It refits J (px per mm, rotation, X/Y scale) over the whole grid, matches tile gains (ambient light drifts), and feather-blends `mosaic.png`. It then fits the four card edges with sub-pixel line fits and converts them to gantry mm through the refitted J. `stitch.json` reports:

| Field | Meaning |
|-------|---------|
| `J_mosaic` vs `J_calibration` | Long-baseline calibration against the 2 mm one. A change in `rotation_deg` means the camera has turned in its mount. |
| `xy_scale_ratio`, `axis_skew_deg` | Whether gantry X and Y steps match, and whether the axes are square. |
| `stage_scatter_rms_px` | How far the tiles sit from a perfect grid (stage repeatability, ringing). A large value with seams in the mosaic points to camera tilt. |
| `card` | Sides, corner angles and diagonals in mm. `sides_complete` is false where the card runs off the mosaic. |
| `validation` | Measured against `--expect-mm`: error in mm and %. |

The card is assumed to be lighter than the bed. Use `--card dark` if it is darker. If the card runs off the mosaic, the measurement refuses rather than guessing.

`read-qr` decodes the QR code on the back of the card from a phone photo (`--image photo.jpg`), or from a live frame with the card turned face down. It prints the text and any dimensions it finds in it (`85.6 x 54 mm`, `W=…`), ready for `--expect-mm`.

The 2 mm calibration from 21 December 2026 shows the X and Y image axes 2.3° from square and the X/Y scales 4% apart. Its +Y move also reversed X, so about 0.07 mm of backlash would explain both. The mosaic's long-baseline refit should settle it.

## Card edges in absolute XY

`seek-edges` checks whether the card fits inside the gantry's reach before a large mosaic. It homes X/Y, centres on the star, then steps outward along +X, −X, +Y and −Y until the card edge shows in a frame:

```bash
python -m fluorcam_camera seek-edges --goto 220.98 319.86 \
  --calibration ~/fluorcam-data/live/mosaic-2026-12-21/stitch/stitch.json \
  --exposure-us 15000000 --gain 500 --raw16 --out ~/fluorcam-data/live/seek-$(date +%F)
```

| Rule | Behavior |
|------|----------|
| Homing | Exactly `G28 X Y`, with acceleration already capped, then `--goto` and one centring on the star. |
| Reach | Every target, including the −X/−Y backlash approach, stays `--margin-mm` (default 3) inside the XY range (0–355, 0–364). An edge the camera can't reach may still be seen, up to half a field beyond. One that can't be seen is reported as `beyond_reach`, never driven toward. |
| Corners | Visited only when in reach. Others are listed as `in_reach: false`. |
| Steps | 0.4 of the field along each axis, so the edge always lands inside some frame. |
| End | Back to the star, acceleration restored, `M84`. |

Use the `stitch.json` of a mosaic for `--calibration` (its `J_mosaic`): the 2 mm centring calibration is distorted by backlash. `summary.json` gives the star's absolute XY, each edge's X or Y, the card's width and height where both edges were found, and the corners.

Unit tests (no camera):

```bash
cd instrument/camera && python -m pip install -e '.[dev]' && pytest -m 'not live'
```

Live (on gateway with SDK + camera):

```bash
pytest -m live
```
