# Camera

Camera control that runs on the **gateway** (Raspberry Pi 5), following RoboCam 3.1’s camera handler. That is the Player One SDK, Picamera2, and OpenCV backends: exposure, gain, resolution, stills, and raw burst. Source will land under `src/`.

Terms: [docs/glossary.md](../../docs/glossary.md). Instrument layout: [../README.md](../README.md).

## Hardware on the gateway

Observed on the Pi (`robocam@robocam`) with `lsusb` on 11 December 2026:

| Field | Value |
|-------|--------|
| Model | Player One Uranus-M PRO |
| USB ID | `a0a0:5855` |
| Bus / device | Bus 002 Device 002 |

The camera is attached to the gateway over **USB** (not to the gantry). Mechanical parts for the body and mount live under [`../cad/player-one/`](../cad/player-one/) and [`../cad/camera-mount/`](../cad/camera-mount/). Gantry host topology and mount notes are in [docs/spi-xi.md](../../docs/spi-xi.md).

To re-check presence from a gateway shell:

```bash
lsusb | grep -i 'player one\|a0a0:5855'
```
