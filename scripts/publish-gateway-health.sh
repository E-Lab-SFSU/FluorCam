#!/usr/bin/env bash
# Publish new health records from the gateway to GitHub (no remote shell needed).
# Run by fluorcam-health-publish.timer; safe to run by hand. Uses the git
# credential already on the gateway; stores none itself.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DATA_DIR="${FLUORCAM_HEALTH_DIR:-$HOME/fluorcam-data/live/health-logging}"
PY="$DATA_DIR/venv/bin/python"
RUNS_REL="data/campaigns/health-logging/runs"

cd "$REPO_ROOT"

if ! git config user.name >/dev/null || ! git config user.email >/dev/null; then
	echo "publish-gateway-health: set git user.name and user.email on the gateway first" >&2
	exit 1
fi

# Pick up teammates' commits; replays any local run commit whose push failed last time.
git pull --rebase --autostash

out="$("$PY" -m health sync --since-last)"
echo "$out"
dest="$(head -n1 <<<"$out")"

if [[ -d "$dest" ]]; then
	stamp="$(basename "$dest")"
	git add "$RUNS_REL/$stamp"
	git commit -m "data: health-logging run $stamp"
fi

# Push this run, plus any earlier run left unpushed by a network outage.
if [[ -n "$(git log --oneline '@{u}..HEAD' 2>/dev/null)" ]]; then
	git push
else
	echo "publish-gateway-health: nothing to push"
fi
