# Vendor documentation

Curated indexes for devices used on FluorCam. Official manuals stay as **links** (no large PDFs in this repo). Our operator dumps stay elsewhere under `docs/` and component READMEs.

| Device | Role | Page |
|--------|------|------|
| Raspberry Pi 5 | **Gateway** — experiment orchestrator | [raspberry-pi-5.md](raspberry-pi-5.md) |
| Sovol SV08 / SPI-XI | **Gantry** — motion stage (Klipper/Moonraker) | [sovol-sv08.md](sovol-sv08.md) |
| Player One Uranus-M PRO | **Camera** — USB to gateway | [player-one-uranus-m-pro.md](player-one-uranus-m-pro.md) |
| Luxeon Star SW-12-B4 + LuxDrive BuckPuck | **Lighting** — blue LEDs and drivers on hand for GFP excitation | [luxeon-star-led-parts.md](luxeon-star-led-parts.md) |

Lighting is not built yet; wiring and heat-sink plan for the parts on hand: [../lighting-excitation.md](../lighting-excitation.md). Control options (gantry IO vs aux MCU vs separate controller): [../lighting-control-options.md](../lighting-control-options.md).

Terms: [../glossary.md](../glossary.md).
