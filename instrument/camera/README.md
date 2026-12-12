# Camera

Camera control that runs on the **gateway** (Raspberry Pi 5). Hardware is the Player One Uranus-M PRO (**mono** IMX585). Full control stack (SDK / Picamera2 / OpenCV backends for exposure, gain, stills, raw burst) will grow under `src/`.

**Campaign 2 (first-light):** wiki [Campaign-Camera-First-Light](https://github.com/E-Lab-SFSU/FluorCam/wiki/Campaign-Camera-First-Light) · published previews [data/campaigns/camera-first-light/](../../data/campaigns/camera-first-light/).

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

Useful flags: `--exposure-us 50000`, `--gain 100`, `--max-side 512` (smaller ROI), `--json`, `--lib /path/to/libPlayerOneCamera.so`.

Unit tests (no camera):

```bash
cd instrument/camera && python -m pip install -e '.[dev]' && pytest -m 'not live'
```

Live (on gateway with SDK + camera):

```bash
pytest -m live
```
