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
| Small preview PNGs for imaging first-light runs | Yes |
| `raw/` and `processed/` image trees | **No** (gitignored) |
| Live collector spool on the gateway | **No** (`~/fluorcam-data/live/…`) |

Campaign 2 (imaging) may publish a **small** first-light preview PNG + manifest. Later bulk imaging under the same campaign keeps **metadata only** on GitHub; keep bulk images on instrument/lab storage and record paths (and optional checksums) in `manifest.json`.

## Campaigns

- [health-logging](campaigns/health-logging/) — Campaign 1 (small text + plot)
- [imaging](campaigns/imaging/) — Campaign 2 (first-light previews + later metadata-only bulk)
