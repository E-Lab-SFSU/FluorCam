# Campaign: health-logging

Instrument health telemetry (temps, uptime/reset events, network). Live spool on the gateway is `~/fluorcam-data/live/health-logging/` (not committed).

## Published runs

```text
runs/<YYYY-MM-DD-HHMM>/
  manifest.json
  health.jsonl
  SUMMARY.md
  plot.png          # small derived plot; tracked for this campaign
```

Prepare a run from a FluorCam checkout (on gateway or after copying JSONL):

```bash
python -m health sync --prepare
git add data/campaigns/health-logging/runs/<stamp>
git commit -m "data: health-logging run <stamp>"
git push
```

Team review: `git pull`, then open the latest directory under `runs/`.

Collector code: [`instrument/gateway/src/health/`](../../../instrument/gateway/src/health/). Design: [docs/health-logging.md](../../../docs/health-logging.md). Wiki: [Campaign-Health-Logging](https://github.com/E-Lab-SFSU/FluorCam/wiki/Campaign-Health-Logging).
