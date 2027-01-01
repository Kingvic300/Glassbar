#!/bin/sh
# Run as root. The Glassbar login screen for SDDM.
# usage: install.sh          put it in, or bring over a new picture, colour or wallpaper
#        install.sh --undo   the login screen from before
#        install.sh clock    only the big clock on the locked screen (xfce4-screensaver starts programs from the system folder only)
#        install.sh keyring  open saved passwords at login (one line in /etc/pam.d/sddm, copy kept)
set -e
C=/etc/sddm.conf; B=/etc/sddm.conf.before-glassbar; X=/etc/sddm.conf.d/zz-glassbar.conf; D=/usr/share/sddm/themes/glassbar; P=/etc/pam.d/sddm
[ "$(id -u)" = 0 ] || { echo "Run this as root."; exit 1; }
H=$(dirname "$(readlink -f "$0")")
if [ "$1" = clock ]; then exec sh "$H/../lock/saver.sh" root; fi
if [ "$1" = --undo ]; then sh "$H/../lock/saver.sh" root --undo; rm -f "$X"; [ -f "$B" ] && cp -p "$B" "$C"; echo "The old login screen is back."; exit 0; fi
if [ "$1" = keyring ]; then
  grep -q '^-\{0,1\}session.*pam_gnome_keyring' "$P" /etc/pam.d/common-session 2>/dev/null && { echo "Already on."; exit 0; }
  grep -q '^@include common-session' "$P" || { echo "This $P is built differently, left alone."; exit 1; }
  [ -f "$P.before-glassbar" ] || cp -p "$P" "$P.before-glassbar"
  sed -i '0,/^@include common-session/s//&\n-session optional        pam_gnome_keyring.so auto_start/' "$P"; echo "Saved passwords open with your login from now on."; exit 0
fi
command -v sddm-greeter-qt6 >/dev/null || { echo "This needs SDDM with Qt 6."; exit 1; }
M=$(dirname "$H")/mine; U=$(id -nu "${PKEXEC_UID:-${SUDO_UID:-0}}")
take(){ [ -f "$1" ] && [ ! -L "$1" ] && cp -P "$1" "$2"; return 0; }   # plain files only, never through a link
mkdir -p "$D/faces"; cp -rP "$H/theme/." "$D/"; find "$D" -type l -delete
for f in wallpaper.png blur.png logo.png theme.conf; do take "$M/login/$f" "$D/$f"; done
take "$M/avatar.png" "$D/faces/$U.png"
chown -R root:root "$D"; chmod -R u=rwX,go=rX "$D"
if [ -f "$C" ] && grep -q '^[[:space:]]*Current[[:space:]]*=' "$C"; then
  if ! grep -q '^Current=glassbar$' "$C"; then [ -f "$B" ] || cp -p "$C" "$B"; sed -i 's/^[[:space:]]*Current[[:space:]]*=.*/Current=glassbar/' "$C"; fi
else mkdir -p /etc/sddm.conf.d; printf '[Theme]\nCurrent=glassbar\n' > "$X"; fi
sh "$H/../lock/saver.sh" root >/dev/null || true
echo "Done. It shows at the next login screen."
