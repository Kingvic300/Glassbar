#!/bin/sh
# Starts glassbar and brings it back if it ever stops by accident. Gives up only after 5 quick stops in a row.
if [ "$XDG_SESSION_TYPE" = wayland ]; then notify-send Glassbar "This session is Wayland, glassbar needs X11. Log out and pick the X11 or Xorg session at the login screen." 2>/dev/null; exit 0; fi
G=$(dirname "$(realpath "$0")"); n=0
while [ $n -lt 5 ]; do
    t=$(date +%s); python3 "$G/glassbar.py" && break
    [ $(($(date +%s) - t)) -gt 60 ] && n=0; n=$((n + 1)); sleep 1
done
