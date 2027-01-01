#!/bin/bash
# Puts the desktop back as it was before glassbar, from ./backup
G=$(dirname "$(realpath "$0")"); C=${XDG_CONFIG_HOME:-$HOME/.config}; B=$G/backup; X=xfce4/xfconf/xfce-perchannel-xml
K=$(python3 "$G/desk.py"); K=${K:-XFCE}; W=; case $K in XFCE) ;; CINNAMON) W=cinnamon;; *) W=others;; esac
[ -e "$B/$([ $W ] && echo ${K,,}.json || echo $X)" ] || { echo "no backup in $B"; exit 1; }
bus(){ gdbus call --session -d org.freedesktop.DBus -o / -m org.freedesktop.DBus.$1 "$2" 2>/dev/null; }
has(){ bus NameHasOwner "$1" | grep -q true; }
[ $W ] || sh "$G/lock/install.sh" --undo   # lock screen, password and keyring prompt
if grep -qs 'Current=glassbar' /etc/sddm.conf /etc/sddm.conf.d/zz-glassbar.conf; then pkexec /bin/sh "$G/login/install.sh" --undo || echo "Login screen left as it is. Later: sudo sh $G/login/install.sh --undo"; fi
has org.glassbar.Shell && gapplication action org.glassbar.Shell quit
rm -f "$C/autostart/glassbar.desktop" "$C/autostart/glassbar-super.desktop" "$C/autostart/glassbar-picom.desktop" "${XDG_DATA_HOME:-$HOME/.local/share}/applications/glassbar-settings.desktop"
python3 "$G/appbuttons.py" --undo; sh "$G/notifyd.sh" --off
D=${XDG_DATA_HOME:-$HOME/.local/share}; rm -f "$D"/{nemo/actions/glassbar-look.nemo_action,kio/servicemenus/glassbar-look.desktop,file-manager/actions/glassbar-look.desktop}; for f in "$D/nautilus/scripts/Quick look" "$C/caja/scripts/Quick look"; do grep -qs glassbar "$f" && rm "$f"; done
python3 - "$C/Thunar" <<'P'   # Space in Thunar
import os, re, sys
for n, f in (('uca.xml', lambda s: re.sub(r'\s*<action>(?:(?!</action>).)*<unique-id>glassbar-look</unique-id>.*?</action>', '', s, flags=re.S)), ('accels.scm', lambda s: ''.join(l for l in s.splitlines(True) if 'glassbar-look' not in l))):
    p = os.path.join(sys.argv[1], n)
    if os.path.exists(p):
        s = open(p, encoding='utf8').read(); t = f(s)
        if t != s: open(p, 'w', encoding='utf8').write(t)
P
[ -f "$C/gtk-3.0/gtk.css" ] && sed -i '/glassbar begin/,/glassbar end/d' "$C/gtk-3.0/gtk.css" && [ ! -f "$B/gtk-3.0/gtk.css" ] && ! grep -q '[^[:space:]]' "$C/gtk-3.0/gtk.css" && rm "$C/gtk-3.0/gtk.css"
if [ -f "$B/face" ]; then cp "$B/face" "$HOME/.face"; fi
if [ $W ]; then python3 "$G/$W.py" off; pkill -u "$(id -u)" -f 'picom --config /dev/null --backend xrender'; pkill -u "$(id -u)" -f 'xcape -e Super_L.Control_L.Escape'
else
if has org.xfce.Panel; then xfce4-panel -q; for i in $(seq 25); do has org.xfce.Panel || break; sleep .2; done; fi
sleep 1
P=$(bus GetConnectionUnixProcessID org.xfce.Xfconf | grep -oE '[0-9]+' | tail -1)
[ -n "$P" ] && kill "$P" && sleep 1   # the settings service would write its own copy over ours. It starts again by itself
mkdir -p "$C/$X"; for f in xfce4-panel xfce4-keyboard-shortcuts xfce4-desktop xfwm4 xsettings xfce4-notifyd xfce4-power-manager; do if [ -f "$B/$X/$f.xml" ]; then cp "$B/$X/$f.xml" "$C/$X/"; else rm -f "$C/$X/$f.xml"; fi; done
(setsid xfce4-panel >/dev/null 2>&1 &)
fi
echo "Your old desktop is back. Log out and in once to finish."
echo "To delete glassbar as well: rm -r '$G' '$HOME/.themes/Glassbar' '$C/glassbar'"
