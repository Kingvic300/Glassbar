#!/bin/sh
# Lock screen look, password prompt and keyring prompt. No root needed.
# usage: install.sh [--undo] [lock|ask]   (without a word: both)
A="${XDG_CONFIG_HOME:-$HOME/.config}/autostart"; V="${XDG_DATA_HOME:-$HOME/.local/share}/dbus-1/services"; G=$(dirname "$(dirname "$(readlink -f "$0")")"); L=$G/lock; R=/org/xfce/screensaver/xfce4-screensaver-dialog
undo=; [ "$1" = --undo ] && { undo=1; shift; }; what=${1:-lock ask}
reload(){ dbus-send --session --dest=org.freedesktop.DBus / org.freedesktop.DBus.ReloadConfig 2>/dev/null; }
polkit(){ for f in /etc/xdg/autostart/*olkit*.desktop /etc/xdg/autostart/*olicykit*.desktop /etc/xdg/autostart/lxqt-policykit*.desktop; do [ -f "$f" ] && ! grep -q '^OnlyShowIn=.*KDE' "$f" && echo "$f"; done | sort -u; }
for w in $what; do case $w in
lock)
  if [ $undo ]; then grep -qs glassbar "$A/xfce4-screensaver.desktop" && rm "$A/xfce4-screensaver.desktop"; sh "$L/saver.sh" off; echo "Lock screen: the old look is back from the next login."; continue; fi
  why=$(python3 "$L/build.py" --check 2>&1) || { echo "Lock screen: left as it is ($why)."; continue; }
  mkdir -p "$A"; cat > "$A/xfce4-screensaver.desktop" <<D
[Desktop Entry]
Type=Application
Name=Xfce Screensaver (glassbar look)
Exec=env G_RESOURCE_OVERLAYS=$R.ui=$L/dialog.ui:$R.css=$L/dialog.css XDG_CONFIG_HOME=$L/config xfce4-screensaver
OnlyShowIn=XFCE;
D
  sh "$L/saver.sh" on || true   # the big clock, if its starter is in the system folder
  echo "Lock screen: new look from the next login.";;
ask)
  if [ $undo ]; then grep -ls glassbar "$A"/*.desktop 2>/dev/null | while read -r f; do grep -q askpass.py "$f" && rm "$f"; done; for n in System Private; do grep -qs glassbar "$V/org.gnome.keyring.${n}Prompter.service" && rm "$V/org.gnome.keyring.${n}Prompter.service"; done; reload; echo "Password prompts: the old ones are back from the next login."; continue; fi
  if python3 -c "import gi; gi.require_version('PolkitAgent', '1.0'); from gi.repository import PolkitAgent" 2>/dev/null; then
    mkdir -p "$A"; first=1; polkit > "$L/.agents"; [ -s "$L/.agents" ] || echo "$A/glassbar-askpass.desktop" > "$L/.agents"
    while read -r f; do   # ours runs first, the stock one takes over if ours stops. Further agents are switched off, only one can answer
      old=$(sed -n 's/^Exec=//p' "$f" 2>/dev/null | head -1)
      { echo "[Desktop Entry]"; echo Type=Application; echo "Name=Password prompt (glassbar look)"; echo "Comment=Falls back to the stock prompt if ours stops"
        echo "Exec=sh -c \"python3 $G/askpass.py${old:+; exec $old}\""; echo "OnlyShowIn=XFCE;"; [ $first ] || echo Hidden=true; } > "$A/$(basename "$f")"; first=
    done < "$L/.agents"; rm -f "$L/.agents"; echo "Password prompt: new look from the next login."
  else echo "Password prompt: left as it is (polkit for Python is missing)."; fi
  if ls /usr/share/dbus-1/services/org.gnome.keyring.SystemPrompter.service >/dev/null 2>&1; then
    mkdir -p "$V"; for n in System Private; do printf '[D-BUS Service]\nName=org.gnome.keyring.%sPrompter\nExec=%s %s/keyask.py org.gnome.keyring.%sPrompter\n' $n "$(command -v python3)" "$G" $n > "$V/org.gnome.keyring.${n}Prompter.service"; done; reload; echo "Keyring prompt: new look now."
  fi;;
esac; done
