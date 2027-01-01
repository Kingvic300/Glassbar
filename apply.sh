#!/bin/bash
# Applies the glassbar desktop look to the running session. Undo with restore.sh.
G=$(dirname "$(realpath "$0")"); C=${XDG_CONFIG_HOME:-$HOME/.config}
q(){ xfconf-query -c "$@"; }
setp(){ xfconf-query -c "$1" -p "$2" -n -t "$3" -s "$4"; }
PY=$(command -v python3)
K=$("$PY" "$G/desk.py"); K=${K:-XFCE}; W=; case $K in XFCE) ;; CINNAMON) W=cinnamon;; *) W=others;; esac   # W: who sets it up, empty for XFCE
J=$G/backup/${K,,}.json
has(){ gdbus call --session -d org.freedesktop.DBus -o / -m org.freedesktop.DBus.NameHasOwner "$1" | grep -q true; }
# keep what was there, once. restore.sh reads it
X=xfce4/xfconf/xfce-perchannel-xml; mkdir -p "$G/backup"
if [ $W ] && [ ! -f "$J" ]; then   # cinnamon.py and others.py write the settings down, one by one
  mkdir -p "$G/backup/gtk-3.0"; [ -f "$G/backup/gtk-3.0/gtk.css" ] || { [ -f "$C/gtk-3.0/gtk.css" ] && sed '/glassbar begin/,/glassbar end/d' "$C/gtk-3.0/gtk.css" > "$G/backup/gtk-3.0/gtk.css"; }; echo "Your old settings are kept in $G/backup"
elif [ ! $W ] && [ ! -d "$G/backup/$X" ]; then
  mkdir -p "$G/backup/$X" "$G/backup/gtk-3.0"
  for f in xfce4-panel xfce4-keyboard-shortcuts xfce4-desktop xfwm4 xsettings xfce4-notifyd xfce4-power-manager; do [ -f "$C/$X/$f.xml" ] && cp "$C/$X/$f.xml" "$G/backup/$X/"; done
  [ -f "$C/gtk-3.0/gtk.css" ] && cp "$C/gtk-3.0/gtk.css" "$G/backup/gtk-3.0/"; echo "Kept your old settings in $G/backup"
fi
[ -d "$G/theme" ] && { mkdir -p "$HOME/.themes/Glassbar"; cp -r "$G/theme/." "$HOME/.themes/Glassbar/"; }
WALL=$("$PY" -c "import sys; sys.dont_write_bytecode = True; sys.path.insert(0, '$G'); import conf, os; w = conf.load().get('wallpaper'); print(w if w and os.path.exists(w) else '$G/wallpaper.png')")
if [ $W ]; then
# panel, level display, hot corners, and the wallpaper on every screen
"$PY" "$G/$W.py" on; "$PY" -c "import sys; sys.dont_write_bytecode = True; sys.path.insert(0, '$G'); import desk; desk.set_wallpaper(sys.argv[1])" "$WALL"
else
# wallpaper on every connected screen
for m in $(LC_ALL=C xrandr | awk '/ connected/{print $1}'); do
  for w in 0 1 2 3; do setp xfce4-desktop "/backdrop/screen0/monitor$m/workspace$w/last-image" string "$WALL"; setp xfce4-desktop "/backdrop/screen0/monitor$m/workspace$w/image-style" int 5; done
done
# the XFCE panel only holds app tray icons, glassbar shows it on right-click of the ^ button
if has org.xfce.Panel; then xfce4-panel -q; for i in $(seq 25); do has org.xfce.Panel || break; sleep .2; done; fi   # -q hangs when no panel runs
P=/panels/panel-1
L=$(q xfce4-panel -lv 2>/dev/null)
tray=$(sed -nE 's@^/plugins/plugin-([0-9]+)[[:space:]]+systray$@\1@p' <<<"$L" | head -1); [ -n "$tray" ] || { tray=901; setp xfce4-panel /plugins/plugin-901 string systray; }
vpn=$(sed -nE 's@^/plugins/plugin-([0-9]+)/command[[:space:]]+.*genmon-vpnip.*@\1@p' <<<"$L" | head -1)   # Kali's VPN address
q xfce4-panel -p /panels -a -n -t int -s 1
q xfce4-panel -p $P/plugin-ids -a -n -t int -s "$tray" ${vpn:+-t int -s "$vpn"}
setp xfce4-panel $P/position string "${PANEL_POS:-p=4;x=0;y=0}"
setp xfce4-panel $P/length double 1; setp xfce4-panel $P/length-adjust bool true
setp xfce4-panel $P/size uint 40; setp xfce4-panel $P/icon-size uint 18
setp xfce4-panel $P/autohide-behavior uint 0; setp xfce4-panel $P/enable-struts bool false
setp xfce4-panel $P/background-style uint 1
q xfce4-panel -p $P/background-rgba -a -n -t double -s .035 -t double -s .035 -t double -s .04 -t double -s .8
fi
# panel style, in a marked block
mkdir -p "$C/gtk-3.0"; touch "$C/gtk-3.0/gtk.css"; sed -i '/glassbar begin/,/glassbar end/d' "$C/gtk-3.0/gtk.css"
cat >> "$C/gtk-3.0/gtk.css" <<'D'

/* glassbar begin */
#XfcePanelWindow { border-radius: 10px; border: 1px solid rgba(255,255,255,.15); }
.xfce4-panel button { background: transparent; border: none; box-shadow: none; border-radius: 6px; }
.xfce4-panel button:hover { background: rgba(255,255,255,.10); }
/* right-click menus and tooltips in every GTK 3 app */
window.popup, window.background.popup { background-color: transparent; }
menu, .menu, .context-menu { background-color: transparent; background-image: linear-gradient(to bottom right, rgba(46,46,48,.95), rgba(14,14,15,.95) 45%, rgba(26,26,28,.95)); border: 1px solid rgba(255,255,255,.26); border-radius: 13px; padding: 5px; }
menu > menuitem { border-radius: 6px; } menu > menuitem:hover { background-color: rgba(255,255,255,.13); background-image: none; }
/* a light theme has dark letters, they would not show on black */
menu > menuitem, menu > menuitem > *, tooltip * { color: #f2f2f2; } menu > menuitem:disabled, menu > menuitem:disabled > * { color: rgba(255,255,255,.45); }
menu > separator { background-color: rgba(255,255,255,.13); }
tooltip, tooltip.background { background-color: rgba(20,20,21,.95); background-image: none; border: 1px solid rgba(255,255,255,.18); border-radius: 8px; }
/* glassbar end */
D
[ $K != MATE ] && [ $K != LXQT ] || sh "$G/notifyd.sh" --on $K
if [ ! $W ]; then
(setsid xfce4-panel >/dev/null 2>&1 &)
# glassbar shows notifications from the next login, XFCE's own program stays as the spare one. It shows the brightness level too
sh "$G/notifyd.sh" --on
setp xfce4-notifyd /theme string Glassbar
setp xfce4-notifyd /initial-opacity double 1
setp xfce4-power-manager /xfce4-power-manager/show-brightness-popup bool false
# window buttons
setp xfwm4 /general/theme string Glassbar
setp xfwm4 /general/button_layout string 'O|HMC'
setp xfwm4 /general/show_dock_shadow bool false   # it leaves pale square corners around the round bars
setp xsettings /Gtk/DecorationLayout string 'menu:minimize,maximize,close'
fi
# shortcuts
bash "$G/keys.sh"
# colour, window buttons, and apps that draw their own title bar
"$PY" "$G/look.py"
# the desktops this was set up on, glassbar starts only there
ON=; [ -d "$G/backup/$X" ] && ON='XFCE;'; for p in cinnamon:X-Cinnamon gnome:GNOME budgie:Budgie kde:KDE mate:MATE lxqt:LXQt; do [ -f "$G/backup/${p%:*}.json" ] && ON="$ON${p#*:};"; done
[ -f "$C/autostart/glassbar-super.desktop" ] && sed -i "s/^OnlyShowIn=.*/OnlyShowIn=$ON/" "$C/autostart/glassbar-super.desktop"
# a tap on Super opens Start. xcape turns the tap into Ctrl+Escape, Super+key stays free
if ! grep -lqs xcape /etc/xdg/autostart/*.desktop "$C"/autostart/*.desktop && command -v xcape >/dev/null; then
  mkdir -p "$C/autostart"; printf '[Desktop Entry]\nType=Application\nName=Super key opens Start (glassbar)\nExec=xcape -e "Super_L=Control_L|Escape"\nOnlyShowIn=%s\n' "$ON" > "$C/autostart/glassbar-super.desktop"; xcape -e 'Super_L=Control_L|Escape'
fi
# the settings app
A="${XDG_DATA_HOME:-$HOME/.local/share}/applications"; mkdir -p "$A"; cat > "$A/glassbar-settings.desktop" <<D
[Desktop Entry]
Type=Application
Name=Glassbar Settings
Comment=Your picture, colour, glass, wallpaper, dock, widgets, login and lock screen
Exec=$PY $G/glassbar.py --settings
Icon=preferences-desktop-theme
Categories=Settings;DesktopSettings;
Keywords=avatar;picture;login;theme;wallpaper;dock;accent;
StartupWMClass=glassbar-settings
D
# LXQt has nothing that draws see-through windows
if [ $K = LXQT ] && command -v picom >/dev/null && ! grep -lqsE 'picom|compton' "$C"/autostart/*.desktop; then
  printf '[Desktop Entry]\nType=Application\nName=See-through windows (glassbar)\nExec=picom --config /dev/null --backend xrender\nOnlyShowIn=LXQt;\n' > "$C/autostart/glassbar-picom.desktop"; pgrep -u "$(id -u)" -x picom >/dev/null || (setsid picom --config /dev/null --backend xrender >/dev/null 2>&1 &)
fi
# start now and at login
mkdir -p "$C/autostart"
cat > "$C/autostart/glassbar.desktop" <<D
[Desktop Entry]
Type=Application
Name=glassbar
Comment=Dock, start menu, search and quick settings
Exec=sh -c "python3 $G/appbuttons.py; exec sh $G/run.sh"
OnlyShowIn=$ON
D
has org.glassbar.Shell || (setsid sh "$G/run.sh" >"${XDG_RUNTIME_DIR:-/tmp}/glassbar.log" 2>&1 &)
