#!/bin/bash
# Builds the file to share, without anything personal. usage: pack.sh [folder]
G=$(dirname "$(realpath "$0")"); O=${1:-$PWD}; T=$(mktemp -d); trap 'rm -r "$T"' EXIT; D=$T/glassbar; mkdir -p "$D/lock" "$D/login"
cd "$G" && cp glassbar.py desk.py cinnamon.py others.py grab.py care.py near.py classes.py phone.py iphone.py cool.py usage.py exams.py study.py helpers.py keywatch.py finder.py update.py backup.py extras.py notes.py widgets.py tiles.py walls.py overview.py shots.py agenda.py quicklook.py ambient.py layouts.py lyrics.py settings.py pics.py look.py conf.py askpass.py keyask.py buttons.py appbuttons.py wallpaper.py wallpaper.png logo.svg notifyd.sh apply.sh restore.sh install.sh pack.sh keys.sh run.sh VERSION README.md LICENSE "$D/" && cp lock/{build.py,clock.py,clock.ttf,saver.sh,blur.png,go.svg,go-light.svg,show.svg,back.svg,keyboard.svg,install.sh} "$D/lock/" && cp -r login/theme login/install.sh "$D/login/" && cp -r docs gnome "$D/" && mkdir "$D/theme" && cp -r ~/.themes/Glassbar/{xfwm4,xfce-notify-4.0,COPYING} "$D/theme/" || exit 1
python3 - "$D" <<'P' || exit 1
import re, sys; sys.dont_write_bytecode = True; sys.path.insert(0, sys.argv[1]); import buttons   # shipped in the default colour
buttons.theme(sys.argv[1] + '/theme/xfwm4'); p = sys.argv[1] + '/theme/xfce-notify-4.0/gtk.css'; t = open(p).read()
open(p, 'w').write(re.sub(r'(button:hover \{ background: |progress \{ background: )#[0-9a-fA-F]{6}', lambda m: m[1] + buttons.ACCENT, t))
P
printf 'mine/\nbackup/\n__pycache__/\nlock/config/\nlock/dialog.*\nlock/face.png\nlock/logo.png\n*.pyc\n' > "$D/.gitignore"
find "$D" -name '__pycache__' -prune -exec rm -r {} +; find "$D" -type f -exec chmod 644 {} +; chmod 755 "$D"/*.sh
me=$(getent passwd "$(id -u)" | cut -d: -f5 | cut -d, -f1); bad=$(for w in "$(id -un)" "$me" $me "$(git config --global user.email)" "/home""/"; do [ ${#w} -gt 3 ] && grep -rlaiF -- "$w" "$D"; done | grep -vE "/(README|SETUP).md$|/glassbar/update.py$"; grep -hiv "github.com/\|REPO = " "$D/README.md" "$D/docs/SETUP.md" "$D/update.py" | grep -qiF -- "$(id -un)" && echo "README.md, docs/SETUP.md or update.py")
[ -z "$bad" ] || { echo "Stopped, personal traces in:"; echo "$bad" | sort -u; exit 1; }
tar --owner=0 --group=0 --numeric-owner --sort=name -C "$T" -czf "$O/glassbar.tar.gz" glassbar && ls -lh "$O/glassbar.tar.gz" | awk '{print $5, $9}'
