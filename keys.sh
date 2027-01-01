#!/bin/bash
# Puts the shortcuts in. --new: only keys that nobody uses yet, for an update. --list: only say them, cinnamon.py and others.py do the rest there.
G=$(dirname "$(realpath "$0")"); K=xfce4-keyboard-shortcuts; NEW=$1
if [ "$NEW" != --list ]; then
  case $(python3 "$G/desk.py") in XFCE|"") ;; CINNAMON) bash "$0" --list | python3 "$G/cinnamon.py" keys $NEW; exit;; *) bash "$0" --list | python3 "$G/others.py" keys $NEW; exit;; esac
fi
had(){ xfconf-query -c $K -p "$1" >/dev/null 2>&1; }
run(){ [ "$NEW" = --list ] && { echo "$1 $2"; return; }; [ -n "$NEW" ] && { had "/commands/custom/$1" || had "/xfwm4/custom/$1"; } && return; xfconf-query -c $K -p "/commands/custom/$1" -n -t string -s "gapplication action org.glassbar.Shell $2"; }
free(){ [ -n "$NEW" ] || xfconf-query -c $K -p "/xfwm4/custom/$1" -r 2>/dev/null; }   # the window manager had it
[ -n "$NEW" ] || xfconf-query -c $K -p /commands/custom/Super_L -r 2>/dev/null
# a Super tap arrives as Ctrl+Escape through xcape, binding Super_L too would fire twice
run '<Primary>Escape' start; run '<Alt>F1' start
run '<Super>space' search; run '<Super>a' quick; run '<Super>v' clipboard; run '<Super>period' emoji; run '<Super>n' notifications; run '<Super>slash' keys
run '<Super>m' memory; run '<Super>c' timetable; run '<Shift><Super>m' cool; run '<Super>u' usage
run '<Shift><Super>s' study; run '<Super>h' voice; run '<Shift><Super>v' snippets
# window tiles. Super+arrows were the window manager's own halves, ours leave a gap and ask for the other half
for k in Left Right Tab; do free "<Super>$k"; done
run '<Super>Left' left; run '<Super>Right' right; run '<Super>Tab' overview
run '<Super>b' backgrounds; run '<Shift><Super>b' nextbackground; run '<Super>z' tiles; run '<Shift><Super>z' tileall
run Print shot; run '<Shift><Super>r' record; run '<Shift><Super>f' focus; run '<Super>s' layouts
for n in 1 2 3 4 5 6 7 8 9; do run "<Super>$n" "app$n"; done
# Alt+Tab moves from xfwm4 to glassbar
free '<Alt>Tab'; free '<Alt><Shift>Tab'; [ -n "$NEW" ] || sleep .5
run '<Alt>grave' window; run '<Alt>Tab' next; run '<Alt><Shift>Tab' previous; run '<Alt><Shift>ISO_Left_Tab' previous
exit 0
