#!/bin/bash
# Installs glassbar for the user who runs it. Needs X11 with XFCE, Cinnamon, GNOME, Budgie, KDE Plasma, MATE or LXQt. Run it again to update, your settings stay.
# usage: ./install.sh [--yes] [--no-apply]
S=$(dirname "$(realpath "$0")"); G=${XDG_DATA_HOME:-$HOME/.local/share}/glassbar; yes=; apply=1
for a; do case $a in --yes) yes=1;; --no-apply) apply=;; *) sed -n 2,3p "$0"; exit 1;; esac; done
die(){ echo "$1" >&2; exit 1; }
K=$(python3 "$S/desk.py" 2>/dev/null)
[ "$(id -u)" != 0 ] || die "Run this as yourself, not as root. It asks for your password when it needs it."
if [ $apply ]; then
  [ -n "$DISPLAY" ] || die "Run this inside your desktop."
  [ "$K" ] || die "This is made for XFCE, Cinnamon, GNOME, Budgie, KDE Plasma, MATE and LXQt. You are on ${XDG_CURRENT_DESKTOP:-something else}."
  [ "${XDG_SESSION_TYPE:-x11}" != wayland ] || die "This needs an X11 session, yours is Wayland. Log out and pick the one that says X11 or Xorg at the login screen. Is there none? GNOME 50 and Budgie 10.10 dropped it: install XFCE, Cinnamon or MATE beside it."
fi
case $K in XFCE|CINNAMON|"") ;; *) echo "Support for this desktop is new and not tested much yet. Your old settings are kept. The way back: bash $G/restore.sh"; if [ $apply ] && [ ! $yes ]; then read -rp "Go on? [Y/n] " a; [[ -z $a || $a == [yY]* ]] || die "Nothing changed."; fi;; esac
py(){ python3 -c "$1" >/dev/null 2>&1; }
miss(){ m=; py "import cairo, numpy, PIL" && py "import gi; [gi.require_version(*x) for x in (('Gtk','3.0'),('Wnck','3.0'),('GdkX11','3.0'),('PolkitAgent','1.0'))]; from gi.repository import Gtk, Wnck, GdkX11, PolkitAgent; import gi._gi_cairo" || m=python
  for c in xdotool xrandr pactl gapplication gdbus gresource $([ "${K:-XFCE}" = XFCE ] && echo xfconf-query || echo gsettings) $([ "$K" = LXQT ] && echo picom); do command -v $c >/dev/null || m="$m $c"; done; echo $m; }
python3 -c 'import sys; sys.exit(sys.version_info < (3, 9))' 2>/dev/null || die "Python 3.9 or newer is needed."
if [ -n "$(miss)" ] || ! command -v xcape >/dev/null; then
  if command -v apt-get >/dev/null; then I="apt-get install -y"; L="python3-gi python3-gi-cairo python3-cairo python3-numpy python3-pil gir1.2-gtk-3.0 gir1.2-wnck-3.0 gir1.2-polkit-1.0 libglib2.0-bin xdotool x11-xserver-utils pulseaudio-utils xfconf"; O="xcape fonts-open-sans unicode-data power-profiles-daemon"; has(){ apt-cache show "$1" >/dev/null 2>&1; }
  elif command -v dnf >/dev/null; then I="dnf install -y"; L="python3-gobject python3-cairo python3-numpy python3-pillow gtk3 libwnck3 polkit-libs glib2 glib2-devel xdotool xrandr pulseaudio-utils xfconf"; O="xcape open-sans-fonts unicode-emoji"; has(){ dnf -q info "$1" >/dev/null 2>&1; }
  elif command -v pacman >/dev/null; then I="pacman -S --needed --noconfirm"; L="python-gobject python-cairo python-numpy python-pillow gtk3 libwnck3 polkit glib2 glib2-devel xdotool xorg-xrandr libpulse xfconf"; O="xcape ttf-opensans unicode-emoji"; has(){ pacman -Si "$1" >/dev/null 2>&1; }
  else die "Missing: $(miss). Install Python packages gi, cairo, numpy, Pillow, plus Wnck 3, polkit, xdotool, xrandr and pactl with your package manager, then run this again."; fi
  [ "${K:-XFCE}" = XFCE ] || L=${L% xfconf}   # last in every list
  [ "$K" = LXQT ] && L="$L picom"
  for p in $O; do has "$p" && L="$L $p"; done
  if [ -n "$(miss)" ] || [[ $L == *xcape* ]]; then
    echo "This needs a few packages from your system:"; echo "  sudo $I $L"
    if [ ! $yes ]; then read -rp "Install them now? [Y/n] " a; [[ -z $a || $a == [yY]* ]] || die "Nothing changed."; fi
    sudo $I $L || { [ -z "$(miss)" ] || die "Installing the packages failed. Nothing else changed."; }
    [ -z "$(miss)" ] || die "Still missing: $(miss). Nothing else changed."
  fi
fi
if [ "$S" != "$(realpath -m "$G")" ]; then
  [ $apply ] && gdbus call --session -d org.freedesktop.DBus -o / -m org.freedesktop.DBus.NameHasOwner org.glassbar.Shell 2>/dev/null | grep -q true && { gapplication action org.glassbar.Shell quit; sleep 1.5; }
  mkdir -p "$G"; (cd "$S" && tar --exclude=./.git -cf - .) | tar -xf - -C "$G"   # mine/ and backup/ are never part of the package, so yours survive an update
fi
[ $apply ] || { echo "Copied to $G. Start it with: bash $G/apply.sh"; exit 0; }
bash "$G/apply.sh"; [ "$K" != XFCE ] || sh "$G/lock/install.sh"   # the others have their own lock screen and password prompts
[ "$K" != GNOME ] || echo "Log out and in once: GNOME puts its top bar away only then."
command -v xcape >/dev/null || echo "No xcape here: open Start with Alt+F1 or the button, a tap on Super stays free."
echo; echo "Installed. Open \"Glassbar Settings\" for your picture, colour and login screen. The way back is in there too, under \"This desktop\"."
sleep 2; (setsid python3 "$G/glassbar.py" --settings >/dev/null 2>&1 &)
