#!/usr/bin/env python3
"""The Cinnamon side of apply.sh, keys.sh and restore.sh. Every setting is kept in backup/cinnamon.json before it is changed.
usage: cinnamon.py on|off, or: cinnamon.py keys [--new] with lines like "<Super>a quick" on the standard input"""
import json, os, re, sys
from gi.repository import Gio, GLib
HERE = os.path.dirname(os.path.realpath(__file__)); KEPT = HERE + '/backup/cinnamon.json'
SHELL, KEYS = 'org.cinnamon', 'org.cinnamon.desktop.keybindings'; PAPER = 'org.cinnamon.desktop.background'
CUSTOM, CPATH = KEYS + '.custom-keybinding', '/org/cinnamon/desktop/keybindings/custom-keybindings/'; OURS = 'gapplication action org.glassbar.Shell '
NEVER = 2000000000   # ms. Our panel must not come out when the mouse only touches the edge, the overview lives there
def has(schema, key): s = Gio.SettingsSchemaSource.get_default().lookup(schema, True); return bool(s and s.has_key(key))
def settings(schema, path=None): return Gio.Settings.new_with_path(schema, path) if path else Gio.Settings.new(schema)
ZONES = 'panel-zone-icon-sizes', 'panel-zone-symbolic-icon-sizes', 'panel-zone-text-sizes'
strv = lambda l: GLib.Variant('as', l)

class Kept:
    """What was there before us, written down once per key. None: it was never set."""
    def __init__(self, file=KEPT):
        self.file = file
        try:
            with open(file) as f: self.d = json.load(f)
        except FileNotFoundError: self.d = {'panel': None, 'was': {}}
    def save(self):
        os.makedirs(os.path.dirname(self.file), exist_ok=True)
        with open(self.file + '.new', 'w') as f: json.dump(self.d, f, indent=1)
        os.replace(self.file + '.new', self.file)
    def set(self, schema, key, value, path=None):
        """Leaves out what this version of the desktop does not know."""
        if not has(schema, key): return
        s = settings(schema, path); k = f'{schema}|{path or ""}|{key}'
        if k not in self.d['was']: v = s.get_user_value(key); self.d['was'][k] = v.print_(True) if v else None; self.save()
        s.set_value(key, value)
    def keep(self, schema, *keys): [self.set(schema, k, settings(schema).get_value(k)) for k in keys if has(schema, k)]   # others change it later
    def back(self):
        was = self.d['was']; late = [f'{SHELL}||{k}' for k in ('panels-enabled', 'enabled-applets')]
        for k in sorted(was, key=lambda k: (late.index(k) if k in late else -1, k)):   # the old panels find their sizes, and our panel goes before its applets do
            schema, path, key = k.split('|')
            if not has(schema, key): continue
            s = settings(schema, path or None)
            if was[k] is None: s.reset(key)
            else: s.set_value(key, GLib.Variant.parse(s.get_value(key).get_type(), was[k], None, None))
        Gio.Settings.sync(); os.remove(self.file)

def on():
    k = Kept(); s = settings(SHELL)
    # One panel of our own with nothing but the tray icons, hidden at the top. The old panels are only switched off and their applets stay listed: Cinnamon deletes the settings of an applet that is taken out
    if not k.d['panel']:
        panels = s.get_strv('panels-enabled'); n = max([0] + [int(m[1]) for v in panels + s.get_strv('panels-height') if (m := re.match(r'(\d+):', v))]) + 1; at = panels[0].split(':')[1] if panels and panels[0].count(':') == 2 else '0'
        k.d['panel'] = n; k.keep(SHELL, *ZONES)   # Cinnamon forgets these for a panel that is switched off
        for key, v in (('panels-height', 32), ('panels-autohide', 'true'), ('panels-show-delay', NEVER), ('panels-hide-delay', 0)): k.set(SHELL, key, strv(s.get_strv(key) + [f'{n}:{v}']))
        i = s.get_int('next-applet-id'); s.set_int('next-applet-id', i + 2)
        k.set(SHELL, 'enabled-applets', strv(s.get_strv('enabled-applets') + [f'panel{n}:right:{j}:{a}@cinnamon.org:{i + j}' for j, a in enumerate(('systray', 'xapp-status'))]))
        k.set(SHELL, 'panels-enabled', strv([f'{n}:{at}:top']))
    # glassbar shows the volume and brightness level and has hot corners of its own
    k.set(SHELL, 'show-media-keys-osd', GLib.Variant('b', False) if s.get_value('show-media-keys-osd').get_type_string() == 'b' else GLib.Variant('s', 'disabled'))
    k.set(SHELL, 'hotcorner-layout', strv([c.replace(':true:', ':false:') for c in s.get_strv('hotcorner-layout')]))
    # the wallpaper itself is set by desk.py
    k.keep(PAPER, 'picture-uri', 'picture-options'); k.keep('org.cinnamon.desktop.notifications', 'display-notifications'); k.set(PAPER + '.slideshow', 'slideshow-enabled', GLib.Variant('b', False)); Gio.Settings.sync()

MODS = {'primary': 'ctrl', 'control': 'ctrl', 'ctl': 'ctrl', 'mod1': 'alt', 'mod4': 'super'}
def norm(a):
    """<Primary><Alt>a and <Alt><Control>A are the same key."""
    m = {x.lower() for x in re.findall('<([^>]+)>', a)}; return frozenset(MODS.get(x, x) for x in m), re.sub('<[^>]+>', '', a).lower().replace('above_tab', 'grave')
def keys(lines, new=False):
    """new: only keys that nobody uses yet, for an update."""
    k = Kept(); s = settings(KEYS); names = [n for n in s.get_strv('custom-list') if n != '__dummy__']; one = lambda n: settings(CUSTOM, f'{CPATH}{n}/')
    want = [l.split() for l in lines if l.strip() and 'ISO_Left_Tab' not in l]   # Cinnamon sees that one as Shift+Tab
    mine = {one(n).get_string('command'): n for n in names if one(n).get_string('command').startswith(OURS)}; others = [n for n in names if n not in mine.values()]
    places = [(sc, key, None) for sc in (KEYS, KEYS + '.wm', KEYS + '.media-keys', 'org.cinnamon.muffin.keybindings') if (o := Gio.SettingsSchemaSource.get_default().lookup(sc, True)) for key in o.list_keys() if key != 'custom-list' and settings(sc).get_value(key).get_type_string() == 'as'] + [(CUSTOM, 'binding', f'{CPATH}{n}/') for n in others]
    if new:
        used = {norm(b) for sc, key, p in places for b in settings(sc, p).get_strv(key)} | {norm(b) for n in mine.values() for b in one(n).get_strv('binding')}
        want = [w for w in want if norm(w[0]) not in used and OURS + w[1] not in mine]
    else:
        ask = {norm(a) for a, _ in want}
        for sc, key, p in places:
            old = settings(sc, p).get_strv(key); left = [b for b in old if norm(b) not in ask]
            if left != old: k.set(sc, key, strv(left), p)
    if not want: return
    k.set(KEYS, 'custom-list', s.get_value('custom-list')); acts = {}; n = 900
    for a, act in want: acts.setdefault(act, []).append(a)
    for act, l in acts.items():
        name = mine.get(OURS + act)
        if not name:
            while (name := f'custom{n}') in names: n += 1
            names.append(name)
        for key, v in (('name', GLib.Variant('s', 'Glassbar: ' + act)), ('command', GLib.Variant('s', OURS + act)), ('binding', strv(l))): k.set(CUSTOM, key, v, f'{CPATH}{name}/')
    s.set_strv('custom-list', []); Gio.Settings.sync(); s.set_strv('custom-list', names if len(names) > 1 else names + ['__dummy__']); Gio.Settings.sync()   # Cinnamon reads the keys again only when this list changes

if __name__ == '__main__':
    what = sys.argv[1] if len(sys.argv) > 1 else ''
    if what == 'on': on()
    elif what == 'keys': keys(sys.stdin.read().splitlines(), '--new' in sys.argv)
    elif what == 'off': os.path.exists(KEPT) and Kept().back()
    else: sys.exit(__doc__)
