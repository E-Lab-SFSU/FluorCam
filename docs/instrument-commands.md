# Instrument command set (draft plan)

**Status:** plan only, not built.

The gateway should be driven through a small, fixed set of commands, not ad-hoc shell over ssh. Code is written on the dev host, pushed, and pulled to the gateway. No scripts or input files are copied over by hand.

## Gateway: `fluorcam`

A CLI in [`instrument/gateway/`](../instrument/gateway/) with a fixed venv and the camera SDK environment built in.

| Command | Does |
|---------|------|
| `status` | Klipper state, homed axes, `max_accel`, heater target, camera present, active run |
| `deploy` | `git pull --ff-only`; refuse a dirty tree; report commit and check imports |
| `run <camera-command> … [--detach]` | Make the run folder, write `run.log` and the command and commit, run detached; one run at a time |
| `runs ls` / `show` / `tail` / `wait <id>` | List and follow runs |
| `runs stop <id>` | Interrupt cleanly, so acceleration is restored and `M84` sent |
| `runs manifest <id>` | Checksums of the bulk files and a manifest in one format |
| `release` | `M84` |

Calibration inputs name a run (`--calibration run:<id>`) instead of being copied to the gateway.

## Dev host: `scripts/robocam`

`scripts/robocam <command> …` runs `ssh robocam@robocam fluorcam <command> …`. Two more subcommands work on the dev host: `sync <id>` (rsync a run into `tmp/fluorcam-data/live/`) and `publish <id>` (copy its small files and manifest into `data/campaigns/<id>/runs/`). One fixed form means a few stable permission rules cover it; those rules live in the user's own settings, not the repo.

## Safety rules kept

- No raw G-code passthrough. Z is never commanded, and homing stays exactly `G28 X Y` inside camera commands.
- Every motion run caps acceleration and ends with `M84`, also when stopped.
- New experiments become camera commands in the repo before they run.

## Open questions

- One venv for both packages (camera and health) or two?
- Should `deploy` also reinstall the health systemd units when they change?
