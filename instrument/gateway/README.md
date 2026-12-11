# Gateway

Source that runs on the Raspberry Pi 5 **gateway** (`robocam`). It hosts the session that talks to the **gantry** over direct Ethernet and calls into [`../camera/`](../camera/) (USB).

Terms: [docs/glossary.md](../../docs/glossary.md). Stay-reachable runbook: [docs/pi-network.md](../../docs/pi-network.md). Instrument layout: [../README.md](../README.md).

## Health logging (Campaign 1)

Package under `src/health/`. Design: [docs/health-logging.md](../../docs/health-logging.md). Deploy: [docs/deploy-gateway.md](../../docs/deploy-gateway.md) / `scripts/deploy-gateway-health.sh`.

```bash
cd instrument/gateway
python3 -m pip install -e '.[dev,plot]'
pytest                 # unit tests (no Pi required)
python -m health validate    # on the Pi: check each sensor before deploy
python -m health sample
python -m health sync --prepare
python -m health dashboard   # stretch static HTML
```

Live spool: `~/fluorcam-data/live/health-logging/`. Team review of published runs: `git pull` → [`data/campaigns/health-logging/runs/`](../../data/campaigns/health-logging/runs/) (not Teams/OneDrive; not Connect-gated).
