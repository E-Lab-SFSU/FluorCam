# Gantry

Sovol SV08 used as the FluorCam **motion stage** (not as a print workflow). Live Klipper/Moonraker config and macros sit on the gantry host **SPI-XI** (`sovol`); this tree is the local place for them under `config/`.

Terms: [docs/glossary.md](../../docs/glossary.md). Host dump: [docs/spi-xi.md](../../docs/spi-xi.md). Instrument layout: [../README.md](../README.md).

## Mirrored config

| File | Source on SPI-XI | Mirrored |
|------|------------------|----------|
| [config/printer.cfg](config/printer.cfg) | `/home/sovol/printer_data/config/printer.cfg` | 21 December 2026, read through Moonraker on the link |

The live file on SPI-XI is authoritative. This copy is for review and history, so re-mirror after editing on the gantry. `printer.cfg` includes `mainsail.cfg`, `timelapse.cfg`, `get_ip.cfg`, `plr.cfg`, `Macro.cfg` and `moonraker_obico_macros.cfg`, which are not mirrored yet.

FluorCam changes from the stock SV08 config:

| Section | Change | Why |
|---------|--------|-----|
| `[extruder]` | `max_temp: 50` (was 305), `min_extrude_temp: 50` (was 150) | Nozzle heater lockout: the print head is detached on the bench but still wired. The pre-change file is on SPI-XI as `printer-2026-12-21-pre-lockout.cfg`. |

There is no Z stop yet: `stepper_z` homes on the removed print head's probe (`probe:z_virtual_endstop`). **Never home Z.** Focus moves use `focus-sweep` in [`../camera/`](../camera/).

