#!/usr/bin/env python3
"""GNOME, Budgie, KDE Plasma, MATE and LXQt: what apply.sh, keys.sh and restore.sh need there. What was there before is kept in backup/ first.
usage: others.py on|off, or: others.py keys with lines like "<Super>a quick" on the standard input. The keys are taken by glassbar itself (grab.py), here the desktop only lets go of them"""
import glob, json, os, re, shutil, subprocess, sys, time
sys.dont_write_bytecode = True
from gi.repository import Gio, GLib
import desk
from cinnamon import Kept, has, settings, norm, strv
from desk import KIND, CONFIG, HERE, ask, call, ini, read
B = HERE + '/backup'; KEPT = f'{B}/{KIND.lower()}.json'
text, yes = lambda s: GLib.Variant('s', s), lambda b: GLib.Variant('b', b)
def files(k, *names):
    """Keeps whole files, once. None: it was not there."""
    for f in names: k.d.setdefault('files', {}).setdefault(f, read(f'{CONFIG}/{f}') if os.path.exists(f'{CONFIG}/{f}') else None)
    k.save()
def files_back(k):
    for f, t in k.d.get('files', {}).items():
        p = f'{CONFIG}/{f}'
        if t is None: os.path.exists(p) and os.remove(p)
        else:
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, 'w', encoding='utf8', errors='surrogateescape') as h: h.write(t)
def let_go(k, schemas, ask_, spare=()):
    """Takes our keys out of every shortcut in these settings."""
    for sc in schemas:
        o = Gio.SettingsSchemaSource.get_default().lookup(sc, True)
        for key in o.list_keys() if o and o.get_path() else ():
            v = settings(sc).get_value(key); t = v.get_type_string()
            if t == 'as' and key not in spare: l = v.unpack(); left = [b for b in l if norm(b) not in ask_]; left != l and k.set(sc, key, strv(left))
            elif t == 's' and v.unpack() and norm(v.unpack()) in ask_ and ('<' in v.unpack() or key in ('screenshot', 'help')): k.set(sc, key, text('disabled' if KIND == 'MATE' else ''))

# ---------- GNOME and Budgie ----------
ID = 'glassbar@glassbar.org'; EXT = (os.environ.get('XDG_DATA_HOME') or os.path.expanduser('~/.local/share')) + '/gnome-shell/extensions/' + ID; GS = 'org.gnome.shell'
DOCKS = 'ubuntu-dock@ubuntu.com', 'dash-to-dock@micxgx.gmail.com', 'dash-to-panel@jderose9.github.com'
def extension():
    """GNOME 45 changed how extensions are written, the file is put together for the one that is here."""
    m = re.search(r'(\d+)', ask('gnome-shell', '--version')); n = int(m[1]) if m else 45; body = read(HERE + '/gnome/body.js'); os.makedirs(EXT, exist_ok=True)
    if n >= 45: js = "import Gio from 'gi://Gio';\nimport Meta from 'gi://Meta';\nimport * as Main from 'resource:///org/gnome/shell/ui/main.js';\n\n" + body + '\nexport default Away;\n'
    else: js = 'const {Gio, Meta} = imports.gi;\nconst Main = imports.ui.main;\n\n' + body + '\nfunction init() { return new Away(); }\n'
    with open(EXT + '/extension.js', 'w') as h: h.write(js)
    with open(EXT + '/metadata.json', 'w') as h: json.dump({'uuid': ID, 'name': 'Glassbar', 'description': "Puts the top bar away while glassbar is there.", 'shell-version': [str(n)], 'url': 'https://github.com/Kingvic300/Glassbar'}, h, indent=1)
def gnome_on(k):
    extension(); s = settings(GS); off = s.get_strv('disabled-extensions')
    k.set(GS, 'enabled-extensions', strv([e for e in s.get_strv('enabled-extensions') if e != ID] + [ID])); k.set(GS, 'disabled-extensions', strv([e for e in off if e != ID] + [d for d in DOCKS if d not in off])); k.set(GS, 'disable-user-extensions', yes(False))
    k.set('org.gnome.desktop.interface', 'enable-hot-corners', yes(False))
def common_gnome(k):
    k.set('org.gnome.mutter', 'overlay-key', text(''))   # a tap on Super opens our Start
    k.set('org.gnome.desktop.wm.preferences', 'button-layout', text('appmenu:minimize,maximize,close'))
    k.keep('org.gnome.desktop.background', 'picture-uri', 'picture-uri-dark', 'picture-options'); k.keep('org.gnome.desktop.notifications', 'show-banners')
def gnome_keys(k, want):
    o = Gio.SettingsSchemaSource.get_default(); every = [s for s in o.list_schemas(True)[0] if s.startswith(('org.gnome.desktop.wm.keybindings', 'org.gnome.shell.keybindings', 'org.gnome.mutter', 'org.gnome.settings-daemon.plugins.media-keys', 'org.buddiesofbudgie.settings-daemon.plugins.media-keys', 'com.solus-project.budgie-wm', 'org.gnome.shell.extensions.tiling', 'org.gnome.shell.extensions.dash-to'))]
    let_go(k, every, want, ('custom-keybindings',))
    for mk in ('org.gnome.settings-daemon.plugins.media-keys', 'org.buddiesofbudgie.settings-daemon.plugins.media-keys'):   # their own ones
        for p in settings(mk).get_strv('custom-keybindings') if has(mk, 'custom-keybindings') else ():
            b = settings(mk + '.custom-keybinding', p).get_string('binding')
            if b and norm(b) in want: k.set(mk + '.custom-keybinding', 'binding', text(''), p)
# Budgie: its panels are kept as they are, but out of sight until the mouse touches their edge
BP = 'com.solus-project.budgie-panel'
def budgie_on(k):
    for p in settings(BP).get_strv('panels') if has(BP, 'panels') else (): k.set(BP + '.panel', 'autohide', text('automatic'), f'/com/solus-project/budgie-panel/panels/{{{p}}}/')

# ---------- MATE ----------
MP, MO = 'org.mate.panel', '/org/mate/panel/'
def mate_on(k):
    s = settings(MP); t, o = 'glassbar', 'glassbar-tray'
    if t not in s.get_strv('toplevel-id-list'):
        p, q = f'{MO}toplevels/{t}/', f'{MO}objects/{o}/'
        for key, v in (('orientation', text('top')), ('expand', yes(False)), ('size', GLib.Variant('i', 34)), ('auto-hide', yes(False)), ('enable-buttons', yes(False)), ('y', GLib.Variant('i', 300)), ('x', GLib.Variant('i', 300)), ('name', text('Glassbar'))): k.set(MP + '.toplevel', key, v, p)
        for key, v in (('object-type', text('applet')), ('toplevel-id', text(t)), ('applet-iid', text('NotificationAreaAppletFactory::NotificationArea')), ('position', GLib.Variant('i', 0))): k.set(MP + '.object', key, v, q)
        k.set(MP, 'object-id-list', strv([o])); k.set(MP, 'toplevel-id-list', strv([t]))
    k.set('org.mate.Marco.general', 'compositing-manager', yes(True)); k.set('org.mate.background', 'show-desktop-icons', settings('org.mate.background').get_value('show-desktop-icons'))
    k.keep('org.mate.background', 'picture-filename', 'picture-options'); k.keep('org.mate.NotificationDaemon', 'do-not-disturb')
def mate_keys(k, want):
    let_go(k, ('org.mate.Marco.global-keybindings', 'org.mate.Marco.window-keybindings', 'org.mate.SettingsDaemon.plugins.media-keys'), want)
    for sc in ('org.mate.Marco.general', 'org.mate.mutter'): has(sc, 'overlay-key') and k.set(sc, 'overlay-key', text(''))
    for d in [x for x in ask('dconf', 'list', '/org/mate/desktop/keybindings/').split() if x.endswith('/')]:
        p = '/org/mate/desktop/keybindings/' + d; sc = 'org.mate.control-center.keybinding'
        if has(sc, 'binding') and norm(settings(sc, p).get_string('binding')) in want: k.set(sc, 'binding', text('disabled'), p)

# ---------- KDE Plasma ----------
KF = 'plasma-org.kde.plasma.desktop-appletsrc', 'plasmashellrc', 'kwinrc'
GA = 'org.kde.kglobalaccel'; QT = {'shift': 0x02000000, 'ctrl': 0x04000000, 'alt': 0x08000000, 'super': 0x10000000}
NAMES = {'escape': 0x01000000, 'tab': 0x01000001, 'print': 0x01000009, 'left': 0x01000012, 'right': 0x01000014, 'f1': 0x01000030, 'space': 0x20, 'period': 0x2e, 'slash': 0x2f, 'grave': 0x60}
def qt(a): m, n = a; c = NAMES.get(n) or ord(n.upper()); return sum(QT[x] for x in m) + c
def kde_on(k):
    files(k, *KF)
    desk.plasma("panels().forEach(p => p.remove()); const p = new Panel; p.location = 'top'; p.height = 34; p.alignment = 'right'; p.lengthMode = 'fit'; p.hiding = 'autohide'; p.addWidget('org.kde.plasma.systemtray');")
    w = next((c for c in ('kwriteconfig6', 'kwriteconfig5') if shutil.which(c)), None)
    if w: ask(w, '--file', 'kwinrc', '--group', 'ModifierOnlyShortcuts', '--key', 'Meta', '')
    try: call('org.kde.KWin', '/KWin', 'org.kde.KWin', 'reconfigure')
    except GLib.Error as e: print('kwin:', e.message)
def kde_keys(k, want):
    codes = {qt(w) for w in want} | {0x01000022, 0x10000000, 0x11000022, QT['alt'] + QT['shift'] + 0x01000002}; was = k.d.setdefault('kde', {})   # Super alone, and Shift+Tab which Qt calls Backtab
    try:
        for path in call(GA, '/kglobalaccel', 'org.kde.KGlobalAccel', 'allComponents', None, '(ao)')[0]:
            for i in call(GA, path, 'org.kde.kglobalaccel.Component', 'allShortcutInfos', None, '(a(ssssssaiai))')[0]:
                keys = i[6]; left = [c for c in keys if c not in codes]
                if left == keys: continue
                who = [i[2], i[0], i[3], i[1]]; was.setdefault(json.dumps(who), keys); k.save()
                call(GA, '/kglobalaccel', 'org.kde.KGlobalAccel', 'setForeignShortcut', ('(asai)', (who, left or [0])))
    except GLib.Error as e: print('kde shortcuts:', e.message)
def kde_off(k):
    for who, keys in k.d.get('kde', {}).items():
        try: call(GA, '/kglobalaccel', 'org.kde.KGlobalAccel', 'setForeignShortcut', ('(asai)', (json.loads(who), keys)))
        except GLib.Error as e: print('kde shortcuts:', e.message)
    unit = 'plasma-plasmashell.service'; by = ask('systemctl', '--user', 'is-active', unit).strip() == 'active'
    if by: ask('systemctl', '--user', 'stop', unit)
    else: ask(next((c for c in ('kquitapp6', 'kquitapp5') if shutil.which(c)), 'kquitapp5'), 'plasmashell'); time.sleep(1.5)
    files_back(k)
    if by: ask('systemctl', '--user', 'start', unit)
    else: subprocess.Popen(['plasmashell'], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try: call('org.kde.KWin', '/KWin', 'org.kde.KWin', 'reconfigure')
    except GLib.Error: pass

# ---------- LXQt ----------
LS = 'org.lxqt.session', '/LXQtSession', 'org.lxqt.session'
def module(name, program, on):
    """The session starts its parts again by itself, so it has to be asked."""
    try: call(*LS, 'startModule' if on else 'stopModule', ('(s)', (name,)))
    except GLib.Error:
        if on: subprocess.Popen([program], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else: ask('pkill', '-u', str(os.getuid()), '-x', program)
def parts(f, on):
    for name, program in (('lxqt-panel.desktop', 'lxqt-panel'), ('lxqt-globalkeyshortcuts.desktop', 'lxqt-globalkeysd')):
        if f in name: module(name, program, on)
def rc(): return [os.path.relpath(f, CONFIG) for f in glob.glob(CONFIG + '/openbox/*rc.xml')]
def lxqt_on(k):
    files(k, 'lxqt/panel.conf', 'pcmanfm-qt/lxqt/settings.conf', 'lxqt/notifications.conf'); parts('panel', False); time.sleep(.6)
    with open(CONFIG + '/lxqt/panel.conf', 'w') as h: h.write('[General]\n__userfile__=true\n\n[panel1]\nalignment=-1\nanimation-duration=0\nbackground-color=@Variant(\\0\\0\\0\\x43\\x1\\xff\\xff\\x16\\x16\\x16\\x16\\x17\\x17\\0\\0)\ndesktop=0\nfont-color=@Variant(\\0\\0\\0\\x43\\0\\xff\\xff\\0\\0\\0\\0\\0\\0\\0\\0)\nhidable=false\niconSize=20\nlineCount=1\nlockPanel=false\nopacity=100\npanelSize=34\nplugins=tray, statusnotifier\nposition=Top\nreserve-space=false\nshow-delay=0\nvisible-margin=false\nwidth=12\nwidth-percent=true\n\n[tray]\nalignment=Right\ntype=tray\n\n[statusnotifier]\nalignment=Right\ntype=statusnotifier\n')
    parts('panel', True)
def lxqt_keys(k, want):
    f = 'lxqt/globalkeyshortcuts.conf'; sysf = next((p for p in ('/etc/xdg/lxqt/globalkeyshortcuts.conf', '/usr/share/lxqt/globalkeyshortcuts.conf') if os.path.exists(p)), None); files(k, f); t = read(f'{CONFIG}/{f}') or (read(sysf) if sysf else '')
    def key(s): *m, n = GLib.uri_unescape_string(s, None).rsplit('.', 1)[0].split('+'); return norm(''.join(f'<{ {"meta": "super"}.get(x.lower(), x) }>' for x in m) + n)
    out, mine = [], False
    for l in t.splitlines():
        if l.startswith('['): mine = l != '[General]' and key(l.strip()[1:-1]) in want
        out.append('Enabled=false' if mine and l.startswith('Enabled=') else l)
    if '\n'.join(out) != t.rstrip('\n'):
        parts('keys', False); time.sleep(.5); os.makedirs(CONFIG + '/lxqt', exist_ok=True)
        with open(f'{CONFIG}/{f}', 'w') as h: h.write('\n'.join(out) + '\n')
        parts('keys', True)
    if not rc() and os.path.exists('/etc/xdg/openbox/rc.xml'): files(k, 'openbox/rc.xml'); os.makedirs(CONFIG + '/openbox', exist_ok=True); shutil.copy('/etc/xdg/openbox/rc.xml', CONFIG + '/openbox/rc.xml')
    files(k, *rc())
    def ob(a): *m, n = a.split('-'); return norm(''.join('<%s>' % {'C': 'ctrl', 'S': 'shift', 'A': 'alt', 'W': 'super', 'M': 'meta', 'H': 'hyper'}.get(x, x) for x in m) + n)
    for f in rc():
        t = read(f'{CONFIG}/{f}'); n = re.sub(r'[ \t]*<keybind key="([^"]+)"[^>]*>.*?</keybind>[ \t]*\n?', lambda m: '' if ob(m[1]) in want else m[0], t, flags=re.S)
        if n != t:
            with open(f'{CONFIG}/{f}', 'w') as h: h.write(n)
    ask('openbox', '--reconfigure')
def lxqt_off(k):
    parts('panel', False); parts('keys', False); time.sleep(.8); files_back(k); parts('panel', True); parts('keys', True); ask('openbox', '--reconfigure')
    w = ini(desk.LPAPER, 'Desktop', 'Wallpaper'); w and os.path.exists(w) and ask('pcmanfm-qt', '--profile', 'lxqt', '--set-wallpaper', w)

def on():
    k = Kept(KEPT); k.save()
    if desk.GNOMISH: common_gnome(k)
    {'GNOME': gnome_on, 'BUDGIE': budgie_on, 'MATE': mate_on, 'KDE': kde_on, 'LXQT': lxqt_on}[KIND](k); Gio.Settings.sync()
def keys(lines):
    if not os.path.exists(KEPT): return
    k = Kept(KEPT); want = {norm(l.split()[0]) for l in lines if l.strip()}
    {'GNOME': gnome_keys, 'BUDGIE': gnome_keys, 'MATE': mate_keys, 'KDE': kde_keys, 'LXQT': lxqt_keys}[KIND](k, want); Gio.Settings.sync()
def off():
    k = Kept(KEPT)
    if KIND == 'KDE': kde_off(k)
    elif KIND == 'LXQT': lxqt_off(k)
    if KIND == 'GNOME': shutil.rmtree(EXT, ignore_errors=True)
    k.back()

if __name__ == '__main__':
    what = sys.argv[1] if len(sys.argv) > 1 else ''
    if what == 'on': on()
    elif what == 'keys': '--new' in sys.argv or keys(sys.stdin.read().splitlines())   # an update never takes a key from you
    elif what == 'off': os.path.exists(KEPT) and off()
    else: sys.exit(__doc__)
