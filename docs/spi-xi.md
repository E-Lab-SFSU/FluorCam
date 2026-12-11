# SPI-XI

Sovol SV08. The motion, MCU, config, and macro figures below are a read of the live host on 8 December 2026. They describe that config. The nozzle and its Z switch are no longer on the toolhead. These notes are not a procedure for changing the printer.

```mermaid
flowchart LR
  laptop["Laptop"]
  connect["Raspberry Pi Connect"]
  piwlan["Pi5 Wi-Fi wlan0"]
  pieth["Pi eth default config"]
  host["SV08 eth0 192.168.50.1"]
  camera["Player One Uranus-M PRO"]
  mcu["stm32f103xe main"]
  tool["stm32f103xe toolhead"]
  laptop -->|"outbound"| connect
  piwlan -->|"outbound"| connect
  piwlan --> pieth
  pieth -->|"crossover"| host
  piwlan --> camera
  host --> mcu
  host --> tool
```


## Identity

Host name **SPI-XI**. Sovol SV08. Image **SPI-XI 2.3.3 Bullseye** (Debian 11), aarch64, about 1 GB RAM, Python 3.9.2. Login user `sovol`. The password is the published factory default and is not stored in this repo. That login is used from the Pi.

## Link

The gateway is a Raspberry Pi 5. Prefer onboard Wi-Fi (`wlan0`) for campus uplink; USB Wi-Fi is fallback only. Remote shell through Raspberry Pi Connect is working. This laptop often cannot ping the campus Wi-Fi address.

The crossover is in use. The printer’s confirmed default address is `192.168.50.1/24` on `eth0`, MAC `0a:c3:f2:0e:4c:90`, link-local `fe80::68da:74ea:6336:d7f3`. That address is configured on the printer. During the laptop crossover test this machine was set to `192.168.50.2/24`, and Moonraker and the web UI answered at `192.168.50.1`. The Pi’s Ethernet facing the printer was left on the Raspberry Pi default, which is a DHCP client. A DHCP server on the laptop addresses that Pi link. It does not assign the printer address. The Pi also hosts the camera (Player One Uranus-M PRO on USB; see [camera/README.md](../camera/README.md)).

## Hardware

The nozzle is off, and the Z-axis limit switch left with it. A replacement switch is the hard stop that keeps the camera off the wells and sets Z.

The imaging camera on the gateway is a **Player One Uranus-M PRO** (`lsusb` ID `a0a0:5855`, Bus 002 Device 002 as of 11 December 2026). Detail and re-check commands are in [camera/README.md](../camera/README.md).

The camera mount is sound. The round camera interface overconstrains it. The next look is the camera’s existing flats, which lie in the camera plane. That simplifies the camera mount and requires a longer filter mount and an extended flange face. A three-point constraint stays a later option.

The 8 December session identified the lighting parts on hand: assorted LEDs, deep-red LEDs, and LED driver power supplies.

## Access

To keep Wi-Fi and Raspberry Pi Connect reachable after idle or logout, follow [pi-network.md](pi-network.md) (powersave off, systemd keepalive, Connect linger; prefer `wlan0`).

This laptop opens the Pi at https://connect.raspberrypi.com with the Raspberry Pi ID used on the Pi keyboard.

1. Sign in and open **Devices**.
2. Choose **Connect via**, then **Remote shell**. A Connect Lite device has a single **Connect** button, which opens the shell.
3. The shell user is `robocam`.

If the Pi is missing from **Devices**, the client is on but not linked. At the Pi keyboard, as `robocam`, run `rpi-connect status`. If it is not signed in, run `rpi-connect signin` and open the `https://connect.raspberrypi.com/verify/...` URL it prints.

From that shell, the printer is open only on the Pi. SSH is port 22. The web UI is nginx on port 80 (Mainsail). Moonraker listens on `0.0.0.0:7125`, API 1.4.0, and trusts `192.168.0.0/16`.

- `ssh sovol@192.168.50.1`
- http://192.168.50.1/
- http://192.168.50.1:7125

## Software

Moonraker `v0.8.0-209-g4235789-dirty`. Klipper `v0.12.0-0-g02eeceb-dirty`. Klippy was connected and ready when this was read.

## Services

| Service | State |
|---|---|
| klipper | running |
| moonraker | running |
| KlipperScreen | running |
| moonraker-obico | running |
| crowsnest | failed |
| klipper-mcu | inactive |

`crowsnest` is failed, so the camera stack is not up.

## Motion

From `printer.cfg`: CoreXY. Travel is X 355 mm, Y 364 mm, Z 347 mm, with Z `position_min` -5. Limits are 700 mm/s and accel 40000; Z is 20 mm/s and accel 500. Four Z steppers, `stepper_z` through `stepper_z3`, and `[quad_gantry_level]`. Nozzle 0.4 mm. Extruder `rotation_distance` 6.5. Hotend max 305 C. Bed max 105 C.

The inductive probe offsets are X -17, Y 10. An ADXL345 is present. The bed mesh is 9x9 from `10,10` to `333,340`, bicubic.

## MCUs

Both boards are `stm32f103xe` on USB.

- Main `[mcu]`: `/dev/serial/by-id/usb-Klipper_stm32f103xe_34FFD5053233513612671543-if00`
- Toolhead `[mcu extra_mcu]`: `/dev/serial/by-id/usb-Klipper_stm32f103xe_60793BC11051301130303835-if00`

## Config files

All of these live in `/home/sovol/printer_data/config/`. `printer.cfg` includes `mainsail.cfg`, `timelapse.cfg`, `get_ip.cfg`, `plr.cfg`, `Macro.cfg`, and `moonraker_obico_macros.cfg`.

| File | Role |
|---|---|
| printer.cfg | Kinematics, MCUs, heaters, fans, mesh, quad gantry |
| printer-backup.cfg | Backup copy of printer.cfg |
| mainsail.cfg | Mainsail client config |
| timelapse.cfg | Timelapse macros |
| get_ip.cfg | `_GET_IP` shell macro |
| plr.cfg | Power-loss resume (`RESUME_INTERRUPTED`, `PRINT_START`, `PRINT_END`) |
| Macro.cfg | Print and filament macros |
| moonraker_obico_macros.cfg | Obico macros |
| moonraker.conf | Moonraker server, port 7125, trusted clients |
| moonraker.conf.backup | Backup of moonraker.conf |
| .moonraker.conf.bkp | Earlier Moonraker backup |
| moonraker-obico.cfg | Obico agent settings; left on the printer |
| moonraker-obico-update.cfg | Obico update-manager entry |
| crowsnest.conf | Webcam stack config; the service is failed |
| crowsnest.conf.2024-06-04-0631 | Dated copy of the webcam config |
| KlipperScreen.conf | Screen layout; the saved body is the generated header |
| saved_variables.cfg | `save_variables` state |
| shell_command.cfg | `HELLO_WORLD` shell-command example |

## Macros

Defined in `Macro.cfg` unless noted:

- `START_PRINT`, `END_PRINT`, `CANCEL_PRINT`
- `PAUSE`, `RESUME`
- `QUAD_GANTRY_LEVEL`, `BED_MESH_CALIBRATE`, `PROBE_CALIBRATE`
- `LOAD_FILAMENT`, `UNLOAD_FILAMENT`, `M600`
- `CLEAN_NOZZLE`

Power-loss resume lives in `plr.cfg` as `RESUME_INTERRUPTED`.

## Saved variables

`saved_variables.cfg` at the time of the read: `was_interrupted` was false, `power_resume_z` was 5.0. `last_file` and `filepath` were empty. Input-shaper frequencies `x_freq` and `y_freq` were 0.
