# Campaign 2: imaging

Gateway camera work for FluorCam (Player One Uranus-M PRO). **First-light** is an early phase of this campaign, not a separate campaign id.

Wiki: [Campaign-Imaging](https://github.com/E-Lab-SFSU/FluorCam/wiki/Campaign-Imaging). Camera package: [`instrument/camera/`](../../../instrument/camera/).

## Phases

| Phase | Scope | Git policy |
|-------|--------|------------|
| First-light | SDK + non-saturated `grab-mean`; small preview for team review | `manifest.json` + small `preview.png` OK in git |
| Later science / bulk | Full frames, stacks, processed products | **Metadata only** in git; `raw/` / `processed/` gitignored |

## Published runs

```text
runs/<YYYY-MM-DD-HHMM>/
  manifest.json       # always published (settings, paths, checksums)
  preview.png         # optional small first-light preview; OK in git
  NOTES.md            # optional short notes
  raw/                # gitignored — bulk frames stay off GitHub
  processed/          # gitignored — derived stacks stay off GitHub
```

Runs so far:

| Run | Kind | Result |
|-----|------|--------|
| [2026-12-22-0044](runs/2026-12-22-0044/) | Focus-score noise test: dimming series at fixed focus, RAW8 and RAW16 | Old score +73% as light fell 7×; corrected score +3% at 5× ([notes](runs/2026-12-22-0044/NOTES.md)) |
| [2026-12-22-0049](runs/2026-12-22-0049/) | Z focus sweep on the Siemens star, ambient light | Best focus about 122 mm above the session start ([notes](runs/2026-12-22-0049/NOTES.md)) |
| [2026-12-22-0131](runs/2026-12-22-0131/) | X/Y centring on the star and `G28 X Y` homing return (prototype scripts) | Star at X 220.975, Y 319.855; 2 mm calibration short; X lost about 7 mm at 40000 mm/s² ([notes](runs/2026-12-22-0131/NOTES.md)) |
| [2026-12-22-0258](runs/2026-12-22-0258/) | Calibration card: two X/Y mosaics and a homed edge seek | Card 63.29 × 63.27 mm; edges in absolute XY; 87.1 / 87.3 px/mm ([notes](runs/2026-12-22-0258/NOTES.md)) |
| [2026-12-22-2230](runs/2026-12-22-2230/) | FA 12 mm lens trial (Z sweeps, ring and hand-held frames), then refocus of the original lens | FA 12 mm never focused (iris closed, then lens-to-sensor spacing too long / too short); original lens back in focus 0.5 mm above the session start ([notes](runs/2026-12-22-2230/NOTES.md)) |

Bulk media stays on instrument/lab storage; record its location in `manifest.json` (`git_policy: "metadata_only"` when applicable). Do not use Teams or OneDrive for dataflow.

See [data/README.md](../../README.md) for the shared tracking policy.

## First-light capture then publish (gateway)

```bash
. ~/fluorcam-data/sdk/playerone/env.sh
~/fluorcam-data/live/camera-test/venv/bin/python -m fluorcam_camera grab-mean \
  --gain 0 --exposure-us 1000 --save /tmp/fluorcam-1ms.png
```

Copy a small preview into a new `runs/<stamp>/`, write `manifest.json` (exposure, gain, mean, std, camera id), then:

```bash
cd ~/src/FluorCam
git add data/campaigns/imaging/runs/<stamp>
git commit -m "data: imaging run <stamp>"
git push
```

Team review: `git pull`, then open the latest directory under `runs/`.
