# How this project works

This repository holds **source** and **deep technical / operator docs**. The [GitHub wiki](https://github.com/E-Lab-SFSU/FluorCam/wiki) is the collaboration source of truth for people, goals, bringup status, and meeting minutes. Do not fork those pages into a second history here.

| Lives here (code repo) | Lives on the wiki |
|------------------------|-------------------|
| Source under `cad/`, `camera/`, `gantry/`, `gateway/`, `scripts/` | [Home](https://github.com/E-Lab-SFSU/FluorCam/wiki), contacts, roles |
| Device reference ([spi-xi.md](spi-xi.md)), network runbook ([pi-network.md](pi-network.md)) | [Project Goals](https://github.com/E-Lab-SFSU/FluorCam/wiki/Project-Goals), [Bringup](https://github.com/E-Lab-SFSU/FluorCam/wiki/Bringup), [Timeline](https://github.com/E-Lab-SFSU/FluorCam/wiki/Timeline) |
| Operator-dense session reports under [meetings/](meetings/) | Dated meeting minutes and [How We Work](https://github.com/E-Lab-SFSU/FluorCam/wiki/How-We-Work) |

Issues and Projects track open loops. They do not replace the notes.

Passwords and keys are never stored in this repo.

Development follows the spiral model. Each turn sets the objective, names the risks, builds and tests the next slice, then the team reviews it before the next turn. That review is how design choices get revisited and every member gets a say.

## This turn

Carried from the 8 December session and the Connect report after it:

- The gateway staying reachable.
- The missing Z stop.
- The camera-mount flats, the longer filter mount, and the extended flange.
- The SV08 idle crash.
- A 24-hour burn-in with the printer on and the camera streaming.
- Fluorescent lighting. The parts on hand are identified. There is no design yet.
- System log and health monitoring (temps, uptime) as the near-term software aim.

## Joining the repo

The org repo is [E-Lab-SFSU/FluorCam](https://github.com/E-Lab-SFSU/FluorCam). Clone it, request an org invite with your GitHub login (account name, not display name), and follow the wiki for standing meetings and roles. Personal rosters and jump-host notes stay on individual machines under a local-only tree and are not part of this repo.
