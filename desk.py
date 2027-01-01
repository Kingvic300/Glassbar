"""What the desktops do differently, in one place: their programs, wallpaper, do not disturb and keep awake. Everything else asks here. Run as a program it says which desktop this is."""
import os, re, shutil, subprocess, urllib.parse
HERE = os.path.dirname(os.path.realpath(__file__)); CONFIG = os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config')
KINDS = {'XFCE': 'XFCE', 'CINNAMON': 'Cinnamon', 'BUDGIE': 'Budgie', 'GNOME': 'GNOME', 'KDE': 'KDE Plasma', 'MATE': 'MATE', 'LXQT': 'LXQt'}   # Budgie also calls itself GNOME, so it comes first
def find(s): s = s.upper(); return next((k for k in KINDS if k in s.replace('-', ':').split(':')), None)
FOUND = find(os.environ.get('XDG_CURRENT_DESKTOP', '')); KIND = FOUND or 'XFCE'; NAME = KINDS[KIND]
XFCE, CINNAMON, KDE, MATE, LXQT = (KIND == k for k in ('XFCE', 'CINNAMON', 'KDE', 'MATE', 'LXQT')); GNOMISH = KIND in ('GNOME', 'BUDGIE')
OTHER = not XFCE and not CINNAMON   # set up by others.py, and glassbar takes its keys itself (grab.py)
POPS = XFCE or MATE or LXQT         # glassbar shows the notifications. Elsewhere that program is part of the desktop and cannot be left out
def first(*names): return next((n for n in names if shutil.which(n)), names[0])
if CINNAMON:
    FILES, SETTINGS, POWER, DISPLAYS, LOGOUT, LOCK = 'nemo', ('cinnamon-settings',), ('cinnamon-settings', 'power'), ('cinnamon-settings', 'display'), ('cinnamon-session-quit', '--power-off'), ('cinnamon-screensaver-command', '--lock')
elif GNOMISH:
    C = first('gnome-control-center', 'budgie-control-center'); FILES, SETTINGS, POWER, DISPLAYS, LOGOUT, LOCK = first('nautilus', 'nemo', 'thunar'), (C,), (C, 'power'), (C, 'display'), ('gnome-session-quit', '--power-off'), ('loginctl', 'lock-session')
    if KIND == 'BUDGIE' and (s := next((s for s in ('budgie-screensaver-command', 'gnome-screensaver-command') if shutil.which(s)), None)): LOCK = s, '--lock'
elif KDE:
    C = first('systemsettings', 'systemsettings5'); FILES, SETTINGS, POWER, DISPLAYS, LOCK = 'dolphin', (C,), (C, 'kcm_powerdevilprofilesconfig'), (C, 'kcm_kscreen'), ('loginctl', 'lock-session')
    LOGOUT = 'gdbus', 'call', '--session', '-d', 'org.kde.LogoutPrompt', '-o', '/LogoutPrompt', '-m', 'org.kde.LogoutPrompt.promptAll'
elif MATE:
    FILES, SETTINGS, POWER, DISPLAYS, LOGOUT, LOCK = 'caja', ('mate-control-center',), ('mate-power-preferences',), ('mate-display-properties',), ('mate-session-save', '--shutdown-dialog'), ('mate-screensaver-command', '--lock')
elif LXQT:
    FILES, SETTINGS, POWER, DISPLAYS, LOGOUT, LOCK = 'pcmanfm-qt', ('lxqt-config',), ('lxqt-config-powermanagement',), ('lxqt-config-monitor',), ('lxqt-leave',), ('lxqt-leave', '--lockscreen')
else:
    FILES, SETTINGS, POWER, DISPLAYS, LOGOUT, LOCK = 'thunar', ('xfce4-settings-manager',), ('xfce4-power-manager-settings',), ('xfce4-display-settings', '--minimal'), ('xfce4-session-logout',), ('xflock4',)
PANEL = {'XFCE': 'xfce4-panel', 'KDE': 'plasmashell', 'MATE': 'mate-panel', 'LXQT': 'lxqt-panel'}.get(KIND)   # whose window holds the tray icons
# the apps a new dock and start menu begin with. Ids that are not installed are never shown
SWAP = {
    'CINNAMON': {'thunar': ['nemo'], 'xfce4-terminal': ['org.gnome.Terminal'], 'org.xfce.mousepad': ['org.x.editor'], 'org.xfce.ristretto': ['xviewer'], 'org.xfce.Parole': ['io.github.celluloid_player.Celluloid'], 'xfce4-taskmanager': ['org.gnome.SystemMonitor', 'gnome-system-monitor'], 'xfce-settings-manager': ['cinnamon-settings']},
    'GNOME': {'thunar': ['org.gnome.Nautilus'], 'xfce4-terminal': ['org.gnome.Ptyxis', 'org.gnome.Terminal', 'org.gnome.Console', 'com.gexperts.Tilix'], 'org.xfce.mousepad': ['org.gnome.TextEditor', 'org.gnome.gedit'], 'org.xfce.ristretto': ['org.gnome.Loupe', 'org.gnome.eog'], 'org.xfce.Parole': ['org.gnome.Showtime', 'org.gnome.Totem'], 'xfce4-taskmanager': ['org.gnome.SystemMonitor', 'gnome-system-monitor'], 'xfce-settings-manager': ['org.gnome.Settings', 'budgie-control-center']},
    'KDE': {'thunar': ['org.kde.dolphin'], 'xfce4-terminal': ['org.kde.konsole'], 'org.xfce.mousepad': ['org.kde.kwrite', 'org.kde.kate'], 'org.xfce.ristretto': ['org.kde.gwenview'], 'org.xfce.Parole': ['org.kde.haruna', 'org.kde.dragonplayer'], 'xfce4-taskmanager': ['org.kde.plasma-systemmonitor'], 'xfce-settings-manager': ['systemsettings', 'org.kde.systemsettings']},
    'MATE': {'thunar': ['caja-browser', 'caja'], 'xfce4-terminal': ['mate-terminal'], 'org.xfce.mousepad': ['pluma'], 'org.xfce.ristretto': ['eom'], 'org.xfce.Parole': ['io.github.celluloid_player.Celluloid'], 'xfce4-taskmanager': ['mate-system-monitor'], 'xfce-settings-manager': ['matecc']},
    'LXQT': {'thunar': ['pcmanfm-qt'], 'xfce4-terminal': ['qterminal'], 'org.xfce.mousepad': ['featherpad'], 'org.xfce.ristretto': ['lximage-qt'], 'org.xfce.Parole': ['qlipper'], 'xfce4-taskmanager': ['qps'], 'xfce-settings-manager': ['lxqt-config']}}
SWAP['BUDGIE'] = SWAP['GNOME']
def apps(l): d = SWAP.get(KIND); return list(dict.fromkeys(n for a in l for n in (d.get(a, [] if a == 'org.xfce.terminal' else [a]) if d else [a])))
TASKS = {'XFCE': ('xfce4-taskmanager',), 'KDE': ('plasma-systemmonitor',), 'LXQT': ('qps',)}.get(KIND) or (first('mate-system-monitor', 'gnome-system-monitor') if MATE else first('gnome-system-monitor', 'mate-system-monitor'),)

def ask(*cmd):
    try: return subprocess.run(cmd, capture_output=True, text=True, timeout=8, env={**os.environ, 'LC_ALL': 'C'}).stdout
    except (OSError, subprocess.TimeoutExpired): return ''
def xf(ch, p, v): ask('xfconf-query', '-c', ch, '-p', p, '-n', '-t', 'bool', '-s', 'true' if v else 'false')
def read(f):
    try:
        with open(f, encoding='utf8', errors='surrogateescape') as h: return h.read()
    except OSError: return ''
def ini(f, sec, key, value=None):
    """One setting of a Qt or KDE program. With a value: put it there, and leave the rest of the file as it is."""
    out = []; now = ''; done = False; old = None
    for l in read(f).splitlines():
        if l.startswith('['):
            if now == sec and value is not None and not done: out.append(f'{key}={value}'); done = True
            now = l.strip()[1:-1]
        elif now == sec and l.split('=', 1)[0].strip() == key and '=' in l:
            old = l.split('=', 1)[1].strip()
            if value is not None: l = f'{key}={value}'; done = True
        out.append(l)
    if value is None: return old
    if not done: out += ([] if now == sec and out else ['', f'[{sec}]']) + [f'{key}={value}']
    os.makedirs(os.path.dirname(f), exist_ok=True)
    with open(f + '.new', 'w', encoding='utf8', errors='surrogateescape') as h: h.write('\n'.join(out).lstrip('\n') + '\n')
    os.replace(f + '.new', f); return old
bus = None
def call(name, path, iface, meth, args=None, back=None):
    """A question to another program, on a line that stays open: what we asked it to hold is let go when the line closes."""
    global bus
    from gi.repository import Gio, GLib
    bus = bus or Gio.bus_get_sync(Gio.BusType.SESSION); r = bus.call_sync(name, path, iface, meth, args and GLib.Variant(*args), back and GLib.VariantType(back), 0, 4000, None); return r.unpack() if r else None
def plasma(js):
    """Plasma is set up with small scripts that it runs itself."""
    from gi.repository import GLib
    try: return call('org.kde.plasmashell', '/PlasmaShell', 'org.kde.PlasmaShell', 'evaluateScript', ('(s)', (js,)), '(s)')[0]
    except GLib.Error as e: print('plasma:', e.message); return None

# ---------- do not disturb ----------
NOTES = {'CINNAMON': ('org.cinnamon.desktop.notifications', 'display-notifications'), 'MATE': ('org.mate.NotificationDaemon', 'do-not-disturb')}.get(KIND, ('org.gnome.desktop.notifications', 'show-banners')); LXNOTES = CONFIG + '/lxqt/notifications.conf'
SAID = 'org.freedesktop.Notifications'; hush = None
def quiet():
    if XFCE: return 'true' in ask('xfconf-query', '-c', 'xfce4-notifyd', '-p', '/do-not-disturb')
    if LXQT: return ini(LXNOTES, 'General', 'doNotDisturb') == 'true'
    if KDE: return 'true' in ask('gdbus', 'call', '--session', '-d', SAID, '-o', '/org/freedesktop/Notifications', '-m', 'org.freedesktop.DBus.Properties.Get', SAID, 'Inhibited')
    return ('true' if MATE else 'false') in ask('gsettings', 'get', *NOTES)
def set_quiet(on):
    global hush
    if XFCE: xf('xfce4-notifyd', '/do-not-disturb', on)
    elif LXQT: ini(LXNOTES, 'General', 'doNotDisturb', 'true' if on else 'false')
    elif KDE:
        from gi.repository import GLib
        try:
            if on and hush is None: hush = call(SAID, '/org/freedesktop/Notifications', SAID, 'Inhibit', ('(ssa{sv})', ('glassbar', 'Do not disturb', {})), '(u)')[0]
            elif not on and hush is not None: c, hush = hush, None; call(SAID, '/org/freedesktop/Notifications', SAID, 'UnInhibit', ('(u)', (c,)))
        except GLib.Error as e: print('do not disturb:', e.message)
    else: ask('gsettings', 'set', *NOTES, 'true' if on == MATE else 'false')

# ---------- keep awake. Only XFCE has a switch for it. Elsewhere a program asks, and it holds until that program ends or lets go ----------
cookie = None
SM, SS = 'org.gnome.SessionManager', 'org.freedesktop.ScreenSaver'
def awake(): return 'true' in ask('xfconf-query', '-c', 'xfce4-power-manager', '-p', '/xfce4-power-manager/presentation-mode') if XFCE else cookie is not None
def set_awake(on):
    global cookie
    if XFCE: return xf('xfce4-power-manager', '/xfce4-power-manager/presentation-mode', on)
    from gi.repository import GLib
    try:
        if on and cookie is None:
            if KDE: cookie = call(SS, '/ScreenSaver', SS, 'Inhibit', ('(ss)', ('glassbar', 'Keep awake')), '(u)')[0]
            elif LXQT: cookie = subprocess.Popen(['systemd-inhibit', '--what=idle:sleep', '--who=glassbar', '--why=Keep awake', 'sh', '-c', f'while [ -d /proc/{os.getpid()} ]; do xset s reset; sleep 40; done'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            else: cookie = call(SM, '/org/gnome/SessionManager', SM, 'Inhibit', ('(susu)', ('glassbar', 0, 'Keep awake', 4 | 8)), '(u)')[0]   # 4: sleep, 8: idle
        elif not on and cookie is not None:
            c, cookie = cookie, None
            if KDE: call(SS, '/ScreenSaver', SS, 'UnInhibit', ('(u)', (c,)))
            elif LXQT: os.killpg(c.pid, 15); c.wait()
            else: call(SM, '/org/gnome/SessionManager', SM, 'Uninhibit', ('(u)', (c,)))
    except (GLib.Error, OSError) as e: print('keep awake:', e)

# ---------- wallpaper ----------
PAPER = {'CINNAMON': 'org.cinnamon.desktop.background', 'MATE': 'org.mate.background'}.get(KIND, 'org.gnome.desktop.background'); PKEY = 'picture-filename' if MATE else 'picture-uri'
KPAPER = CONFIG + '/plasma-org.kde.plasma.desktop-appletsrc'; LPAPER = CONFIG + '/pcmanfm-qt/lxqt/settings.conf'
def screens():
    """Names of the connected ones, the main screen first."""
    return [l.split()[0] for l in sorted(ask('xrandr', '--current').splitlines(), key=lambda l: ' primary ' not in l) if ' connected ' in l]
def dark(): return GNOMISH and 'prefer-dark' in ask('gsettings', 'get', 'org.gnome.desktop.interface', 'color-scheme')
def plain(u): u = (u or '').strip().strip('\'"'); return urllib.parse.unquote(u[7:]) if u.startswith('file://') else u if u.startswith('/') else None
def wallpaper():
    """The file on the main screen, or None."""
    if XFCE:
        ws = {l.split()[0]: l.split(None, 1)[1].strip() for l in ask('xfconf-query', '-c', 'xfce4-desktop', '-lv').splitlines() if 'workspace0/last-image' in l and len(l.split()) > 1}
        return next((ws[k] for m in screens() for k in ws if f'/monitor{m}/' in k), None)
    if KDE:
        p = next((p for m in re.finditer(r'(?m)^\[Containments\]\[\d+\]\[Wallpaper\]\[org\.kde\.image\]\[General\]\n((?:[^\[\n].*\n?|\n)*)', read(KPAPER)) for l in m[1].splitlines() if l.startswith('Image=') and (p := plain(l[6:]))), None)
        if p and os.path.isdir(p): l = [os.path.join(p, 'contents/images', f) for f in (os.listdir(p + '/contents/images') if os.path.isdir(p + '/contents/images') else ())]; p = max(l, key=os.path.getsize, default=None)   # a wallpaper in many sizes
        return p
    if LXQT: return plain(ini(LPAPER, 'Desktop', 'Wallpaper'))
    return plain(ask('gsettings', 'get', PAPER, PKEY + ('-dark' if dark() else '')))
def set_wallpaper(p):
    """On every screen and workspace."""
    if KDE: plasma("for (const d of desktops()) { d.wallpaperPlugin = 'org.kde.image'; d.currentConfigGroup = ['Wallpaper', 'org.kde.image', 'General']; d.writeConfig('Image', " + repr('file://' + urllib.parse.quote(p)) + "); d.writeConfig('FillMode', 2); }")
    elif LXQT: ask('pcmanfm-qt', '--profile', 'lxqt', '--set-wallpaper', p, '--wallpaper-mode', 'zoom')
    elif MATE: ask('gsettings', 'set', PAPER, 'picture-options', 'zoom'); ask('gsettings', 'set', PAPER, PKEY, p)
    elif not XFCE:
        u = 'file://' + urllib.parse.quote(p)
        if CINNAMON: ask('gsettings', 'set', PAPER + '.slideshow', 'slideshow-enabled', 'false')
        ask('gsettings', 'set', PAPER, 'picture-options', 'zoom'); ask('gsettings', 'set', PAPER, PKEY, u); GNOMISH and ask('gsettings', 'set', PAPER, PKEY + '-dark', u)
    else:
        q = ['xfconf-query', '-c', 'xfce4-desktop']
        for k in sorted({k for k in ask(*q, '-l').split() if k.endswith('/last-image')} | {f'/backdrop/screen0/monitor{m}/workspace{n}/last-image' for m in screens() for n in range(4)}):
            ask(*q, '-p', k, '-n', '-t', 'string', '-s', p); ask(*q, '-p', k.replace('last-image', 'image-style'), '-n', '-t', 'int', '-s', '5')
def watch_wallpaper(moved):
    """Calls moved() when anybody changes it. Keep what comes back, or it stops."""
    from gi.repository import Gio, GLib
    if not (XFCE or KDE or LXQT):
        if not Gio.SettingsSchemaSource.get_default().lookup(PAPER, True): return None   # asking for one that is not there ends the program
        s = Gio.Settings.new(PAPER)
        for k in (PKEY, *((PKEY + '-dark',) if GNOMISH else ())): s.connect('changed::' + k, lambda *_: moved()); s.get_string(k)   # a key never read tells nothing
        return s
    f = KPAPER if KDE else LPAPER if LXQT else GLib.get_user_config_dir() + '/xfce4/xfconf/xfce-perchannel-xml/xfce4-desktop.xml'
    m = Gio.File.new_for_path(f).monitor_file(Gio.FileMonitorFlags.WATCH_MOVES, None); m.connect('changed', lambda *_: moved()); return m

if __name__ == '__main__': print(FOUND or '')
