# Scripts

Operator scripts run from the laptop or the Pi. They cover setup and capture follow-up, such as the Player One SDK installer and raw-burst reconstruction.

## Player One Camera SDK

`install-playerone-sdk.sh` — unpack the vendor Linux Camera SDK zip/dir onto the gateway, install `libPlayerOneCamera.so` under `~/fluorcam-data/sdk/playerone/`, write `env.sh`, and install udev rules for USB `a0a0`. There is no stable direct download URL; get the archive from [Player One software](https://player-one-astronomy.com/service/software/) first.

```bash
cd ~/src/FluorCam
bash scripts/install-playerone-sdk.sh ~/Downloads/PlayerOne_Camera_SDK_Linux_*.zip
. ~/fluorcam-data/sdk/playerone/env.sh
```

Optional: `SYSTEM=1` also copies the `.so` into `/usr/local/lib`. Details: [instrument/camera/README.md](../instrument/camera/README.md), [docs/vendors/player-one-uranus-m-pro.md](../docs/vendors/player-one-uranus-m-pro.md).

## Gateway health deploy (Campaign 1)

`deploy-gateway-health.sh` — on the gateway (lab LAN SSH or Raspberry Pi Connect): `git pull`, install `instrument/gateway` health package into `~/fluorcam-data/live/health-logging/venv`, **run `python -m health validate`**, then enable the user systemd timer. Validation failure aborts deploy (`SKIP_VALIDATE=1` to bypass). Full procedure: [docs/deploy-gateway.md](../docs/deploy-gateway.md).

```bash
cd ~/src/FluorCam   # or your clone path
bash scripts/deploy-gateway-health.sh
```

Publish a run into git (not Teams): `python -m health sync --prepare` then commit `data/campaigns/health-logging/runs/<stamp>/`.

## Wi-Fi watchdog / harden

`pi-wifi-watchdog/` holds systemd templates for the gateway Pi Wi-Fi keepalive. On the router LAN, `scp -r scripts/pi-wifi-watchdog robocam@PI_ETH_IP:~/` then install on the Pi; full bringup steps are in [docs/pi-network.md](../docs/pi-network.md). Prefer deploying app software from a git clone via [deploy-gateway.md](../docs/deploy-gateway.md).

When `~/fluorcam-data/live/health-logging/` exists (or `HEALTH_EMIT=1`), the watchdog appends JSONL `wifi_reconnect` events on successful reconnect.

`pi-gateway-harden.sh` runs on the Pi: eth0 managed + DHCP, stay-awake (mask sleep, logind IdleAction, linger), Wi-Fi powersave off, and installs the watchdog timer. Copy it with `pi-wifi-watchdog/`, then `WD_SRC=$HOME/pi-wifi-watchdog bash pi-gateway-harden.sh`.
