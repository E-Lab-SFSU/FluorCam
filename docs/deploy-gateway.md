# Deploy software to the gateway

Repeatable install for gateway apps (Campaign 1 health collector first). Source of truth is git: [E-Lab-SFSU/FluorCam](https://github.com/E-Lab-SFSU/FluorCam). Do not store Wi-Fi passwords, tokens, or keys in the repo.

Stay-reachable bringup (harden + Wi-Fi watchdog) remains in [pi-network.md](pi-network.md). Health design: [health-logging.md](health-logging.md). Published runs: [data/campaigns/health-logging/](../data/campaigns/health-logging/).

## Who can deploy

| Path | Who | When |
|------|-----|------|
| Lab router LAN SSH | Any member with SSH to `robocam@PI_ETH_IP` | Preferred when in lab |
| Raspberry Pi Connect remote shell | Member signed into Connect on the device | Remote; today often one holder |
| SSH over Tailscale | Any member on the team Tailscale network with a key on the gateway | Remote; see [pi-network.md](pi-network.md#remote-access-for-the-team-tailscale) |

Team **review** of health data does not require deploy access — `git pull` and open `data/campaigns/health-logging/runs/<stamp>/` (wiki [Campaign-Health-Logging](https://github.com/E-Lab-SFSU/FluorCam/wiki/Campaign-Health-Logging)). Microsoft Teams is coordination only, not a data path.

## One-time clone

On the gateway as `robocam`:

```bash
mkdir -p ~/src
cd ~/src
git clone https://github.com/E-Lab-SFSU/FluorCam.git
```

Use SSH remote if the Pi has deploy keys configured; otherwise HTTPS. For publishing runs from the gateway, operators may share a git credential/key on the device (no secrets in this repo) so a teammate can `git push` after `health sync --prepare` or Campaign 2 imaging preview commits.

## Validate sensors before deploy

On the gateway, confirm each sensor before enabling the collector timer:

```bash
cd ~/src/FluorCam
python3 -m venv ~/fluorcam-data/live/health-logging/venv   # once
~/fluorcam-data/live/health-logging/venv/bin/pip install -e 'instrument/gateway[dev]'
~/fluorcam-data/live/health-logging/venv/bin/python -m health validate
# optional: require USB camera present
# …/python -m health validate --require-camera
```

| Check | Required for deploy? |
|-------|----------------------|
| `boot_id` | Yes |
| `gateway_temp` (SoC) | Yes |
| `gantry_link` (ping/TCP to `192.168.50.1`) | Yes |
| `moonraker_heaters` (extruder / bed) | Yes |
| `camera_usb` | Warning only (use `--require-camera` to fail) |
| `spi_xi_host` | Only if `FLUORCAM_ENABLE_SPI_XI_HOST=1` |
| `campus_ping` | Optional if `FLUORCAM_CAMPUS_PING` set |

`deploy-gateway-health.sh` runs this validation automatically and **aborts on failure**. Bypass only intentionally: `SKIP_VALIDATE=1 bash scripts/deploy-gateway-health.sh`.

## Install / update health collector

```bash
cd ~/src/FluorCam
bash scripts/deploy-gateway-health.sh
```

The script:

1. `git pull --ff-only` (fails if the tree is dirty — fix or stash first)
2. Installs the `health` package into a user venv (`~/fluorcam-data/live/health-logging/venv`)
3. Writes `~/fluorcam-data/live/health-logging/health.env` from the example if missing
4. Runs `python -m health validate` (unless `SKIP_VALIDATE=1`)
5. Installs systemd user units, enables the timer, runs one sample

Verify:

```bash
systemctl --user status fluorcam-health.timer fluorcam-health.service --no-pager
ls -la ~/fluorcam-data/live/health-logging/
python3 -c "import json; print(open('$HOME/fluorcam-data/live/health-logging/health.jsonl').readline())" 2>/dev/null || true
journalctl --user -u fluorcam-health.service -n 30 --no-pager
```

Publish a run (after collection):

```bash
cd ~/src/FluorCam
bash scripts/publish-gateway-health.sh
```

The script pulls, runs `health sync --since-last` (only records newer than the newest published run, so runs do not repeat data), commits the run and pushes. It does nothing if there is nothing new, and it pushes any run left unpushed by an earlier network drop. It needs `git config user.name` / `user.email` and the git credential already on the gateway.

### Auto-publish (daily timer)

Publishing then needs no remote shell. The gateway pushes outbound, so it works when only one member can reach the device through Raspberry Pi Connect.

```bash
cd ~/src/FluorCam
AUTO_PUBLISH=1 bash scripts/deploy-gateway-health.sh
systemctl --user list-timers fluorcam-health-publish.timer
journalctl --user -u fluorcam-health-publish.service -n 30 --no-pager
```

The timer runs daily at about 06:00 (gateway local time) and catches up after downtime. Disable: `systemctl --user disable --now fluorcam-health-publish.timer`.

Runs published before auto-publish (`2026-12-12-0014`, `2026-12-16-0014`, `2026-12-16-0031`) are full copies of the spool. Auto-published runs are incremental: `manifest.json` carries `since_ts`, the last record time of the run before.

## Entry: lab router LAN

1. Laptop + gateway on the small router LAN (see [pi-network.md](pi-network.md)).
2. `ssh robocam@PI_ETH_IP`
3. Run the clone (once) and `deploy-gateway-health.sh` as above.

## Entry: Raspberry Pi Connect

1. https://connect.raspberrypi.com → Devices → Connect via → Remote shell (`robocam`).
2. Same clone/deploy commands as above.

## Gantry-side changes

Rare for this campaign. From the gateway only: `ssh sovol@192.168.50.1`. Do not deploy gateway Python packages onto SPI-XI.

## Rollback

```bash
cd ~/src/FluorCam
git log -5 --oneline
git checkout <prior-sha>
bash scripts/deploy-gateway-health.sh
```
