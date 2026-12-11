#!/bin/bash
# Run on the gateway Pi as robocam (sudo). eth0 DHCP, stay awake, Wi-Fi powersave + watchdog.
set -euo pipefail

echo "=== inventory ==="
hostname
nmcli device status || true
ip -brief a || true
iw dev || true

echo "=== eth0 managed + DHCP ==="
if [ -f /etc/network/interfaces ]; then
  sudo cp -a /etc/network/interfaces /etc/network/interfaces.bak.$(date +%Y%m%d%H%M%S)
fi
sudo tee /etc/network/interfaces >/dev/null <<'EOF'
auto lo
iface lo inet loopback

source-directory /etc/network/interfaces.d
EOF

sudo mkdir -p /etc/NetworkManager/conf.d
sudo tee /etc/NetworkManager/conf.d/10-manage-all.conf >/dev/null <<'EOF'
[keyfile]
unmanaged-devices=
EOF

sudo bash -c 'for f in /etc/NetworkManager/conf.d/*.conf; do
  [ -f "$f" ] || continue
  case "$f" in *10-manage-all.conf) continue ;; esac
  grep -q unmanaged-devices "$f" 2>/dev/null || continue
  mv "$f" "$f.off"
done'

sudo systemctl restart NetworkManager
sleep 2
sudo nmcli device set eth0 managed yes || true

if ! nmcli -t -f NAME connection show | grep -qx 'wired-eth0'; then
  sudo nmcli connection add type ethernet ifname eth0 con-name wired-eth0 \
    ipv4.method auto ipv6.method auto connection.autoconnect yes
else
  sudo nmcli connection modify wired-eth0 ipv4.method auto ipv6.method auto \
    connection.autoconnect yes connection.interface-name eth0
fi
sudo nmcli connection up wired-eth0 ifname eth0 || sudo nmcli device connect eth0 || true
nmcli device status
ip -brief a show eth0 || true

echo "=== stay awake ==="
sudo systemctl mask sleep.target suspend.target hibernate.target hybrid-sleep.target || true
sudo mkdir -p /etc/systemd/logind.conf.d
sudo tee /etc/systemd/logind.conf.d/no-idle.conf >/dev/null <<'EOF'
[Login]
IdleAction=ignore
HandleLidSwitch=ignore
HandleLidSwitchExternalPower=ignore
HandleLidSwitchDocked=ignore
EOF
sudo systemctl restart systemd-logind || true
if command -v raspi-config >/dev/null 2>&1; then
  sudo raspi-config nonint do_blanking 1 || true
fi
sudo loginctl enable-linger robocam
loginctl show-user robocam -p Linger || true

echo "=== Wi-Fi powersave ==="
WIFI_IFACE="$(nmcli -t -f DEVICE,TYPE device status 2>/dev/null | awk -F: '$2=="wifi"{print $1; exit}')"
CONN="$(nmcli -t -f NAME,TYPE,DEVICE connection show --active 2>/dev/null | awk -F: '$2=="802-11-wireless"{print $1; exit}')"
if [ -z "${CONN:-}" ]; then
  CONN="$(nmcli -t -f NAME,TYPE connection show 2>/dev/null | awk -F: '$2=="802-11-wireless"{print $1; exit}')"
fi
echo "WIFI_IFACE=${WIFI_IFACE:-none} CONN=${CONN:-none}"
if [ -n "${CONN:-}" ]; then
  sudo nmcli connection modify "$CONN" wifi.powersave 2
  if [ -n "${WIFI_IFACE:-}" ]; then
    sudo nmcli connection up "$CONN" ifname "$WIFI_IFACE" || sudo nmcli connection up "$CONN" || true
    iw dev "$WIFI_IFACE" get power_save || true
  else
    sudo nmcli connection up "$CONN" || true
  fi
fi

echo "=== Wi-Fi watchdog install ==="
WD_SRC="${WD_SRC:-$HOME/pi-wifi-watchdog}"
if [ ! -d "$WD_SRC" ]; then
  echo "WARN: $WD_SRC missing; skip watchdog install (scp templates first)"
else
  sudo install -m 755 "$WD_SRC/wifi-watchdog.sh" /usr/local/sbin/wifi-watchdog.sh
  sudo install -m 644 "$WD_SRC/wifi-watchdog.service" /etc/systemd/system/wifi-watchdog.service
  sudo install -m 644 "$WD_SRC/wifi-watchdog.timer" /etc/systemd/system/wifi-watchdog.timer
  PING_TARGET=""
  if [ -n "${WIFI_IFACE:-}" ]; then
    PING_TARGET="$(ip -4 route show dev "$WIFI_IFACE" 2>/dev/null | awk '/default/ {print $3; exit}')"
  fi
  sudo tee /etc/default/wifi-watchdog >/dev/null <<EOF
# Set by pi-gateway-harden.sh
CONNECTION_NAME=${CONN:-}
WIFI_IFACE=${WIFI_IFACE:-}
PING_TARGET=${PING_TARGET:-}
EOF
  sudo systemctl daemon-reload
  sudo systemctl enable --now wifi-watchdog.timer
  systemctl list-timers wifi-watchdog.timer --no-pager || true
fi

echo "=== verify ==="
nmcli device status || true
ip -brief a || true
systemctl is-enabled wifi-watchdog.timer 2>/dev/null || true
loginctl show-user robocam -p Linger || true
systemctl is-enabled sleep.target suspend.target 2>&1 || true
rpi-connect status 2>/dev/null || true
echo "=== done ==="
