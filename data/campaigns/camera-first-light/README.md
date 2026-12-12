# Campaign 2: camera-first-light

First-light frames from the gateway Player One Uranus-M PRO (mono). Live grabs on the gateway often land under `/tmp/` or `~/fluorcam-data/live/`; this tree is for **small published previews** only.

Wiki: [Campaign-Camera-First-Light](https://github.com/E-Lab-SFSU/FluorCam/wiki/Campaign-Camera-First-Light). Camera package: [`instrument/camera/`](../../../instrument/camera/).

## Published runs

```text
runs/<YYYY-MM-DD-HHMM>/
  manifest.json       # settings, mean/std, paths, checksums
  preview.png         # small derived preview; OK in git for this campaign
  NOTES.md            # optional short notes (exposure lesson, etc.)
```

Do **not** commit full-resolution raw bursts or large stacks here. Bulk imaging later uses [`../imaging/`](../imaging/) (`raw/` / `processed/` gitignored; metadata only).

## Capture then publish (gateway)

```bash
. ~/fluorcam-data/sdk/playerone/env.sh
~/fluorcam-data/live/camera-test/venv/bin/python -m fluorcam_camera grab-mean \
  --gain 0 --exposure-us 1000 --save /tmp/fluorcam-1ms.png
```

Copy a small preview into a new `runs/<stamp>/`, write `manifest.json` (exposure, gain, mean, std, camera id), then:

```bash
cd ~/src/FluorCam
git add data/campaigns/camera-first-light/runs/<stamp>
git commit -m "data: camera-first-light run <stamp>"
git push
```

Team review: `git pull`, then open the latest directory under `runs/`.
