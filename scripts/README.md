Operator scripts run from the laptop or the Pi. They cover setup and capture follow-up, such as the Player One SDK installer and raw-burst reconstruction.

`pi-wifi-watchdog/` holds systemd templates for the gateway Pi Wi-Fi keepalive. On the router LAN, `scp -r scripts/pi-wifi-watchdog robocam@PI_ETH_IP:~/` then install on the Pi; full bringup steps are in [docs/pi-network.md](../docs/pi-network.md).

`pi-gateway-harden.sh` runs on the Pi: eth0 managed + DHCP, stay-awake (mask sleep, logind IdleAction, linger), Wi-Fi powersave off, and installs the watchdog timer. Copy it with `pi-wifi-watchdog/`, then `WD_SRC=$HOME/pi-wifi-watchdog bash pi-gateway-harden.sh`.
