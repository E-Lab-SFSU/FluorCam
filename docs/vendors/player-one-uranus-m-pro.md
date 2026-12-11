# Player One Uranus-M PRO (camera)

## Role on FluorCam

Imaging **camera** on the **gateway** over USB. Not attached to the gantry host.

## Official documentation

| Resource | URL |
|----------|-----|
| Product page | https://player-one-astronomy.com/product/uranus-m-pro-usb3-0-mono-cooled-camera-imx585/ |
| Camera manual (PDF) | https://player-one-astronomy.com/download/Product%20specification%20manual/Uranus-M%20Pro%20camera%20Munual.pdf |
| Manuals index | https://player-one-astronomy.com/service/manuals/ |
| Software / SDK downloads | https://player-one-astronomy.com/service/software/ |
| SDK history | https://player-one-astronomy.com/service/software/sdk-history/ |

## Key facts for this instrument

| Item | Value |
|------|--------|
| Sensor | Sony IMX585 mono, ~8.3 MP (3856×2180), 2.9 µm |
| Interface | USB 3.0/2.0 Type-C data |
| Cooling power | 12 V DC 5.5×2.1 mm (vendor: capable supply; cooler draw up to ~3 A class — size PSU with headroom; product page cites ≥5 A adapters) |
| Observed USB ID | `a0a0:5855` (Bus 002 Device 002, 11 Dec 2026) |
| Gateway presence | `lsusb` on `robocam` |

## How we use it

- Lab identity and re-check: [`instrument/camera/README.md`](../../instrument/camera/README.md)
- SDK install on gateway: download Linux Camera SDK from the software page above, then `bash scripts/install-playerone-sdk.sh <sdk-zip>` → `~/fluorcam-data/sdk/playerone/` + udev ([`scripts/README.md`](../../scripts/README.md))
- Control stack: Player One SDK ctypes wrapper in `instrument/camera` (`fluorcam_camera grab-mean`); Picamera2 / OpenCV may follow
- Mechanical: `instrument/cad/player-one/`, `instrument/cad/camera-mount/`
- Bringup note: current lab PSU may be under-rated vs vendor cooling guidance — track on the wiki Bringup list
