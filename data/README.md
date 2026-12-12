# Published campaign data

Structured run artifacts for FluorCam campaigns. **Microsoft Teams is for coordination only** — never put instrument data in Teams or OneDrive.

## Layout

```text
data/
  campaigns/
    <campaign-id>/
      README.md
      runs/
        <run-id>/
          manifest.json     # always published
          …                 # campaign-specific files
```

## Git tracking policy

| Artifact class | In git? |
|----------------|---------|
| Manifests / metadata | Yes |
| Small text telemetry (JSONL, CSV, SUMMARY.md) | Yes |
| Small derived plots for health-logging | Yes |
| Small preview PNGs for camera-first-light | Yes |
| `raw/` and `processed/` image trees | **No** (gitignored) |
| Live collector spool on the gateway | **No** (`~/fluorcam-data/live/…`) |

Campaign 2 (first-light) may publish a **small** preview PNG + manifest. Later imaging campaigns use the same run folder shape but publish **metadata only** to GitHub; keep bulk images on instrument/lab storage and record paths (and optional checksums) in `manifest.json`.

## Campaigns

- [health-logging](campaigns/health-logging/) — Campaign 1 (small text + plot)
- [camera-first-light](campaigns/camera-first-light/) — Campaign 2 (small preview + manifest)
- [imaging](campaigns/imaging/) — stub for later bulk imaging (metadata only)