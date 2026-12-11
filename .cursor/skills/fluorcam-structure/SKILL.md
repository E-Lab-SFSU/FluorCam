---
name: fluorcam-structure
description: >-
  Defines FluorCam repository layout, wiki vs code-doc split, and where new
  source or docs belong. Use when adding folders or files, placing camera,
  gantry, gateway, CAD, lighting, or scripts work, deciding wiki vs docs/,
  or asking about project structure.
---

# FluorCam structure

## Instructions

1. Read [docs/glossary.md](../../../docs/glossary.md) before inventing new component names.
2. Put instrument implementation under [`instrument/`](../../../instrument/):
   - `instrument/camera/` — gateway-side camera control (`src/` for code)
   - `instrument/gantry/` — motion-stage configs/macros mirrored from SPI-XI (`config/`)
   - `instrument/gateway/` — Pi 5 session code that talks to gantry + camera (+ lighting commands)
   - `instrument/cad/` — mechanical models (mounts, optics, lighting)
3. Keep these at repo root (not under `instrument/`):
   - `scripts/` — operator scripts (Pi harden, Wi-Fi watchdog, installers, deploy)
   - `docs/` — deep technical / operator docs only
   - `data/` — published campaign run artifacts (see [data/README.md](../../../data/README.md))
4. Under `docs/`:
   - `docs/vendors/` — curated vendor indexes (official links + key facts; no large PDF binaries)
   - `docs/lighting-control-options.md` — lighting actuation options until a `lighting/` source tree exists under `instrument/`
   - Keep dumps like `spi-xi.md` / `pi-network.md` as operator references
5. Keep collaboration / project management on the [wiki](https://github.com/E-Lab-SFSU/FluorCam/wiki): people, goals, bringup status, meeting minutes, how-we-work. Do not add meeting notes or sprint backlogs under `docs/`.
6. Never commit secrets, passwords, keys, jump-host personal notes, or a tracked `local/` tree. `.gitignore` already ignores `/local/`.
7. Under `data/campaigns/<id>/runs/`: commit manifests and small text; **never** commit `raw/` or `processed/` image trees. Live gateway spool stays under `~/fluorcam-data/live/` (not in git). Do not use Teams/OneDrive for dataflow.
8. Prefer extending an existing README under a component over creating a parallel docs tree for the same topic.
9. Link new technical pages from [docs/process.md](../../../docs/process.md) when they are primary entry points.

## Examples

- New Moonraker macro mirror → `instrument/gantry/config/`, not `docs/`.
- New Pi stay-reachable procedure → `docs/pi-network.md` or `scripts/`, not the wiki.
- New vendor manual capture → `docs/vendors/<device>.md` with links, not committed PDFs.
- New meeting minutes → wiki `Meeting-Notes-YYYY-MM-DD.md`, not `docs/meetings/`.
- Health run publish → `data/campaigns/health-logging/runs/<stamp>/`, not Teams and not `docs/`.
- New gateway health code → `instrument/gateway/src/health/`, not a top-level `gateway/`.
