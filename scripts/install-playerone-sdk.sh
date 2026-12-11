#!/usr/bin/env bash
# Install Player One Camera SDK libs + udev rules on the gateway (robocam).
# The vendor does not publish a stable direct download URL — download the Linux
# Camera SDK zip/tarball from https://player-one-astronomy.com/service/software/
# then pass its path here.
#
# Usage:
#   bash scripts/install-playerone-sdk.sh ~/Downloads/PlayerOne_Camera_SDK_Linux_*.zip
#   bash scripts/install-playerone-sdk.sh /path/to/extracted/SDK_dir
#   SYSTEM=1 bash scripts/install-playerone-sdk.sh /path/to/SDK   # also install to /usr/local
set -euo pipefail

SOFTWARE_URL="https://player-one-astronomy.com/service/software/"
DEST_ROOT="${PLAYERONE_SDK_ROOT:-$HOME/fluorcam-data/sdk/playerone}"
SYSTEM_INSTALL="${SYSTEM:-0}"
SRC="${1:-${SDK_SRC:-}}"

die() { echo "install-playerone-sdk: $*" >&2; exit 1; }
log() { echo "install-playerone-sdk: $*"; }

if [[ -z "$SRC" ]]; then
	cat >&2 <<EOF
Usage: $0 <sdk-zip|sdk-tar|sdk-dir>

1. Download the Linux Camera SDK from:
     $SOFTWARE_URL
2. Copy the archive onto this Pi (scp / USB / browser).
3. Re-run:
     bash scripts/install-playerone-sdk.sh ~/Downloads/PlayerOne_Camera_SDK_Linux_*.zip

Optional:
  PLAYERONE_SDK_ROOT=$DEST_ROOT   # install prefix (default)
  SYSTEM=1                        # also copy .so into /usr/local/lib (sudo)
EOF
	exit 2
fi

[[ -e "$SRC" ]] || die "not found: $SRC"

arch="$(uname -m)"
case "$arch" in
aarch64 | arm64) LIB_ARCH="arm64" ;;
x86_64 | amd64) LIB_ARCH="x64" ;;
armv7l | armhf) LIB_ARCH="arm" ;;
*) die "unsupported arch: $arch (need aarch64/x86_64 for Pi 5 / amd64)" ;;
esac
log "host arch=$arch → SDK lib/$LIB_ARCH"

WORKDIR="$(mktemp -d /tmp/playerone-sdk.XXXXXX)"
cleanup() { rm -rf "$WORKDIR"; }
trap cleanup EXIT

unpack_or_copy() {
	local src="$1"
	if [[ -d "$src" ]]; then
		cp -a "$src" "$WORKDIR/sdk"
		return
	fi
	case "$src" in
	*.zip)
		command -v unzip >/dev/null || die "unzip required for .zip archives (sudo apt install unzip)"
		mkdir -p "$WORKDIR/extract"
		unzip -q "$src" -d "$WORKDIR/extract"
		;;
	*.tar.gz | *.tgz)
		mkdir -p "$WORKDIR/extract"
		tar -xzf "$src" -C "$WORKDIR/extract"
		;;
	*.tar.bz2)
		mkdir -p "$WORKDIR/extract"
		tar -xjf "$src" -C "$WORKDIR/extract"
		;;
	*.tar)
		mkdir -p "$WORKDIR/extract"
		tar -xf "$src" -C "$WORKDIR/extract"
		;;
	*)
		die "unsupported archive type: $src (use zip/tar/dir)"
		;;
	esac
	# Prefer a directory that already contains lib/<arch>
	local hit
	hit="$(find "$WORKDIR/extract" -type d -path "*/lib/$LIB_ARCH" 2>/dev/null | head -n1 || true)"
	if [[ -n "$hit" ]]; then
		cp -a "$(dirname "$(dirname "$hit")")" "$WORKDIR/sdk"
	else
		# Single top-level folder
		local top
		top="$(find "$WORKDIR/extract" -mindepth 1 -maxdepth 1 -type d | head -n1 || true)"
		[[ -n "$top" ]] || die "archive unpacked empty"
		cp -a "$top" "$WORKDIR/sdk"
	fi
}

unpack_or_copy "$SRC"

LIB_DIR=""
for cand in \
	"$WORKDIR/sdk/lib/$LIB_ARCH" \
	"$WORKDIR/sdk/$LIB_ARCH" \
	"$WORKDIR/sdk/lib"; do
	if [[ -d "$cand" ]] && compgen -G "$cand/libPlayerOneCamera.so*" >/dev/null; then
		LIB_DIR="$cand"
		break
	fi
done
[[ -n "$LIB_DIR" ]] || die "no libPlayerOneCamera.so* for $LIB_ARCH under SDK (looked for lib/$LIB_ARCH)"

SO_REAL="$(find "$LIB_DIR" -maxdepth 1 -name 'libPlayerOneCamera.so*' ! -type l | sort | tail -n1)"
[[ -n "$SO_REAL" ]] || SO_REAL="$(ls -1 "$LIB_DIR"/libPlayerOneCamera.so* | head -n1)"
[[ -e "$SO_REAL" ]] || die "could not locate libPlayerOneCamera.so in $LIB_DIR"
log "using library: $SO_REAL"

mkdir -p "$DEST_ROOT/lib" "$DEST_ROOT/include" "$DEST_ROOT/udev"
cp -a "$LIB_DIR"/libPlayerOneCamera.so* "$DEST_ROOT/lib/"
# Ensure unversioned .so name exists for ctypes CDLL("libPlayerOneCamera.so") / PLAYERONE_SDK_LIB
if [[ ! -e "$DEST_ROOT/lib/libPlayerOneCamera.so" ]]; then
	ln -sfn "$(basename "$SO_REAL")" "$DEST_ROOT/lib/libPlayerOneCamera.so"
fi

if [[ -d "$WORKDIR/sdk/include" ]]; then
	cp -a "$WORKDIR/sdk/include/." "$DEST_ROOT/include/" 2>/dev/null || true
fi

UDEV_SRC=""
if [[ -f "$WORKDIR/sdk/udev/99-player_one_astronomy.rules" ]]; then
	UDEV_SRC="$WORKDIR/sdk/udev/99-player_one_astronomy.rules"
elif [[ -f "$WORKDIR/sdk/99-player_one_astronomy.rules" ]]; then
	UDEV_SRC="$WORKDIR/sdk/99-player_one_astronomy.rules"
fi
UDEV_DEST="$DEST_ROOT/udev/99-player_one_astronomy.rules"
if [[ -n "$UDEV_SRC" ]]; then
	cp -a "$UDEV_SRC" "$UDEV_DEST"
else
	log "SDK has no udev rules; writing FluorCam fallback for USB idVendor a0a0"
	cat >"$UDEV_DEST" <<'EOF'
# Player One Astronomy (FluorCam fallback if vendor SDK lacked udev/)
ACTION=="add", ATTRS{idVendor}=="a0a0", RUN+="/bin/sh -c '/bin/echo 256 >/sys/module/usbcore/parameters/usbfs_memory_mb'")
SUBSYSTEM=="usb", ATTRS{idVendor}=="a0a0", MODE="0666"
ACTION=="add", ATTRS{idVendor}=="a0a0", ATTRS{idProduct}=="f001", MODE="0666"
EOF
fi

ENV_FILE="$DEST_ROOT/env.sh"
cat >"$ENV_FILE" <<EOF
# Source before camera tools:  . $DEST_ROOT/env.sh
export PLAYERONE_SDK_ROOT="$DEST_ROOT"
export PLAYERONE_SDK_LIB="$DEST_ROOT/lib/libPlayerOneCamera.so"
export LD_LIBRARY_PATH="$DEST_ROOT/lib\${LD_LIBRARY_PATH:+:\$LD_LIBRARY_PATH}"
EOF
log "wrote $ENV_FILE"

log "installing udev rules (sudo)"
sudo install -m 644 "$UDEV_DEST" /etc/udev/rules.d/99-player_one_astronomy.rules
sudo udevadm control --reload-rules
sudo udevadm trigger || true

if [[ "$SYSTEM_INSTALL" == "1" ]]; then
	log "SYSTEM=1: installing library to /usr/local/lib"
	sudo install -m 755 "$DEST_ROOT/lib/libPlayerOneCamera.so"* /usr/local/lib/ 2>/dev/null || \
		sudo cp -a "$DEST_ROOT/lib"/libPlayerOneCamera.so* /usr/local/lib/
	if [[ -d "$DEST_ROOT/include" ]]; then
		sudo mkdir -p /usr/local/include/playerone
		sudo cp -a "$DEST_ROOT/include/." /usr/local/include/playerone/ 2>/dev/null || true
	fi
	sudo ldconfig
fi

# Quick load check
if PLAYERONE_SDK_LIB="$DEST_ROOT/lib/libPlayerOneCamera.so" \
	python3 - <<'PY'
import ctypes, os, sys
p = os.environ["PLAYERONE_SDK_LIB"]
try:
    lib = ctypes.CDLL(p)
except OSError as e:
    print("load failed:", e, file=sys.stderr)
    sys.exit(1)
print("loaded", p)
# POAGetCameraCount may return 0 if camera unplugged — that is OK for install verify
try:
    lib.POAGetCameraCount.restype = ctypes.c_int
    n = lib.POAGetCameraCount()
    print("POAGetCameraCount =", n)
except Exception as e:
    print("POAGetCameraCount call failed:", e, file=sys.stderr)
    sys.exit(1)
PY
then
	log "library load OK"
else
	die "library installed but failed to load — check arch mismatch / missing deps (ldd $DEST_ROOT/lib/libPlayerOneCamera.so)"
fi

cat <<EOF

Done. Next:

  . $ENV_FILE
  cd ~/src/FluorCam   # or your FluorCam clone
  python3 -m venv ~/fluorcam-data/live/camera-test/venv
  ~/fluorcam-data/live/camera-test/venv/bin/pip install -e './instrument/camera[dev]'
  ~/fluorcam-data/live/camera-test/venv/bin/python -m fluorcam_camera grab-mean --save /tmp/fluorcam-frame.png

Re-plug the camera USB if permissions look wrong after udev install.
SDK root: $DEST_ROOT
EOF
