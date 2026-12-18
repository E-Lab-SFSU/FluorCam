#!/usr/bin/env bash
# Install/update FluorCam health collector on the gateway (robocam).
# Run from a FluorCam git checkout on the Pi (lab LAN SSH or Raspberry Pi Connect).
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DATA_DIR="${FLUORCAM_HEALTH_DIR:-$HOME/fluorcam-data/live/health-logging}"
VENV="$DATA_DIR/venv"
UNIT_SRC="$REPO_ROOT/instrument/gateway/systemd"
USER_UNIT_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
DEFAULT_LIVE="$HOME/fluorcam-data/live/health-logging"

echo "deploy-gateway-health: repo=$REPO_ROOT data=$DATA_DIR"

cd "$REPO_ROOT"
if [[ -n "$(git status --porcelain 2>/dev/null || true)" ]]; then
	echo "deploy-gateway-health: warning: working tree is dirty; pull may fail" >&2
fi
git pull --ff-only

mkdir -p "$DATA_DIR" "$USER_UNIT_DIR"

if [[ ! -x "$VENV/bin/python" ]]; then
	python3 -m venv "$VENV"
fi
# shellcheck disable=SC1091
source "$VENV/bin/activate"
python -m pip install --upgrade pip
python -m pip install -e "$REPO_ROOT/instrument/gateway[dev,plot]"

if [[ ! -f "$DATA_DIR/health.env" ]]; then
	sed "s|/home/robocam/fluorcam-data/live/health-logging|$DATA_DIR|g" \
		"$UNIT_SRC/fluorcam-health.env.example" >"$DATA_DIR/health.env"
	# Ensure repo root is discoverable for sync --prepare
	if ! grep -q '^FLUORCAM_REPO_ROOT=' "$DATA_DIR/health.env"; then
		printf 'FLUORCAM_REPO_ROOT=%s\n' "$REPO_ROOT" >>"$DATA_DIR/health.env"
	fi
	echo "deploy-gateway-health: wrote $DATA_DIR/health.env"
fi

# Load env so validate uses the same Moonraker/gantry settings as the collector.
set -a
# shellcheck disable=SC1090
source "$DATA_DIR/health.env"
set +a
export FLUORCAM_REPO_ROOT="${FLUORCAM_REPO_ROOT:-$REPO_ROOT}"

echo "deploy-gateway-health: validating sensors (set SKIP_VALIDATE=1 to bypass)"
if [[ "${SKIP_VALIDATE:-0}" != "1" ]]; then
	VALIDATE_ARGS=()
	if [[ "${REQUIRE_CAMERA:-0}" == "1" ]]; then
		VALIDATE_ARGS+=(--require-camera)
	fi
	if ! python -m health validate "${VALIDATE_ARGS[@]}"; then
		echo "deploy-gateway-health: sensor validation failed — fix probes, then re-run" >&2
		echo "  (override only if intentional: SKIP_VALIDATE=1 bash scripts/deploy-gateway-health.sh)" >&2
		exit 1
	fi
else
	echo "deploy-gateway-health: SKIP_VALIDATE=1 — continuing without sensor checks"
fi

install -m 644 "$UNIT_SRC/fluorcam-health.service" "$USER_UNIT_DIR/fluorcam-health.service"
install -m 644 "$UNIT_SRC/fluorcam-health.timer" "$USER_UNIT_DIR/fluorcam-health.timer"

if [[ "$DATA_DIR" != "$DEFAULT_LIVE" ]]; then
	sed -i "s|%h/fluorcam-data/live/health-logging|$DATA_DIR|g" "$USER_UNIT_DIR/fluorcam-health.service"
fi

install -m 644 "$UNIT_SRC/fluorcam-health-publish.timer" "$USER_UNIT_DIR/fluorcam-health-publish.timer"
sed "s|@REPO_ROOT@|$REPO_ROOT|g" "$UNIT_SRC/fluorcam-health-publish.service" \
	>"$USER_UNIT_DIR/fluorcam-health-publish.service"
if [[ "$DATA_DIR" != "$DEFAULT_LIVE" ]]; then
	sed -i "s|%h/fluorcam-data/live/health-logging|$DATA_DIR|g" "$USER_UNIT_DIR/fluorcam-health-publish.service"
fi

systemctl --user daemon-reload
systemctl --user enable --now fluorcam-health.timer
systemctl --user start fluorcam-health.service || true

# Auto-publish pushes to GitHub with the gateway's git credential: opt in.
if [[ "${AUTO_PUBLISH:-0}" == "1" ]]; then
	systemctl --user enable --now fluorcam-health-publish.timer
	echo "deploy-gateway-health: auto-publish enabled (daily ~06:00)"
fi

echo "deploy-gateway-health: timer status"
systemctl --user --no-pager status fluorcam-health.timer fluorcam-health.service || true
echo "deploy-gateway-health: done. JSONL → $DATA_DIR/health.jsonl"
echo "  Publish: bash scripts/publish-gateway-health.sh  (or AUTO_PUBLISH=1 on deploy for a daily timer)"