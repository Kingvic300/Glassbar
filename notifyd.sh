#!/bin/sh
# Who shows notifications. notifyd.sh --on: glassbar, from the next login. --off: the program from before.
# Without a word it is started by the session bus when an app has something to say and nobody answers: glassbar gets time to start, else the old program does it.
G=$(dirname "$(readlink -f "$0")"); A="${XDG_CONFIG_HOME:-$HOME/.config}/autostart/xfce4-notifyd.desktop"; [ "$2" = LXQT ] && A=${A%/*}/lxqt-notifications.desktop; [ "$2" = MATE ] && A=${A%/*}/mate-notification-daemon.desktop; D="${XDG_DATA_HOME:-$HOME/.local/share}/dbus-1/services"; V=$D/org.freedesktop.Notifications.service; N=org.freedesktop.Notifications
ask(){ gdbus call --session -d org.freedesktop.DBus -o / -m org.freedesktop.DBus."$@" 2>/dev/null; }
case "$1" in
--on) mkdir -p "$D" "$(dirname "$A")"
  [ -f "$A" ] && ! grep -q glassbar "$A" && exit 0   # their own choice
  printf '[Desktop Entry]\nType=Application\nName=Notification Daemon (glassbar shows them)\nHidden=true\n' > "$A"
  printf '[D-BUS Service]\nName=%s\nExec=/bin/sh %s\n' $N "$G/notifyd.sh" > "$V"; ask ReloadConfig >/dev/null;;
--off) for A in "${A%/*}/xfce4-notifyd.desktop" "${A%/*}/lxqt-notifications.desktop" "${A%/*}/mate-notification-daemon.desktop"; do grep -qs glassbar "$A" && rm "$A"; done; grep -qs notifyd.sh "$V" && rm "$V"; ask ReloadConfig >/dev/null;;
*) n=0; while [ $n -lt 60 ]; do
    ask NameHasOwner $N | grep -q true && exit 0
    [ $n -gt 24 ] && ! pgrep -u "$(id -u)" -f glassbar/glassbar.py >/dev/null && break   # not coming
    n=$((n+1)); sleep .25; done
  for f in /usr/lib/*/xfce4/notifyd/xfce4-notifyd /usr/lib/xfce4/notifyd/xfce4-notifyd /usr/lib64/xfce4/notifyd/xfce4-notifyd /usr/libexec/xfce4/notifyd/xfce4-notifyd /usr/lib/mate-notification-daemon/mate-notification-daemon /usr/lib/*/mate-notification-daemon /usr/libexec/mate-notification-daemon /usr/bin/lxqt-notificationd; do [ -x "$f" ] && exec "$f"; done;;
esac
