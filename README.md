# FluorCam

A version of [StentorCam](https://github.com/E-Lab-SFSU/StentorCam) that makes use of fluorescent lighting. Part of the [E-Lab-SFSU](https://github.com/E-Lab-SFSU) open research lab at SFSU.

Source and deep operator docs for the Sovol SV08 gantry and the Raspberry Pi 5 that commands motion and processes the camera. Collaboration pages (goals, bringup status, meeting minutes) live on the [project wiki](https://github.com/E-Lab-SFSU/FluorCam/wiki).

- Device reference (printer host **SPI-XI**): [docs/spi-xi.md](docs/spi-xi.md)
- Gateway stay-reachable runbook: [docs/pi-network.md](docs/pi-network.md)
- How this repo relates to the wiki: [docs/process.md](docs/process.md)
- Operator session report (8 Dec): [docs/meetings/meeting-status.md](docs/meetings/meeting-status.md)

## Remote access

Remote shell to the Pi 5 is working at https://connect.raspberrypi.com. Sign in with the Raspberry Pi ID used on the Pi keyboard. Choose **Devices**, then **Connect via**, then **Remote shell**. The shell user is `robocam`.

The Pi’s campus uplink prefers onboard Wi-Fi (`wlan0`); USB Wi-Fi is fallback. This laptop often cannot ping the campus address. The Pi reaches the gantry and the camera. The printer’s confirmed default address is `192.168.50.1/24`. On the crossover the Pi stays on its default Ethernet configuration, which is a DHCP client. A DHCP server on the laptop addresses that Pi link. It does not assign the printer address. Only the Pi opens the printer. Keep the gateway reachable with the CLI runbook in [docs/pi-network.md](docs/pi-network.md) (router-LAN Ethernet transfer and Wi-Fi bringup included).

From the Pi:

- `ssh sovol@192.168.50.1`
- http://192.168.50.1/
- http://192.168.50.1:7125
