#!/bin/bash
# kOS repo bootstrap — adds the kOS signing key + apt repo, then refreshes apt.
# Usage:  curl -fsSL https://kaidevious.github.io/kOS/apt/install.sh | sudo bash
#
# After this runs once:  sudo apt install kos-desktop
set -Eeuo pipefail

KEY_URL="https://kaidevious.github.io/kOS/apt/kos-archive-keyring.gpg"
KEYRING="/usr/share/keyrings/kos-archive-keyring.gpg"
LIST="/etc/apt/sources.list.d/kos.list"
REPO="https://kaidevious.github.io/kOS/apt"

if [ "$(id -u)" -ne 0 ]; then
  echo "Please run as root:  curl -fsSL $REPO/install.sh | sudo bash" >&2
  exit 1
fi

echo ":: Adding the kOS signing key..."
install -d -m 0755 "$(dirname "$KEYRING")"
KEY_TMP="$(mktemp "${KEYRING}.XXXXXX")"
trap 'rm -f "$KEY_TMP"' EXIT
curl --fail --show-error --silent --location --retry 3 --connect-timeout 10 \
  "$KEY_URL" -o "$KEY_TMP"
[ -s "$KEY_TMP" ] || { echo "ERROR: downloaded signing key is empty." >&2; exit 1; }
chmod 0644 "$KEY_TMP"
mv -f -- "$KEY_TMP" "$KEYRING"
trap - EXIT

echo ":: Adding the kOS repository..."
install -d -m 0755 "$(dirname "$LIST")"
LIST_TMP="$(mktemp "${LIST}.XXXXXX")"
trap 'rm -f "$LIST_TMP"' EXIT
printf 'deb [signed-by=%s] %s ./\\n' "$KEYRING" "$REPO" > "$LIST_TMP"
chmod 0644 "$LIST_TMP"
mv -f -- "$LIST_TMP" "$LIST"
trap - EXIT

echo ":: Refreshing apt..."
apt-get update

cat <<EOF

kOS repo is ready. Install it with:

    sudo apt install kos-desktop
    sudo kos setup

Then reboot. Updates after that are just:  sudo apt update && sudo apt upgrade
EOF
