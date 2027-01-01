#!/bin/sh
# The big clock on the locked screen. xfce4-screensaver only starts programs from its own system folder, so a small starter goes there.
# usage: saver.sh root [--undo]   as root: put the starter in, or take it out
#        saver.sh on | off        as the user: use the clock, or the black screen as before
E=$(for d in /usr/libexec /usr/lib /usr/lib/*-linux-gnu; do [ -x "$d/xfce4-screensaver/floaters" ] && echo "$d/xfce4-screensaver" && break; done); F=$E/glassbar-clock; I=screensavers-glassbar-clock
A="${XDG_DATA_HOME:-$HOME/.local/share}/applications/screensavers"; G=$(dirname "$(dirname "$(readlink -f "$0")")"); q(){ xfconf-query -c xfce4-screensaver "$@"; }
[ -n "$E" ] || { echo "Clock on the lock screen: left out, xfce4-screensaver keeps its programs somewhere else here."; exit 0; }
case "$1" in
root) [ "$(id -u)" = 0 ] || { echo "Run this as root."; exit 1; }
  if [ "$2" = --undo ]; then rm -f "$F"; exit 0; fi
  # runs as whoever locked the screen, never as root. Without glassbar it ends at once and the screen stays black
  printf '#!/bin/sh\nf="$HOME/.local/share/glassbar/lock/clock.py"\n[ -f "$f" ] && exec python3 "$f"\n' > "$F.new"; chmod 755 "$F.new"; mv "$F.new" "$F"; echo "The lock screen can show the clock now.";;
on) [ -x "$F" ] && [ -f "$HOME/.local/share/glassbar/lock/clock.py" ] || exit 1   # the locker tells its programs HOME, but not XDG_DATA_HOME
  mkdir -p "$A"; printf '[Desktop Entry]\nType=Application\nName=Glassbar clock\nComment=The big clock, as on the login screen\nExec=%s\nTryExec=%s\nCategories=Screensaver;\nOnlyShowIn=XFCE;\nNoDisplay=true\n' "$F" "$F" > "$A/glassbar-clock.desktop"
  [ "$(q -p /saver/themes/list 2>/dev/null | tail -1)" = $I ] && [ "$(q -p /saver/mode 2>/dev/null)" = 1 ] && exit 0
  mkdir -p "$G/backup"; [ -f "$G/backup/saver" ] || { q -p /saver/mode 2>/dev/null || echo 0; q -p /saver/themes/list 2>/dev/null | grep '^screensavers-'; } > "$G/backup/saver"
  q -p /saver/themes/list -n -a -t string -s $I; q -p /saver/mode -n -t int -s 1;;
off) rm -f "$A/glassbar-clock.desktop"; [ -f "$G/backup/saver" ] || exit 0
  q -p /saver/mode -n -t int -s "$(head -1 "$G/backup/saver")"; t=$(sed -n 2p "$G/backup/saver"); if [ -n "$t" ]; then q -p /saver/themes/list -n -a -t string -s "$t"; else q -p /saver/themes/list -r; fi; rm -f "$G/backup/saver";;
esac 2>/dev/null; exit 0
