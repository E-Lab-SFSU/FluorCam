# Gateway Pi stay reachable

CLI procedure for the Raspberry Pi 5 gateway (`robocam`). Prefer the onboard Wi-Fi (`wlan0`) for campus uplink; a USB adapter (`wlan1`, e.g. Edimax) is fallback only. Remote shell is Raspberry Pi Connect (one user on the free tier); team SSH over Tailscale is in [Remote access for the team](#remote-access-for-the-team-tailscale). Topology and access are in [spi-xi.md](spi-xi.md).

Preferred bringup path: laptop and Pi on a small router LAN (router is the DHCP server) for SSH and file transfer, then onboard Wi-Fi for campus. Templates live in [scripts/pi-wifi-watchdog/](../scripts/pi-wifi-watchdog/); copy them onto the Pi by hand for first bringup. Application software (health collector) uses git pull + [deploy-gateway.md](deploy-gateway.md). Do not store Wi-Fi SSID or password in this repo.

A one-shot script that applies eth0 DHCP, stay-awake, Wi-Fi powersave, and the watchdog is [scripts/pi-gateway-harden.sh](../scripts/pi-gateway-harden.sh). Copy it with the watchdog templates, then on the Pi: `WD_SRC=$HOME/pi-wifi-watchdog bash pi-gateway-harden.sh`. Health logging design: [health-logging.md](health-logging.md).

## eth0 unmanaged (Bookworm)

If `nmcli device status` shows `eth0` as `unmanaged`, NetworkManager will not take DHCP until the device is managed:

```bash
sudo cp -a /etc/network/interfaces /etc/network/interfaces.bak
printf '%s\n' 'auto lo' 'iface lo inet loopback' '' 'source-directory /etc/network/interfaces.d' | sudo tee /etc/network/interfaces
sudo mkdir -p /etc/NetworkManager/conf.d
printf '%s\n' '[keyfile]' 'unmanaged-devices=' | sudo tee /etc/NetworkManager/conf.d/10-manage-all.conf
sudo bash -c 'for f in /etc/NetworkManager/conf.d/*.conf; do
  case "$f" in *10-manage-all.conf) continue ;; esac
  grep -q unmanaged-devices "$f" 2>/dev/null || continue
  mv "$f" "$f.off"
done'
sudo systemctl restart NetworkManager
sudo nmcli device set eth0 managed yes
sudo nmcli connection add type ethernet ifname eth0 con-name wired-eth0 ipv4.method auto ipv6.method auto connection.autoconnect yes 2>/dev/null || \
  sudo nmcli connection modify wired-eth0 ipv4.method auto connection.autoconnect yes connection.interface-name eth0
sudo nmcli connection up wired-eth0 ifname eth0
nmcli device status
ip -brief address show eth0
```

`eth0` should be `connected` (not `unmanaged`) with a leased address.

## Stay awake

Desktop blanking is not the same as sleep; disable both so remote access survives idle:

```bash
sudo systemctl mask sleep.target suspend.target hibernate.target hybrid-sleep.target
sudo mkdir -p /etc/systemd/logind.conf.d
printf '%s\n' '[Login]' 'IdleAction=ignore' 'HandleLidSwitch=ignore' 'HandleLidSwitchExternalPower=ignore' 'HandleLidSwitchDocked=ignore' | sudo tee /etc/systemd/logind.conf.d/no-idle.conf
sudo systemctl restart systemd-logind
sudo raspi-config nonint do_blanking 1 2>/dev/null || true
sudo loginctl enable-linger robocam
loginctl show-user robocam -p Linger
```

`Linger` should be `yes`. Confirm sleep units are masked: `systemctl status sleep.target suspend.target --no-pager`.

On labwc (Pi OS desktop), screen blanking is off when `~/.config/labwc/autostart` has no `swayidle` line (`raspi-config nonint do_blanking 1`). If the **monitor** still goes black, that is often the panel’s own power-save: disable sleep in the monitor OSD. A user service `keep-display-awake.service` can also run `wlopm --on '*'` periodically so HDMI stays powered.

## Ethernet bringup path

This section is laptop + Pi on a router LAN (not the printer crossover, and not laptop-as-DHCP). Both hosts are DHCP clients on Ethernet. The router assigns addresses. If `eth0` is unmanaged, fix that first (section above).

### A. Link and SSH (laptop)

1. Plug the laptop and the Pi into the router LAN ports. Leave the Pi as a DHCP client on `eth0` (Raspberry Pi OS default).
2. On the laptop, use a DHCP client on the Ethernet interface (for example NetworkManager `Wired connection 1` with `ipv4.method auto`). Confirm the laptop got an address on the router subnet.
3. Find the Pi address from the router DHCP lease table, `ip neigh`, mDNS (`robocam.local` / `raspberrypi.local` if enabled), or a scan of the LAN. Replace `PI_ETH_IP` below with that address.
4. SSH in:

```bash
ssh robocam@PI_ETH_IP
```

On the Pi, confirm Ethernet and list radios:

```bash
nmcli device status
iw dev
ip -brief address
```

Prefer `wlan0` (onboard). If it cannot join campus, use USB as `wlan1` and record that `IFACE`. When onboard works, unplug the USB adapter and remove any extra NM profile (e.g. `eduroam 1`).

### B. Transfer templates (laptop → Pi)

From the fluorocam checkout on the laptop:

```bash
scp -r scripts/pi-wifi-watchdog robocam@PI_ETH_IP:~/
```

On the Pi, install from the copied directory:

```bash
cd ~/pi-wifi-watchdog
sudo install -m 755 wifi-watchdog.sh /usr/local/sbin/wifi-watchdog.sh
sudo install -m 644 wifi-watchdog.service /etc/systemd/system/wifi-watchdog.service
sudo install -m 644 wifi-watchdog.timer /etc/systemd/system/wifi-watchdog.timer
sudo install -m 644 wifi-watchdog.env.example /etc/default/wifi-watchdog
```

Install the files before bringing Wi-Fi up so a failed join does not leave the keepalive half-installed.

### C. Wi-Fi bringup (on Pi over SSH)

#### Inventory

```bash
cat /proc/device-tree/model
cat /etc/os-release
hostnamectl
nmcli device status
nmcli connection show
nmcli connection show --active
iw dev
ip -4 route show default
```

Record the Wi-Fi interface (`IFACE`) and any saved connection name (`CONNECTION_NAME`).

#### Join or reactivate

Existing profile:

```bash
sudo nmcli connection up "CONNECTION_NAME" ifname IFACE
```

New campus SSID (type the password on the CLI; do not commit it):

```bash
sudo nmcli device wifi connect "SSID" password "PASSWORD" ifname IFACE
```

Then set `CONNECTION_NAME` to the profile `nmcli` created (often the SSID).

#### Disable Wi-Fi power saving

```bash
sudo nmcli connection modify "CONNECTION_NAME" wifi.powersave 2
sudo nmcli connection up "CONNECTION_NAME" ifname IFACE
iw dev IFACE get power_save
```

Prefer `connection up` over restarting NetworkManager. `iw` should report `Power save: off`.

#### Dual-homed watchdog env

While Ethernet is still connected, the IPv4 default route may prefer `eth0`. Edit `/etc/default/wifi-watchdog` so keepalive tracks campus Wi-Fi:

```bash
CONNECTION_NAME=YOUR_WIFI_PROFILE
WIFI_IFACE=IFACE
PING_TARGET=WIFI_ROUTER_IP
```

`WIFI_ROUTER_IP` is the gateway on the campus Wi-Fi side (from `ip -4 route show dev IFACE`), not the bringup Ethernet router.

#### Enable the timer

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now wifi-watchdog.timer
systemctl list-timers wifi-watchdog.timer
journalctl -u wifi-watchdog.service -n 20 --no-pager
```

Recovery is reconnect only: rescan, then `nmcli connection up`. No reboot. The next timer tick retries if the link is still down.

#### Keep Raspberry Pi Connect alive

`rpi-connect` is a user service. Without linger it stops when `robocam` logs out of the desktop session.

```bash
sudo loginctl enable-linger robocam
loginctl show-user robocam -p Linger
```

`Linger` should be `yes`.

As `robocam`:

```bash
systemctl --user status rpi-connect --no-pager
rpi-connect status
```

If the client is not signed in, run `rpi-connect signin` at the Pi keyboard and open the verify URL it prints. See [spi-xi.md](spi-xi.md) Access.

#### Verify

```bash
nmcli connection show --active
iw dev IFACE link
iw dev IFACE get power_save
ip -4 address show dev IFACE
ip -4 route show dev IFACE
ping -c 3 -W 2 WIFI_ROUTER_IP
systemctl is-active wifi-watchdog.timer
rpi-connect status
```

Confirm the device still appears at https://connect.raspberrypi.com under **Devices**.

Campus Wi-Fi addresses change with DHCP; this laptop often cannot ping them. Day-to-day reachability is through Connect (or the router LAN / jump SSH while on site). After bringup, Ethernet can return to the printer crossover (Pi as DHCP client toward the printer link; laptop static `Profile 1` addresses are for that crossover test, not for router bringup).

## Without the Ethernet cable

If you already have a shell on the Pi (Connect or keyboard), skip sections A–B transfer via `scp` and instead copy the templates however you can. Then run inventory through verify from **C. Wi-Fi bringup**, including powersave, dual-homed env if both links are up, the timer, and Connect linger.

## Remote access for the team (Tailscale)

Raspberry Pi Connect on the free tier allows one user. To let members SSH to the gateway from anywhere, the gateway and each member's laptop join a Tailscale network, and Tailscale's own SSH server (Tailscale SSH) handles login. We chose Tailscale SSH because it was simplest: access follows the Tailscale account, so no keys are copied to the gateway. Connect stays as the fallback.

Set up 21 Dec 2026. Nehemiah owns the network; Brent is an Admin. Setup steps with screenshots, access levels, onboarding, and the control-user tests are on the wiki [Remote Access](https://github.com/E-Lab-SFSU/FluorCam/wiki/Remote-Access) page. This section is the gateway-side reference.

Clear Tailscale with Ray / campus IT before installing. It reaches the gateway through outbound connections, past the campus firewall. Track approval on the wiki [Bringup](https://github.com/E-Lab-SFSU/FluorCam/wiki/Bringup) page, not here.

```mermaid
flowchart LR
  member["Member laptop"] -->|"Tailscale SSH"| gateway["Gateway (robocam, tag:robocam)"]
  gateway -->|"link, 192.168.50.1"| gantry["Gantry (SPI-XI)"]
```

### 1. Policy (admin console)

Tag the gateway `tag:robocam` and write Tailscale SSH rules against the tag. The rule in use (Access controls → Policies → Tailscale SSH), as policy JSON:

```json
{
  "tagOwners": {
    "tag:robocam": ["autogroup:admin"]
  },
  "ssh": [
    {
      "action": "check",
      "src": ["autogroup:admin"],
      "dst": ["tag:robocam"],
      "users": ["autogroup:nonroot", "root"]
    }
  ]
}
```

`"action": "check"` is check mode: the user must have signed in to Tailscale recently before the session opens. Keep it on any rule that allows `root`.

Still open:

- **Broad per-user rule, to revisit:** a rule from one admin's user to `autogroup:tagged` (as `autogroup:nonroot`) is also in place. It reaches every tagged machine on the network, not only the gateway. Narrow it to `tag:robocam` or remove it, since the admin rule already covers that user.
- **Non-admin levels:** development, operation, and observation rules are not written yet (see the wiki page).
- **Network rules:** Tailscale SSH rules decide who may log in; the general access rules (Policies → General access rules) decide what traffic reaches the gateway at all. Limit members to `tcp:22` on `tag:robocam` when those are tightened.

Turn on two-factor authentication for the account that owns the network.

### 2. Gateway (as `robocam`, through Connect or lab LAN SSH)

```bash
curl -fsSL https://tailscale.com/install.sh | sh
sudo tailscale up --ssh --hostname=robocam --advertise-tags=tag:robocam
```

Open the login URL it prints and sign in as a network admin. A gateway joined without `--advertise-tags` can be tagged afterwards in the console (Machines → ⋯ → Edit ACL tags). Tagged devices do not expire, so the gateway stays joined. On a gateway already joined without `--ssh`, turn it on with `sudo tailscale set --ssh`.

| Do not | Why |
|--------|-----|
| `--advertise-routes=192.168.50.0/24` | Would expose the link and gantry (Moonraker has no login) to the network |
| `--advertise-exit-node` | Not needed; routes members' traffic through campus |

Tailscale SSH runs inside `tailscaled` and has had privilege-escalation bugs. Keep Tailscale current (`sudo apt-get update && sudo apt-get install --only-upgrade tailscale`) and watch the [security bulletins](https://tailscale.com/security-bulletins). The gateway's OpenSSH server stays on for lab LAN SSH.

### 3. Members (each laptop)

Accept the invite from the admin console, install Tailscale, and sign in. No SSH key is needed: Tailscale SSH authenticates the Tailscale account.

### 4. Connect

```bash
tailscale status                       # gateway listed as robocam
ssh robocam@robocam
```

Or use **SSH…** next to the machine in the admin console for a browser shell. Each browser session adds a short-lived `tailscale-ssh-console-…` machine to the list; these expire on their own.

From the gateway, reach the gantry as before: `ssh sovol@192.168.50.1`.

### Remove a member

Remove them in the admin console (Users → ⋯ → Remove). Their Tailscale SSH access ends at once; there are no keys on the gateway to clean up.
