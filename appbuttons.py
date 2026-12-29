#!/usr/bin/env python3
"""Gives apps that draw their own title bar the Glassbar window buttons.
GTK 3/4 and Firefox get matching styles. Chromium browsers and VS Code switch to the system title bar.
A running Chromium browser is skipped, it would overwrite the change. Safe to run again. usage: appbuttons.py [--undo]"""
import glob, json, os, re, shutil, sys, urllib.parse
H = os.path.expanduser('~'); C = os.environ.get('XDG_CONFIG_HOME') or H + '/.config'; FF = os.environ.get('GLASS_FF') or H + '/.mozilla/firefox'
undo = '--undo' in sys.argv; D = H + '/.themes/Glassbar/buttons'
sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
from buttons import svg, GLYPH as G, TW, TH
import conf; ACC = conf.accent()
STATE = {'': 'active', ':hover': 'prelight', ':backdrop': 'inactive'}
def block(path, css, a='/* glassbar buttons begin */', b='/* glassbar buttons end */'):
    """Replace only our own marked part of a file the user may also edit."""
    old = open(path).read() if os.path.exists(path) else ''
    new = re.sub(r'\n*' + re.escape(a) + '.*?' + re.escape(b) + r'\n?', '\n', old, flags=re.S)
    if not undo: new = new.rstrip('\n') + ('\n\n' if new.strip() else '') + f'{a}\n{css}\n{b}\n'
    if new == old: return
    if undo and not new.strip(): os.path.exists(path) and os.remove(path); return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w') as f: f.write(new)
def save(path, text):
    if not os.path.exists(path + '.before-glassbar'): shutil.copy2(path, path + '.before-glassbar')
    with open(path + '.new', 'w') as f: f.write(text)
    os.chmod(path + '.new', os.stat(path).st_mode & 0o777); os.replace(path + '.new', path)

os.makedirs(D, exist_ok=True)
for n in G:
    for st in STATE.values(): open(f'{D}/{n}-{st}.svg', 'w').write(svg(n, st, ACC))
def gtk(sel, mx):
    r = [f'{sel} {{ background: none; border: none; box-shadow: none; min-width: {TW}px; min-height: {TH}px; padding: 3px 0; margin: 0; }}', f'{sel} image {{ opacity: 0; min-width: 0; min-height: 0; padding: 0; background: none; box-shadow: none; }}']
    for c, n, p in (('minimize', 'minimize', ''), ('maximize', 'maximize', ''), ('maximize', 'restore', mx + ' '), ('close', 'close', '')):
        for st in ('', ':backdrop', ':hover'): r.append(f'{p}{sel}.{c}{st} {{ background: url("file://{D}/{n}-{STATE[st]}.svg") center / {TW}px {TH}px no-repeat; }}')
    return '\n'.join(r)
block(C + '/gtk-3.0/gtk.css', gtk('button.titlebutton', 'window.maximized')); block(C + '/gtk-4.0/gtk.css', gtk('windowcontrols button', 'window.maximized')); print('GTK 3 and 4: done')

# Firefox: takes effect when it restarts
uri = lambda n, st: 'data:image/svg+xml,' + urllib.parse.quote(svg(n, st, ACC))
ff = ['.titlebar-button { appearance: none !important; background: none !important; width: 34px !important; padding: 0 !important; }', '.titlebar-button > .toolbarbutton-icon { opacity: 0 !important; appearance: none !important; }']
for c, n in (('min', 'minimize'), ('max', 'maximize'), ('restore', 'restore'), ('close', 'close')):
    for st in ('', ':-moz-window-inactive', ':hover'): ff.append(f'.titlebar-{c}{st} {{ background: url("{uri(n, STATE[st.replace("-moz-window-inactive", "backdrop")])}") center / {TW}px {TH}px no-repeat !important; }}')
for p in glob.glob(FF + '/*/prefs.js'):
    p = os.path.dirname(p); block(p + '/chrome/userChrome.css', '\n'.join(ff)); block(p + '/user.js', 'user_pref("toolkit.legacyUserProfileCustomizations.stylesheets", true);\nuser_pref("browser.tabs.inTitlebar", 1);'); print('Firefox:', os.path.basename(p))

# Chromium family: "Use system title bar and borders"
for d in ('google-chrome', 'BraveSoftware/Brave-Browser', 'chromium', 'microsoft-edge', 'vivaldi'):
    prefs = glob.glob(f'{C}/{d}/Default/Preferences') + glob.glob(f'{C}/{d}/Profile */Preferences')
    if not prefs: continue
    lock = f'{C}/{d}/SingletonLock'
    if os.path.islink(lock) and os.path.exists('/proc/' + os.readlink(lock).rsplit('-', 1)[-1]): print(d + ': running, skipped'); continue
    for p in prefs:
        j = json.load(open(p)); b = j.setdefault('browser', {})
        if b.get('custom_chrome_frame', True) == undo: continue
        b['custom_chrome_frame'] = undo; save(p, json.dumps(j, separators=(',', ':'), ensure_ascii=False))
    print(d + ': done')

# VS Code: plain text edit, the file may hold comments
p = C + '/Code/User/settings.json'
if os.path.exists(p):
    t = open(p).read(); line = '"window.titleBarStyle": "native"'; m = re.search(r'"window\.titleBarStyle"\s*:\s*"\w+"', t)
    if undo: n = re.sub(r'\n\s*' + re.escape(line) + ',?', '', t) if m else t
    elif m: n = t[:m.start()] + line + t[m.end():]
    else: n = re.sub(r'\{', '{\n    ' + line + (',' if re.search(r'\{\s*"|\{\s*//', t) else ''), t, count=1)
    if n != t: save(p, n)
    print('VS Code: done')
