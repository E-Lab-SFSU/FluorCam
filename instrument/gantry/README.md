# Gantry

Sovol SV08 used as the FluorCam **motion stage** (not as a print workflow). Live Klipper/Moonraker config and macros sit on the gantry host **SPI-XI** (`sovol`); this tree is the local place for them under `config/`.

Terms: [docs/glossary.md](../../docs/glossary.md). Host dump: [docs/spi-xi.md](../../docs/spi-xi.md). Instrument layout: [../README.md](../README.md).

## Mirrored config

| File | Source on SPI-XI | Mirrored |
|------|------------------|----------|
| [config/printer.cfg](config/printer.cfg) | `/home/sovol/printer_data/config/printer.cfg` | 21 December 2026, read through Moonraker on the link |
| [config/Macro.cfg](config/Macro.cfg) | `/home/sovol/printer_data/config/Macro.cfg` | 21 December 2026 (Sovol macros: `PRINT_START`, homing helpers, `_IDLE_TIMEOUT`) |
| [config/mainsail.cfg](config/mainsail.cfg) | `/home/sovol/printer_data/config/mainsail.cfg` | 21 December 2026 (stock Mainsail client macros) |
| [config/timelapse.cfg](config/timelapse.cfg) | `/home/sovol/printer_data/config/timelapse.cfg` | 21 December 2026 (stock Moonraker-Timelapse macros) |
| [config/plr.cfg](config/plr.cfg) | `/home/sovol/printer_data/config/plr.cfg` | 21 December 2026 (power-loss recovery) |
| [config/get_ip.cfg](config/get_ip.cfg) | `/home/sovol/printer_data/config/get_ip.cfg` | 21 December 2026 (shell command behind `_GET_IP`) |
| [config/moonraker_obico_macros.cfg](config/moonraker_obico_macros.cfg) | `/home/sovol/printer_data/config/moonraker_obico_macros.cfg` | 21 December 2026 (Obico macros; no credentials in the file) |

The live files on SPI-XI are authoritative. These copies are for review and history, so re-mirror after editing on the gantry. They are `printer.cfg` and every file it includes, all read through Moonraker on the link. The shell commands call scripts in `/home/sovol/` on SPI-XI (`get_ip.sh`, `clear_plr.sh`, `factory_resets.sh`), which are not mirrored. Moonraker's own config (`moonraker.conf`, `moonraker-obico.cfg`) is not mirrored either: it can hold service credentials.

FluorCam changes from the stock SV08 config:

| Section | Change | Why |
|---------|--------|-----|
| `[extruder]` | `max_temp: 50` (was 305), `min_extrude_temp: 50` (was 150) | Nozzle heater lockout: the print head is detached on the bench but still wired. The pre-change file is on SPI-XI as `printer-2026-12-21-pre-lockout.cfg`. |
| `[extruder]` | `min_temp: -273.15` (was 5), 22 December 2026 | The nozzle heater and thermistor were removed. The open sensor input reads a noisy −60 to −90 °C, which shut Klipper down ("ADC out of range"); −100 still left it about a count from tripping. Absolute zero turns off the low-temperature check for the nozzle only. **Restore 5 if a thermistor is refitted.** A 100 kΩ resistor across the thermistor input (reads about 27 °C) would allow 5 again. The pre-change file is on SPI-XI as `printer-2026-12-22-pre-mintemp.cfg`. |
| `[output_pin excitation_led]` | New: `extra_mcu:PB0`, on/off, off at start and on shutdown | Switches the 24 V input of the BuckPuck driving one GFP excitation LED, from the toolhead board's FAN3 connector (unused by the stock config). `SET_PIN PIN=excitation_led VALUE=1` / `VALUE=0`. Wiring: [docs/lighting-excitation.md](../../docs/lighting-excitation.md). |

There is no Z stop yet: `stepper_z` homes on the removed print head's probe (`probe:z_virtual_endstop`). **Never home Z.** Focus moves use `focus-sweep` in [`../camera/`](../camera/).

X/Y can be homed (sensorless, at the X 355 / Y 364 stops), but only with exactly `G28 X Y`. A bare `G28` takes the last `[homing_override]` branch, which raises Z 5 mm and homes Z. Any `G28` also marks Z homed at 0 (`set_position_z: 0`), which is false, so release the motors with `M84` afterwards. On 21 December 2026, X homing skipped about 7 mm of steps against the stop and Y was clean. The stall threshold (`driver_sgthrs: 65` in `[tmc2209 stepper_x]`) may need tuning. `center-target` in [`../camera/`](../camera/) follows these rules.

