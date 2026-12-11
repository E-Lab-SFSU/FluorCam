#!/bin/sh
# Ping the default gateway (or PING_TARGET). On failure, rescan and bring the
# Wi-Fi NetworkManager connection back up. Intended for systemd oneshot + timer.
set -eu

ENV_FILE="${ENV_FILE:-/etc/default/wifi-watchdog}"
if [ -f "$ENV_FILE" ]; then
	# shellcheck disable=SC1090
	. "$ENV_FILE"
fi

log() {
	printf '%s\n' "$*"
}

# Optional Campaign 1 health JSONL emit (set HEALTH_EMIT=1 and/or HEALTH_JSONL).
emit_health_event() {
	_kind="$1"
	_severity="$2"
	_detail_json="$3"
	_path="${HEALTH_JSONL:-$HOME/fluorcam-data/live/health-logging/health.jsonl}"
	case "${HEALTH_EMIT:-}" in
	1 | true | yes | on) ;;
	*)
		# Auto-enable if the live health spool already exists (collector deployed).
		if [ ! -d "$(dirname "$_path")" ]; then
			return 0
		fi
		;;
	esac
	_ts="$(date -u +"%Y-%m-%dT%H:%M:%S+00:00" 2>/dev/null || date -u +"%Y-%m-%dT%H:%M:%SZ")"
	mkdir -p "$(dirname "$_path")" 2>/dev/null || true
	printf '{"detail":%s,"event_kind":"%s","kind":"event","severity":"%s","source":"network","ts":"%s"}\n' \
		"$_detail_json" "$_kind" "$_severity" "$_ts" >>"$_path" 2>/dev/null || true
}

resolve_gateway() {
	ip -4 route show default 2>/dev/null | awk '/default/ {print $3; exit}'
}

resolve_connection() {
	if [ -n "${CONNECTION_NAME:-}" ]; then
		printf '%s\n' "$CONNECTION_NAME"
		return 0
	fi
	nmcli -t -f NAME,TYPE,DEVICE connection show --active 2>/dev/null |
		awk -F: '$2 == "802-11-wireless" {print $1; exit}'
}

resolve_iface() {
	if [ -n "${WIFI_IFACE:-}" ]; then
		printf '%s\n' "$WIFI_IFACE"
		return 0
	fi
	nmcli -t -f DEVICE,TYPE device status 2>/dev/null |
		awk -F: '$2 == "wifi" {print $1; exit}'
}

TARGET="${PING_TARGET:-}"
if [ -z "$TARGET" ]; then
	TARGET="$(resolve_gateway || true)"
fi

if [ -z "$TARGET" ]; then
	log "wifi-watchdog: no ping target (no default gateway and PING_TARGET unset)"
	exit 1
fi

if ping -c 3 -W 2 "$TARGET" >/dev/null 2>&1; then
	log "wifi-watchdog: ok ping $TARGET"
	exit 0
fi

log "wifi-watchdog: ping $TARGET failed; attempting reconnect"

CONN="$(resolve_connection || true)"
IFACE="$(resolve_iface || true)"

if [ -n "$IFACE" ]; then
	nmcli device wifi rescan ifname "$IFACE" 2>/dev/null || nmcli device wifi rescan || true
else
	nmcli device wifi rescan || true
fi

if [ -z "$CONN" ]; then
	log "wifi-watchdog: no active 802-11-wireless connection to bring up"
	exit 1
fi

if nmcli connection up "$CONN"; then
	log "wifi-watchdog: brought up connection $CONN"
	emit_health_event wifi_reconnect warning \
		"{\"connection\":\"$CONN\",\"iface\":\"${IFACE:-}\",\"target\":\"$TARGET\"}"
	exit 0
fi

log "wifi-watchdog: nmcli connection up $CONN failed"
emit_health_event wifi_reconnect_failed error \
	"{\"connection\":\"$CONN\",\"iface\":\"${IFACE:-}\",\"target\":\"$TARGET\"}"
exit 1
