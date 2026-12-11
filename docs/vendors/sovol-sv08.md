# Sovol SV08 / SPI-XI (gantry)

## Role on FluorCam

The SV08 is the **gantry** (motion stage), not a print workflow. Host name / image **SPI-XI**, login `sovol`. Klipper + Moonraker run on that host. The gateway reaches it over **direct Ethernet** at `192.168.50.1`.

## Official / primary documentation

| Resource | URL |
|----------|-----|
| Sovol SV08 product | https://www.sovol3d.com/ (search SV08) |
| Sovol support / forum | https://forum.sovol3d.com/ |
| Klipper documentation | https://www.klipper3d.org/ |
| Moonraker | https://moonraker.readthedocs.io/ |
| Mainsail | https://docs.mainsail.xyz/ |

Stock manuals vary by kit revision; prefer the live SPI-XI config dump over generic marketing PDFs when pins disagree.

## Key facts for this instrument

| Item | Value |
|------|--------|
| Host | SPI-XI (Bullseye image read 8 Dec 2026) |
| User | `sovol` (factory default password not stored in repo) |
| Address on link | `192.168.50.1/24` |
| Main MCU | `stm32f103xe` (Klipper) |
| Toolhead MCU | `stm32f103xe` as `[mcu extra_mcu]` |
| Config root | `/home/sovol/printer_data/config/` |
| API / UI | Moonraker `:7125`, Mainsail `:80` |

Dual-MCU layout and pin-bearing config live in our dump: [../spi-xi.md](../spi-xi.md). Local mirrors: [`instrument/gantry/`](../../instrument/gantry/).

## Expanding IO for lighting / aux

Klipper on the existing MCUs already supports PWM and digital outs without replacing stock MCU firmware with a one-off lighting binary:

- `[fan_generic]` / `[output_pin]` for lamp enable or LED-driver PWM
- EXP / unused fan pins (audit against live `printer.cfg` first)
- Steppers for grating or beam-rotation stages
- Optional **extra Klipper MCU** (e.g. Pico flashed with Klipper) for more GPIO, still commanded via Moonraker from the gateway

Community examples (SV08 pin names differ by board; verify before wiring):

- Forum: [Turn port PA6 on and off](https://forum.sovol3d.com/t/turn-port-pa6-on-and-off/8428) (`fan_generic` / `SET_FAN_SPEED`)
- Extra MCU pattern: attach a Pico as another `[mcu]` under Klipper (see community writeups such as [modkam SV08 additional controller](https://modkam.ru/2024/11/10/sovol-sv08-dopolnitelnyj-kontroller/))

Decision detail: [../lighting-control-options.md](../lighting-control-options.md).
