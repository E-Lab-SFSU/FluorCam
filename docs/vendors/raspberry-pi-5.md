# Raspberry Pi 5 (gateway)

## Role on FluorCam

The Pi 5 is the **gateway** and **experiment orchestrator**: remote access, camera USB, gantry over direct Ethernet (Moonraker), and (eventually) lighting commands. Login user `robocam`.

## Official documentation

| Resource | URL |
|----------|-----|
| Raspberry Pi 5 product | https://www.raspberrypi.com/products/raspberry-pi-5/ |
| Hardware documentation | https://www.raspberrypi.com/documentation/computers/raspberry-pi.html |
| Raspberry Pi OS | https://www.raspberrypi.com/documentation/computers/os.html |
| Raspberry Pi Connect | https://www.raspberrypi.com/documentation/services/connect.html |
| Connect remote shell | https://connect.raspberrypi.com |

## Key facts for this instrument

| Item | Value |
|------|--------|
| Host role | Gateway (`robocam`) |
| Campus uplink | Prefer `wlan0`; USB Wi-Fi fallback |
| Gantry link | Direct Ethernet `eth0` → SPI-XI `192.168.50.1` |
| Camera | USB (Player One Uranus-M PRO) |
| Remote shell | Raspberry Pi Connect |

## How we use it

- Stay-reachable runbook: [../pi-network.md](../pi-network.md)
- Gateway source tree: [`instrument/gateway/`](../../instrument/gateway/)
- Operator scripts: [`scripts/`](../../scripts/)
- Topology / terms: [../glossary.md](../glossary.md)
