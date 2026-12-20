# FluorCam


FluorCam v2: a fluorescence-imaging adaptation of [StentorCam](https://github.com/E-Lab-SFSU/StentorCam) for imaging GFP-tagged *Drosophila* eggs, using targeted excitation and a high-sensitivity astronomy camera to capture GFP emission. Part of the [E-Lab-SFSU](https://github.com/E-Lab-SFSU) open research lab at SFSU.

Source and deep operator docs for the Sovol SV08 **gantry** (motion stage) and the Raspberry Pi 5 **gateway** that commands motion and processes the camera. Instrument trees live under [`instrument/`](instrument/). Collaboration pages (goals, bringup status, meeting minutes) live on the [project wiki](https://github.com/E-Lab-SFSU/FluorCam/wiki).

- Instrument layout: [instrument/README.md](instrument/README.md) (`gateway/`, `camera/`, `gantry/`, `cad/`)
- Terminology: [docs/glossary.md](docs/glossary.md)
- Gantry host dump (**SPI-XI**): [docs/spi-xi.md](docs/spi-xi.md)
- Gateway stay-reachable runbook: [docs/pi-network.md](docs/pi-network.md)
- Health logging (Campaign 1): [docs/health-logging.md](docs/health-logging.md) · deploy: [docs/deploy-gateway.md](docs/deploy-gateway.md)
- Published campaign data: [data/](data/) — Campaign 1 `health-logging/`, Campaign 2 `imaging/`
- Docs map (code repo vs wiki): [docs/process.md](docs/process.md)
- Wiki: [Campaign-Health-Logging](https://github.com/E-Lab-SFSU/FluorCam/wiki/Campaign-Health-Logging) (C1) · [Campaign-Imaging](https://github.com/E-Lab-SFSU/FluorCam/wiki/Campaign-Imaging) (C2)

## Remote access

Remote shell to the gateway Pi 5 is working at https://connect.raspberrypi.com. Sign in with the Raspberry Pi ID used on the Pi keyboard. Choose **Devices**, then **Connect via**, then **Remote shell**. The shell user is `robocam`.

The gateway’s campus uplink prefers onboard Wi-Fi (`wlan0`); USB Wi-Fi is fallback. This laptop often cannot ping the campus address. The gateway reaches the gantry over **direct Ethernet** and the camera over **USB**. The gantry’s confirmed address on that link is `192.168.50.1/24` (host **SPI-XI**). On the link the gateway stays on its default Ethernet configuration, a DHCP client. A DHCP server on the laptop can address that Pi link for bringup tests; it does not assign the gantry address. Only the gateway opens the gantry. Keep the gateway reachable with the CLI runbook in [docs/pi-network.md](docs/pi-network.md) (router-LAN Ethernet transfer and Wi-Fi bringup included).

From the gateway:

- `ssh sovol@192.168.50.1`
- http://192.168.50.1/
- http://192.168.50.1:7125
