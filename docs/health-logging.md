# Instrument health logging

Collector design for Campaign 1. Collaboration status lives on the wiki ([Campaign-Health-Logging](https://github.com/E-Lab-SFSU/FluorCam/wiki/Campaign-Health-Logging)). Deploy: [deploy-gateway.md](deploy-gateway.md). Published data layout: [data/README.md](../data/README.md).

Terms: [glossary.md](glossary.md). Gateway stay-reachable: [pi-network.md](pi-network.md). Gantry host: [spi-xi.md](spi-xi.md).

Microsoft Teams is for **project coordination only** — never for health or instrument dataflow.

## Live spool (gateway)

Append-only **JSONL** on the gateway (default `~/fluorcam-data/live/health-logging/health.jsonl`). One JSON object per line. Not committed continuously.

### Record kinds

**`sample`** — periodic telemetry:

```json
{"kind":"sample","ts":"2026-12-11T21:00:00+00:00","source":"gateway","metric":"soc_temp_c","value":52.3,"unit":"C","tags":{}}
```

**`event`** — discrete health events:

```json
{"kind":"event","ts":"2026-12-11T21:00:00+00:00","source":"network","event_kind":"wifi_reconnect","severity":"warning","detail":{"target":"10.0.0.1","connection":"CampusWiFi"}}
```

Field `event_kind` is used in code (avoids clashing with record `kind`).

## Sources

| Source id | How | Notes |
|-----------|-----|-------|
| `gateway` | `vcgencmd measure_temp`, `get_throttled`, `/sys/class/thermal` | Always attempted on Pi |
| `moonraker` | `GET http://192.168.50.1:7125/printer/objects/query?extruder&heater_bed` | Also `printer/info` for state |
| `spi_xi_host` | SSH `sovol@192.168.50.1` thermal zone read (optional) | Graceful skip if SSH/key unavailable |
| `network` | ICMP/TCP to gantry; campus ping from env | Watchdog can append JSONL events |
| `camera` | `lsusb` presence; SDK temp behind flag | Graceful skip without SDK |

Unavailable sensors emit `event` with `event_kind=sensor_unavailable` (or are omitted when disabled).

## Moonraker examples

From the gateway:

```bash
curl -sS 'http://192.168.50.1:7125/printer/objects/query?extruder&heater_bed'
curl -sS 'http://192.168.50.1:7125/printer/info'
```

Expect `result.status.extruder.temperature` and `result.status.heater_bed.temperature` when heaters exist in `printer.cfg`.

## Package layout

```
instrument/gateway/
  pyproject.toml
  src/health/          # collector, probes, plot, sync, dashboard, validate
  systemd/             # fluorcam-health.service / .timer / env example
  tests/               # pytest (fixtures + @pytest.mark.live)
data/
  campaigns/health-logging/runs/   # published run bundles (git)
```

Run on a laptop (unit tests):

```bash
cd instrument/gateway && python -m pip install -e '.[dev]' && pytest
```

Live bench (on gateway, optional):

```bash
pytest -m live
```

CLI (after install):

```bash
python -m health validate        # pre-deploy: check each sensor on the Pi (no JSONL write)
python -m health sample          # one sample cycle → live JSONL
python -m health collect-once    # alias
python -m health plot --input ~/fluorcam-data/live/health-logging/health.jsonl --output plot.png
python -m health sync --prepare  # → data/campaigns/health-logging/runs/<stamp>/
python -m health dashboard       # stretch: write static HTML next to live spool
```

Run **`validate` on the gateway before deploy**. Required checks: boot_id, gateway SoC temp, gantry link, Moonraker heaters. See [deploy-gateway.md](deploy-gateway.md).

## Git publish

Prepare from a FluorCam checkout (`FLUORCAM_REPO_ROOT` or cwd/package discovery):

```text
data/campaigns/health-logging/runs/YYYY-MM-DD-HHMM/
  manifest.json
  health.jsonl
  SUMMARY.md
  plot.png
  PUBLISH.md
```

Then:

```bash
git add data/campaigns/health-logging/runs/<stamp>
git commit -m "data: health-logging run <stamp>"
git push
```

Team review: `git pull`. Campaign 2 imaging uses the same `data/campaigns/<id>/runs/` shape ([data/campaigns/imaging/](../data/campaigns/imaging/)): small first-light previews may be in git; later bulk publishes **metadata only** (`raw/` / `processed/` gitignored) — see [data/README.md](../data/README.md).

## Wi-Fi watchdog events

When `HEALTH_JSONL` is set (or default live spool dir exists), [wifi-watchdog.sh](../scripts/pi-wifi-watchdog/wifi-watchdog.sh) appends a JSONL `wifi_reconnect` event on successful reconnect.
