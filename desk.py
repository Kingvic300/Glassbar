"""What XFCE and Cinnamon do differently, in one place: their programs, wallpaper, do not disturb and keep awake. Everything else asks here."""
import os, shutil, subprocess, urllib.parse
HERE = os.path.dirname(os.path.realpath(__file__))
CINNAMON = 'CINNAMON' in os.environ.get('XDG_CURRENT_DESKTOP', '').upper()
NAME = 'Cinnamon' if CINNAMON else 'XFCE'
def first(*names): return next((n for n in names if shutil.which(n)), names[0])
if CINNAMON:
    FILES, SETTINGS, POWER, DISPLAYS, LOGOUT, LOCK = 'nemo', ('cinnamon-settings',), ('cinnamon-settings', 'power'), ('cinnamon-settings', 'display'), ('cinnamon-session-quit', '--power-off'), ('cinnamon-screensaver-command', '--lock')
    TASKS = (first('gnome-system-monitor', 'mate-system-monitor'),)
else:
    FILES, SETTINGS, POWER, DISPLAYS, LOGOUT, LOCK = 'thunar', ('xfce4-settings-manager',), ('xfce4-power-manager-settings',), ('xfce4-display-settings', '--minimal'), ('xfce4-session-logout',), ('xflock4',)
    TASKS = ('xfce4-taskmanager',)
# the apps a new dock and start menu begin with. Ids that are not installed are never shown
SWAP = {'thunar': ['nemo'], 'xfce4-terminal': ['org.gnome.Terminal'], 'org.xfce.terminal': [], 'org.xfce.mousepad': ['org.x.editor'], 'org.xfce.ristretto': ['xviewer'], 'org.xfce.Parole': ['io.github.celluloid_player.Celluloid'], 'xfce4-taskmanager': ['org.gnome.SystemMonitor', 'gnome-system-monitor'], 'xfce-settings-manager': ['cinnamon-settings']}
def apps(l): return [n for a in l for n in (SWAP.get(a, [a]) if CINNAMON else [a])]

def ask(*cmd):
    try: return subprocess.run(cmd, capture_output=True, text=True, timeout=8, env={**os.environ, 'LC_ALL': 'C'}).stdout
    except (OSError, subprocess.TimeoutExpired): return ''
def xf(ch, p, v): ask('xfconf-query', '-c', ch, '-p', p, '-n', '-t', 'bool', '-s', 'true' if v else 'false')

# ---------- do not disturb ----------
NOTES = 'org.cinnamon.desktop.notifications', 'display-notifications'
def quiet(): return 'false' in ask('gsettings', 'get', *NOTES) if CINNAMON else 'true' in ask('xfconf-query', '-c', 'xfce4-notifyd', '-p', '/do-not-disturb')
def set_quiet(on):
    if CINNAMON: ask('gsettings', 'set', *NOTES, 'false' if on else 'true')
    else: xf('xfce4-notifyd', '/do-not-disturb', on)

# ---------- keep awake. Cinnamon has no switch for it, a program asks the session and it holds until that program ends or lets go ----------
cookie = bus = None
def session(meth, args, back):
    global bus
    from gi.repository import Gio, GLib
    bus = bus or Gio.bus_get_sync(Gio.BusType.SESSION)   # kept: the session lets go when the connection that asked is closed
    n = 'org.gnome.SessionManager'; return bus.call_sync(n, '/org/gnome/SessionManager', n, meth, GLib.Variant(*args), back and GLib.VariantType(back), 0, 2000, None)
def awake(): return cookie is not None if CINNAMON else 'true' in ask('xfconf-query', '-c', 'xfce4-power-manager', '-p', '/xfce4-power-manager/presentation-mode')
def set_awake(on):
    global cookie
    if not CINNAMON: return xf('xfce4-power-manager', '/xfce4-power-manager/presentation-mode', on)
    from gi.repository import GLib
    try:
        if on and cookie is None: cookie = session('Inhibit', ('(susu)', ('glassbar', 0, 'Keep awake', 4 | 8)), '(u)').unpack()[0]   # 4: sleep, 8: idle
        elif not on and cookie is not None: c, cookie = cookie, None; session('Uninhibit', ('(u)', (c,)), None)
    except GLib.Error as e: print('keep awake:', e.message)

# ---------- wallpaper ----------
PAPER = 'org.cinnamon.desktop.background'
def screens():
    """Names of the connected ones, the main screen first."""
    return [l.split()[0] for l in sorted(ask('xrandr', '--current').splitlines(), key=lambda l: ' primary ' not in l) if ' connected ' in l]
def wallpaper():
    """The file on the main screen, or None."""
    if CINNAMON:
        u = ask('gsettings', 'get', PAPER, 'picture-uri').strip().strip('\'"'); return urllib.parse.unquote(u[7:]) if u.startswith('file://') else u if u.startswith('/') else None
    ws = {l.split()[0]: l.split(None, 1)[1].strip() for l in ask('xfconf-query', '-c', 'xfce4-desktop', '-lv').splitlines() if 'workspace0/last-image' in l and len(l.split()) > 1}
    return next((ws[k] for m in screens() for k in ws if f'/monitor{m}/' in k), None)
def set_wallpaper(p):
    """On every screen and workspace."""
    if CINNAMON:
        ask('gsettings', 'set', PAPER + '.slideshow', 'slideshow-enabled', 'false'); ask('gsettings', 'set', PAPER, 'picture-options', 'zoom'); ask('gsettings', 'set', PAPER, 'picture-uri', 'file://' + urllib.parse.quote(p)); return
    q = ['xfconf-query', '-c', 'xfce4-desktop']
    for k in sorted({k for k in ask(*q, '-l').split() if k.endswith('/last-image')} | {f'/backdrop/screen0/monitor{m}/workspace{n}/last-image' for m in screens() for n in range(4)}):
        ask(*q, '-p', k, '-n', '-t', 'string', '-s', p); ask(*q, '-p', k.replace('last-image', 'image-style'), '-n', '-t', 'int', '-s', '5')
def watch_wallpaper(moved):
    """Calls moved() when anybody changes it. Keep what comes back, or it stops."""
    from gi.repository import Gio, GLib
    if CINNAMON: s = Gio.Settings.new(PAPER); s.connect('changed::picture-uri', lambda *_: moved()); s.get_string('picture-uri'); return s   # a key never read tells nothing
    m = Gio.File.new_for_path(GLib.get_user_config_dir() + '/xfce4/xfconf/xfce-perchannel-xml/xfce4-desktop.xml').monitor_file(Gio.FileMonitorFlags.WATCH_MOVES, None); m.connect('changed', lambda *_: moved()); return m
