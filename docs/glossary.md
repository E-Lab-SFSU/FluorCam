# Glossary

Canonical terms for FluorCam. Prefer these in new docs and code comments.

| Term | Meaning |
|------|---------|
| **FluorCam** | The instrument / this project |
| **Fluorescence imaging** | Excitation of fluorophores at a matched wavelength, then capture of weaker Stokes-shifted emission with the astronomy camera (not room “fluorescent lighting”) |
| **Gateway** | Raspberry Pi 5 (`robocam`); **experiment orchestrator** — session code, camera stack, gantry commands, lighting commands, campus uplink / remote access |
| **Gantry** | Sovol SV08 used as a **motion stage** to move the camera (not as a print workflow) |
| **SPI-XI** | Hostname / OS image on the gantry host (`sovol`); Klipper/Moonraker live here |
| **Camera** | Player One Uranus-M PRO on **USB to the gateway** |
| **Link** | **Direct Ethernet** between gateway `eth0` and gantry `eth0` (`192.168.50.1` on SPI-XI) |
| **Lighting** | Wavelength-specific **excitation** path for fluorescence (hardware TBD; for GFP, blue about 470 nm with a green emission filter about 525/50 on the camera, see [GFP wavelength targets](lighting-control-options.md#gfp-wavelength-targets)); **commanded by the gateway**; may be actuated via gantry Klipper IO, an aux Klipper MCU, or a separate Pi-attached controller (see [lighting-control-options.md](lighting-control-options.md)) |

## Topology

```mermaid
flowchart LR
  laptop[Laptop]
  connect[RaspberryPiConnect]
  gateway[Gateway_Pi5]
  camera[Camera_USB]
  gantry[Gantry_SPI-XI]
  lighting[Lighting_TBD]
  laptop -->|outbound| connect
  connect --> gateway
  gateway -->|USB| camera
  gateway -->|"direct Ethernet"| gantry
  gateway -->|commands| lighting
  gantry -.->|optional_IO| lighting
```

- The camera is **not** attached to the Sovol; it is USB on the gateway.
- Day-to-day gantry access is from the gateway over the direct Ethernet link (`ssh sovol@192.168.50.1`, Mainsail/Moonraker on that address).
- Prefer **gantry** over **printer** in prose. Keep Klipper filenames (`printer.cfg`) and paths like `/home/sovol/printer_data/` as literal host facts.

Device dump for the gantry host: [spi-xi.md](spi-xi.md). Camera USB identity: [instrument/camera/README.md](../instrument/camera/README.md). Vendor indexes: [vendors/](vendors/).
