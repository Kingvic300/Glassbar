#!/usr/bin/env python3
"""glassbar: dock, start menu, search and quick settings for XFCE, Cinnamon, GNOME, Budgie, KDE Plasma, MATE and LXQt on X11.
Drive it with: gapplication action org.glassbar.Shell start|search|quick|calendar|battery|clipboard|emoji|notifications|keys|app1..app9|next|previous|window|quit"""
import math, gi, calendar, datetime, json, os, re, subprocess, sys, threading, time, urllib.parse, urllib.request
gi.require_version('Gtk', '3.0'); gi.require_version('Gdk', '3.0'); gi.require_version('GdkX11', '3.0'); gi.require_version('Wnck', '3.0'); gi.require_version('PangoCairo', '1.0')
from gi.repository import Gtk, Gdk, GdkX11, GdkPixbuf, Gio, GLib, Pango, Wnck
import cairo, numpy as np
sys.dont_write_bytecode = True
from PIL import Image, ImageFilter
import desk

HOME = os.path.expanduser('~')
HERE = os.path.dirname(os.path.realpath(__file__))
CFG = os.path.join(GLib.get_user_config_dir(), 'glassbar', 'config.json')
DEFAULT = {
    "accent": "#dd9ae6",
    "follow": True,
    "own": None,
    "autohide": True,
    "tiles": True,
    "slides": 0,
    "shuffle": False,
    "changed": 0,
    "night": False,
    "clear": 0.75,
    "focus": 25,
    "pause": 5,
    "sun": False,
    "dark": None,
    "corners": {"tl": "overview", "tr": None, "bl": None, "br": "desktop", "t": "overview"},
    "look": True,
    "lyrics": False,
    "note_at": None,
    "note_for": 6,
    "quiet_until": None,
    "hush": [],
    "weather": None,
    "care": True,
    "mem_warn": True,
    "saver_from": None,
    "inside": True,
    "fresh": True,
    "looked": 0,
    "phone_dir": None,
    "iphone": None,
    "heat_warn": True,
    "hot_at": 88,
    "cool_from": None,
    "track": True,
    "study_music": True,
    "iphone_pop": True,
    "icons": "Flat-Remix-Blue-Dark",
    "logo": None,
    "dock": ["thunar", "firefox-esr", "firefox", "org.mozilla.firefox", "firefox_firefox", "google-chrome", "chromium", "brave-browser", "xfce4-terminal", "org.xfce.terminal", "qterminal", "code", "telegram-desktop", "org.telegram.desktop", "spotify", "vlc"],
    "places": ["trash", "downloads"],
    "wallpaper": None,
    "pinned": ["firefox-esr", "firefox", "org.mozilla.firefox", "firefox_firefox", "google-chrome", "chromium", "brave-browser", "thunar", "xfce4-terminal", "org.xfce.terminal", "qterminal", "code", "telegram-desktop",
               "org.telegram.desktop", "spotify", "vlc", "libreoffice-writer", "gimp", "org.xfce.mousepad", "org.xfce.ristretto", "org.xfce.Parole", "xfce4-taskmanager", "xfce-settings-manager", "glassbar-settings"],
}
for k in ('dock', 'pinned'): DEFAULT[k] = desk.apps(DEFAULT[k])
cfg = dict(DEFAULT)
try:
    with open(CFG) as f: cfg.update(json.load(f))
except FileNotFoundError: pass
except ValueError as e: print('config ignored:', e, file=sys.stderr)

if not re.fullmatch('#[0-9a-fA-F]{6}', str(cfg['accent'])): cfg['accent'] = DEFAULT['accent']
def logo_file():
    """The picture they chose, else the Kali dragon on Kali, else our own."""
    return next((f for f in (cfg['logo'], '/usr/share/icons/desktop-base/scalable/emblems/emblem-kali.svg', HERE + '/logo.svg') if f and os.path.exists(f)), None)

def save_cfg():
    os.makedirs(os.path.dirname(CFG), exist_ok=True)
    with open(CFG + '.tmp', 'w') as f: json.dump(cfg, f, indent=2)
    os.replace(CFG + '.tmp', CFG)

CSS = """
* { font-family: "Open Sans"; font-size: 12px; color: #f2f2f2; text-shadow: none; -gtk-icon-shadow: none; }
window, .background, viewport, scrolledwindow, stack, list, row, grid, flowbox, flowboxchild { background: transparent; border: none; box-shadow: none; }
button { background: transparent; border: none; box-shadow: none; border-radius: 6px; padding: 6px; min-height: 0; min-width: 0; outline: none; transition: background 120ms; }
button:hover { background: rgba(255,255,255,.09); }
button:active { background: rgba(255,255,255,.05); }
button:focus { background: rgba(255,255,255,.11); }
@define-color placeholder_text_color #c4c8ce;
.h { font-weight: 600; } .dim, .dim * { color: rgba(255,255,255,.88); } .paper label, .paper image { text-shadow: 0 1px 2px rgba(0,0,0,.55); -gtk-icon-shadow: 0 1px 2px rgba(0,0,0,.45); } .paper .today label { text-shadow: none; } .small { font-size: 11px; }
.line { background: rgba(255,255,255,.10); min-height: 1px; min-width: 1px; }
.pill { background: rgba(255,255,255,.08); border-radius: 7px; padding: 5px 12px; }
.pill:hover { background: rgba(255,255,255,.13); }
.dockbtn { padding: 5px; border-radius: 8px; }
.card { background: rgba(255,255,255,.085); border-radius: 8px; padding: 10px; }
.round { border-radius: 99px; padding: 9px; background: rgba(255,255,255,.09); }
.round:hover { background: rgba(255,255,255,.16); }
.round.on { background: ACCENT; } .round.on * { color: #1a1a1a; } .round.on:hover { background: shade(ACCENT, 1.08); }
.mini { padding: 7px; } .tiny { padding: 6px; }
.stat { padding: 6px 7px; } .stat.on { background: rgba(255,255,255,.14); }
.now { padding: 2px 6px; } .now * { font-size: 11px; } .now .filming { color: #ff7a7a; }
.num { background: ACCENT; border-radius: 99px; min-width: 28px; min-height: 28px; } .num * { color: #1a1a1a; }
.mode { background: rgba(255,255,255,.07); border-radius: 8px; padding: 9px 4px; } .mode.on { background: ACCENT; } .mode.on * { color: #1a1a1a; } .mode:disabled { opacity: .35; }
progressbar.fat trough, progressbar.fat progress { min-height: 6px; } progressbar.low progress { background: #ff6b6b; }
.appcell { border-radius: 18px; } .appcell.on { background: rgba(255,255,255,.17); } .appname { font-size: 13px; font-weight: 500; }
.peek { border-radius: 10px; } .peek.on { background: rgba(255,255,255,.07); } .peek.over { background: rgba(255,255,255,.15); }
.emo { padding: 5px 0; border-radius: 8px; } .emo.on { background: rgba(255,255,255,.15); } .emo label { font-size: 22px; } .emotab { padding: 5px 0; } .emotab label { font-size: 16px; } .emotab.on { background: rgba(255,255,255,.13); }
.x { padding: 3px; } .sel { background: ACCENT; } .sel * { color: #1a1a1a; } .note:hover { background: rgba(255,255,255,.13); } .cap { background: rgba(255,255,255,.11); border-radius: 5px; padding: 3px 8px; }
.wclock { font-size: 58px; font-weight: 300; } .wtemp { font-size: 46px; font-weight: 300; } .wday { font-size: 15px; font-weight: 600; }
.bare { padding: 0; } .bare:hover { background: none; } .field { background: rgba(255,255,255,.08); border-radius: 9px; padding: 7px 12px; font-size: 13px; }
.clock { font-size: 34px; font-weight: 300; }
.day { border-radius: 99px; padding: 0; } .day.off * { color: rgba(255,255,255,.42); } .day.today { background: ACCENT; } button.day:hover { background: rgba(255,255,255,.12); } button.day.today:hover { background: shade(ACCENT, 1.08); } .day.picked { box-shadow: inset 0 0 0 1.5px alpha(#fff,.75); } .now .focusing { color: ACCENT; } .late { color: #ff9a9a; } .looktext, .looktext text { background: transparent; font-family: monospace; font-size: 12.5px; } .ntitle { font-size: 13.5px; font-weight: 600; } .nact { padding: 6px 9px; } .count { background: rgba(255,255,255,.14); border-radius: 99px; padding: 1px 8px; } .ngroup { padding: 9px 6px 7px 10px; } .nrow { border-radius: 10px; padding: 5px 2px 5px 4px; } .nrow.on { background: rgba(255,255,255,.09); } .nmore { padding: 3px 8px; } .hushed { background: rgba(255,255,255,.09); border-radius: 11px; padding: 7px 9px 7px 12px; } .day.today * { color: #1a1a1a; font-weight: 600; }
entry { background: transparent; border: none; box-shadow: none; font-size: 14px; caret-color: #fff; padding: 4px; }
entry selection { background: ACCENT; color: #111; }
row { border-radius: 6px; padding: 7px 10px; border-left: 3px solid transparent; }
row:hover { background: rgba(255,255,255,.05); }
row:selected { background: rgba(255,255,255,.10); border-left: 3px solid ACCENT; }
.hit { opacity: 0; } row:selected .hit { opacity: 1; }
scale { padding: 4px 6px; min-height: 14px; } scale trough { background: rgba(255,255,255,.20); min-height: 3px; border: none; border-radius: 9px; }
scale highlight { background: ACCENT; border: none; border-radius: 9px; min-height: 3px; }
scale slider { background: #fff; border: none; box-shadow: none; min-width: 13px; min-height: 13px; margin: -5px; border-radius: 99px; }
progressbar trough, progressbar progress { min-height: 2px; border: none; border-radius: 9px; }
progressbar trough { background: rgba(255,255,255,.16); } progressbar progress { background: ACCENT; }
scrollbar { background: transparent; border: none; } scrollbar slider { background: rgba(255,255,255,.25); border: none; min-width: 4px; border-radius: 9px; }
decoration, menu decoration, .csd.popup decoration { box-shadow: none; background: none; border: none; }
menu { background: linear-gradient(to bottom right, rgba(46,46,48,.95), rgba(14,14,15,.95) 45%, rgba(26,26,28,.95)); border: 1px solid rgba(255,255,255,.26); border-radius: 13px; padding: 5px; box-shadow: none; } menuitem { padding: 6px 10px; border-radius: 6px; } menuitem:hover { background: rgba(255,255,255,.13); }
menu separator { background: rgba(255,255,255,.13); min-height: 1px; margin: 4px 0; }
tooltip, tooltip.background { background: rgba(20,20,21,.93); border: 1px solid rgba(255,255,255,.18); border-radius: 8px; }
.card, .pill, .field, .mode, .cap, .round { background-color: rgba(255,255,255,.075); background-image: linear-gradient(to bottom, rgba(255,255,255,.095), rgba(255,255,255,.015)); box-shadow: inset 0 1px rgba(255,255,255,.24), inset 0 0 0 1px rgba(255,255,255,.07); }
.pill:hover, .round:hover, .note:hover, .mode:hover { background-color: rgba(255,255,255,.14); background-image: linear-gradient(to bottom, rgba(255,255,255,.13), rgba(255,255,255,.03)); }
.card { border-radius: 13px; } .pill, .field { border-radius: 11px; } .mode { border-radius: 11px; } .dockbtn { border-radius: 11px; }
.round.on, .mode.on, .round.on:hover { background-color: ACCENT; background-image: linear-gradient(to bottom, rgba(255,255,255,.34), rgba(255,255,255,0)); box-shadow: inset 0 1px rgba(255,255,255,.6), 0 2px 10px alpha(ACCENT,.35); }
.appcell.on, .peek.over, .emo.on, .stat.on, .dockbtn:hover, row:selected { background-color: rgba(255,255,255,.12); background-image: linear-gradient(to bottom, rgba(255,255,255,.12), rgba(255,255,255,.02)); box-shadow: inset 0 1px rgba(255,255,255,.28), inset 0 0 0 1px rgba(255,255,255,.07); }
scale highlight { background: linear-gradient(to right, alpha(ACCENT,.65), ACCENT); }
switch { background: rgba(255,255,255,.13); border: 1px solid rgba(255,255,255,.14); border-radius: 99px; min-width: 44px; min-height: 22px; padding: 2px; box-shadow: none; outline: none; } switch image { color: transparent; -gtk-icon-transform: scale(0); }
switch slider { background: #f4f4f4; border: none; border-radius: 99px; min-width: 18px; min-height: 18px; box-shadow: none; } switch:checked { background: ACCENT; } switch:disabled { opacity: .4; }
.title { font-size: 20px; font-weight: 600; } .tab { padding: 9px 12px; border-radius: 11px; } .tab.on { background: rgba(255,255,255,.12); box-shadow: inset 0 1px rgba(255,255,255,.22); } .main { background: ACCENT; padding: 8px 18px; border-radius: 11px; } .main * { color: #1a1a1a; font-weight: 600; } .main:hover { background: shade(ACCENT, 1.1); } .main:disabled { background: rgba(255,255,255,.08); } .main:disabled * { color: rgba(255,255,255,.4); }
.mplay { padding: 5px 8px; } .mplay:hover { background: none; } .mplay:hover image { opacity: .7; } .mplay:active image { opacity: .5; } .mplay.lit image { color: #1ed760; } .slim { padding: 3px 7px 3px 12px; } .slim entry { min-height: 28px; padding: 0; font-size: 13px; } .place { padding: 3px 8px; border-radius: 8px; } .place:hover, .task.on { background: rgba(255,255,255,.12); } .task { border-radius: 9px; padding: 0 6px; } .task .bare { padding: 3px 0; min-height: 22px; } .gone { padding: 4px; border-radius: 99px; } .gone:hover { background: rgba(255,255,255,.18); } .plus { background: ACCENT; border-radius: 99px; padding: 5px; min-width: 14px; min-height: 14px; } .plus image { color: #161616; } .paper .plus image { -gtk-icon-shadow: none; } .wipe { padding: 1px 9px; } .pill.chosen { background: ACCENT; } .pill.chosen * { color: #161616; } .cross { background: rgba(0,0,0,.6); border-radius: 99px; padding: 5px; min-width: 12px; min-height: 12px; } .cross:hover { background: rgba(0,0,0,.85); } .choice { padding: 10px; border-radius: 14px; } .choice:hover { background: rgba(255,255,255,.14); } .err { color: #ff9a9a; } .good, .good image { color: ACCENT; } .bar { background: rgba(255,255,255,.07); border-radius: 13px; padding: 10px 14px; }
"""
def css(): return CSS.replace('ACCENT', cfg['accent']).encode()

# ---------- helpers ----------
def cls(w, *names):
    for n in names: w.get_style_context().add_class(n)
    return w
def label(t, *names, x=0, wrap=False, ell=True, chars=-1):
    l = Gtk.Label(label=t, xalign=x); cls(l, *names)
    if ell: l.set_ellipsize(Pango.EllipsizeMode.END)
    if chars > 0: l.set_max_width_chars(chars)
    if wrap: l.set_line_wrap(True); l.set_lines(2); l.set_justify(Gtk.Justification.CENTER)
    return l
def box(v=False, s=0, *kids):
    b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL if v else Gtk.Orientation.HORIZONTAL, spacing=s)
    for k in kids: b.pack_start(k, False, False, 0)
    return b
def sym(n, px=16):
    i = Gtk.Image.new_from_icon_name(n + '-symbolic', Gtk.IconSize.MENU); i.set_pixel_size(px); return i
def draw_battery(cr, pc, plug):
    """Lying down, 26 x 14: filled as far as it is charged, a bolt while it charges, red when it runs out."""
    cr.save(); cr.translate(.75, 1.25); rounded(cr, 21.5, 11.5, 3.6); cr.restore(); cr.set_source_rgba(1, 1, 1, .62); cr.set_line_width(1.2); cr.stroke()
    cr.new_path(); cr.arc(23.3, 7, 2.1, -math.pi/2, math.pi/2); cr.close_path(); cr.set_source_rgba(1, 1, 1, .62); cr.fill()
    w = 17.5*min(100, max(0, pc))/100; low = pc <= 15 and not plug
    if w: cr.save(); cr.translate(2.75, 3.25); rounded(cr, 17.5, 7.5, 1.9); cr.clip(); cr.rectangle(0, 0, max(w, 2), 7.5); cr.set_source_rgb(*((1, .42, .42) if low else (.36, .86, .50) if plug else (1, 1, 1))); cr.fill(); cr.restore()
    if plug:
        cr.new_path()
        for x, y in ((12.9, .6), (7.9, 7.7), (11.1, 7.7), (10.1, 13.4), (15.1, 6.2), (11.9, 6.2)): cr.line_to(x, y)
        cr.close_path(); cr.set_line_join(cairo.LINE_JOIN_ROUND); cr.set_source_rgba(0, 0, 0, .75); cr.set_line_width(1.8); cr.stroke_preserve(); cr.set_source_rgb(1, 1, 1); cr.fill()
def draw_glyph(cr, kind, on=False, off=False, acc=(1, 1, 1)):
    """Icons of the strip that go with the battery, 18 x 18. menu: two sliders. shield: filled with a tick while a VPN is on. bell: filled when something is new, crossed out when quiet."""
    cr.new_path(); cr.set_line_width(1.4); cr.set_line_cap(cairo.LINE_CAP_ROUND); cr.set_line_join(cairo.LINE_JOIN_ROUND); cr.set_source_rgba(1, 1, 1, .55 if off else .95)
    if kind == 'menu':
        for y, x in ((5.2, 11.9), (12.8, 6.1)):
            cr.save(); cr.translate(1.7, y - 2.9); rounded(cr, 14.6, 5.8, 2.9); cr.restore(); cr.set_source_rgba(1, 1, 1, .62); cr.set_line_width(1.2); cr.stroke(); cr.arc(x + (1.5 if x > 9 else -1.5), y, 1.75, 0, 7); cr.set_source_rgb(1, 1, 1); cr.fill()
    elif kind == 'shield':
        cr.move_to(9, 1.6); cr.curve_to(10.9, 3, 13.1, 3.7, 15.2, 3.8); cr.curve_to(15.6, 9.6, 13.8, 14.1, 9, 16.5); cr.curve_to(4.2, 14.1, 2.4, 9.6, 2.8, 3.8); cr.curve_to(4.9, 3.7, 7.1, 3, 9, 1.6); cr.close_path()
        if on: cr.set_source_rgb(*acc); cr.fill_preserve(); cr.stroke(); cr.set_source_rgb(.08, .08, .1); cr.set_line_width(1.8); cr.move_to(6, 9); cr.line_to(8.2, 11.2); cr.line_to(12.1, 6.8); cr.stroke()
        else: cr.stroke(); cr.arc(9, 7.7, 1.5, 0, 7); cr.fill(); cr.move_to(9, 8.6); cr.line_to(9, 11.2); cr.stroke()
    else:
        cr.move_to(2.9, 13); cr.curve_to(4.6, 11.4, 4.3, 9.4, 4.5, 7.3); cr.curve_to(4.9, .2, 13.1, .2, 13.5, 7.3); cr.curve_to(13.7, 9.4, 13.4, 11.4, 15.1, 13); cr.close_path()
        if on and not off: cr.fill_preserve()
        cr.stroke(); cr.arc(9, 14.3, 2, .35, math.pi - .35); cr.stroke()
        if off: cr.set_source_rgba(1, 1, 1, .9); cr.move_to(2.4, 2.4); cr.line_to(15.6, 16.2); cr.stroke()
def btn(child, cb, *names, tip=None):
    b = Gtk.Button(); b.add(child); b.set_relief(Gtk.ReliefStyle.NONE); b.set_can_focus(False); cls(b, *names)   # no focus: a stray Space must not press it
    if cb: b.connect('clicked', lambda *_: cb())
    if tip: b.set_tooltip_text(tip)
    return b
def pad(w, t=0, r=0, b=0, l=0):
    w.set_margin_top(t); w.set_margin_end(r); w.set_margin_bottom(b); w.set_margin_start(l); return w
def app_img(icon, px):
    i = Gtk.Image()
    try:
        if isinstance(icon, Gio.FileIcon):
            i.set_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_size(icon.get_file().get_path(), px, px)); return i
        info = icon and Gtk.IconTheme.get_default().lookup_by_gicon(icon, px, Gtk.IconLookupFlags.FORCE_SIZE)
        if info: i.set_from_pixbuf(info.load_icon()); return i
    except GLib.Error: pass
    i.set_from_icon_name('application-x-executable', Gtk.IconSize.DND); i.set_pixel_size(px); return i
def spawn(*cmd):
    try: subprocess.Popen(cmd, start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=HOME)
    except OSError as e: print('cannot run', cmd[0], e, file=sys.stderr)
def sh(*cmd):
    try: return subprocess.run(cmd, capture_output=True, text=True, timeout=8, env={**os.environ, 'LC_ALL': 'C'}).stdout
    except (OSError, subprocess.TimeoutExpired): return ''
def profile():
    """Power profile. Asked over D-Bus: the powerprofilesctl command needs a fifth of a second to start."""
    for n in ('org.freedesktop.UPower.PowerProfiles', 'net.hadess.PowerProfiles'):
        try: return Gio.bus_get_sync(Gio.BusType.SYSTEM).call_sync(n, '/' + n.replace('.', '/'), 'org.freedesktop.DBus.Properties', 'Get', GLib.Variant('(ss)', (n, 'ActiveProfile')), None, 0, 700, None).unpack()[0]
        except GLib.Error: pass
    return sh('powerprofilesctl', 'get').strip()
def bg(work, done=None):
    def run():
        r = work()
        if done: GLib.idle_add(lambda: done(r) and False)
    threading.Thread(target=run, daemon=True).start()
def launch(app, files=None):
    try: app.launch_uris(files or [], Gdk.Display.get_default().get_app_launch_context())
    except GLib.Error as e: print(e.message, file=sys.stderr)
def ago(ts):
    s = max(0, time.time() - ts)
    for n, u in ((86400, 'd'), (3600, 'h'), (60, 'min')):
        if s >= n: return f'{int(s//n)} {u} ago'
    return 'just now'
def lean():
    """The C library keeps freed memory for later. Few pools, big pieces go straight back to the system."""
    try:
        import ctypes; c = ctypes.CDLL('libc.so.6'); c.mallopt(-8, 2); c.mallopt(-3, 128 << 10); c.mallopt(-1, 256 << 10); return lambda: c.malloc_trim(0) and False
    except (OSError, AttributeError): return lambda: False   # another C library
trim = lean()
SCREEN = []
def screen_size():
    if not SCREEN:   # asked all the time, changes hardly ever
        d = Gdk.Display.get_default(); g = (d.get_primary_monitor() or d.get_monitor(0)).get_geometry()
        if not getattr(d, 'heard', 0): d.heard = 1; [Gdk.Screen.get_default().connect(s, lambda *_: SCREEN.clear()) for s in ('size-changed', 'monitors-changed')]
        SCREEN[:] = g.x, g.y, g.width, g.height
    return tuple(SCREEN)
def pointer(): return Gdk.Display.get_default().get_default_seat().get_pointer().get_position()[1:]
def rounded(cr, w, h, rad, top=True, bottom=True):
    cr.new_sub_path()
    t, b = rad if top else .01, rad if bottom else .01
    for x, y, a, r in ((w-t, t, -90, t), (w-b, h-b, 0, b), (b, h-b, 90, b), (t, t, 180, t)):
        cr.arc(x, y, r, a*3.14159265/180, (a+90)*3.14159265/180)
    cr.close_path()

class Apps:
    """Installed apps plus window-class lookup."""
    def __init__(self):
        self.mon = Gio.AppInfoMonitor.get(); self.mon.connect('changed', lambda *_: self.load()); self.load()
    def load(self):
        self.by_id, self.by_class = {}, {}
        for a in Gio.AppInfo.get_all():
            i = (a.get_id() or '').removesuffix('.desktop')
            if not i: continue
            self.by_id[i] = a
            wm = a.get_startup_wm_class(); exe = os.path.basename(a.get_executable() or '')
            if wm: self.by_class[wm.lower()] = i
            self.by_class.setdefault(i.lower(), i)
            if a.should_show() and exe not in ('sh', 'bash', 'env', 'google-chrome', 'qterminal', 'x-terminal-emulator'): self.by_class.setdefault(exe.lower(), i)
        self.shown = sorted((a for a in self.by_id.values() if a.should_show()), key=lambda a: a.get_display_name().lower())
    def for_window(self, w):
        for c in (w.get_class_instance_name(), w.get_class_group_name()):
            i = c and self.by_class.get(c.lower())
            if i: return i
        return 'win:' + (w.get_class_group_name() or w.get_name() or '?')

# ---------- windows ----------
class Scene:
    """Blurred picture of what lies behind the glass, small, with its place on the screen."""
    def __init__(self, im, x, y, soft=False):
        """soft: for cards that open over windows. More blur and less light, so text behind does not fight with ours."""
        w, h = im.size; s = im.resize((max(1, w//4), max(1, h//4)), Image.BOX); n = 24; a = np.asarray(s); a = np.pad(a, ((n, n), (n, n), (0, 0)), 'edge'); c = min(1, max(0, cfg['clear']))   # padded, or the blur goes dark at the edges
        a = np.asarray(Image.fromarray(a).filter(ImageFilter.GaussianBlur(9 if soft else 6 - 4*c)), np.float32)[n:-n, n:-n]/255
        l = (a @ np.array([.3, .59, .11], np.float32))[..., None]; cap = (.07 + .57*c)*(.7 if soft else 1)
        a = np.clip(l + (a - l)*1.2, 0, 1)/np.sqrt(1 + (l/cap)**2)*(.5 + .22*c)   # a bit of black for the text, and see-through: dark places stay as they are, bright ones are dimmed just enough for white text
        s = Image.fromarray((np.clip(a, 0, 1)*255 + .5).astype(np.uint8))
        self.x, self.y, self.w, self.h = x, y, w, h; self.kx, self.ky = w/s.width, h/s.height
        self.pix = GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(s.tobytes()), GdkPixbuf.Colorspace.RGB, False, 8, s.width, s.height, s.width*3)
    @classmethod
    def grab(cls, x, y, w, h, fold=0, soft=True):
        """What the screen shows there now. fold: mirror that many pixels on below, where a bar of ours covers the view."""
        r = Gdk.get_default_root_window(); x0, y0 = max(0, x), max(0, y); w, h = min(w, r.get_width() - x0), min(h, r.get_height() - y0); p = Gdk.pixbuf_get_from_window(r, x0, y0, w, h) if w > 0 and h > fold else None
        if not p: return None
        m = 'RGBA' if p.get_has_alpha() else 'RGB'; im = Image.frombytes(m, (p.get_width(), p.get_height()), p.get_pixels(), 'raw', m, p.get_rowstride()).convert('RGB')
        if fold: t = Image.new('RGB', (w, h + fold)); t.paste(im, (0, 0)); t.paste(im.crop((0, h - fold, w, h)).transpose(Image.FLIP_TOP_BOTTOM), (0, h)); im = t
        return cls(im, x0, y0, soft)
ACCENT = tuple(int(cfg['accent'][i:i+2], 16)/255 for i in (1, 3, 5))

class Glass(Gtk.Window):
    """Clear glass: what lies behind, a little blurred and dimmed, soft white light inside, a bright rim. A card and the strip it stands on share one frame, so light and rim run through both."""
    radius = 16; top = bottom = True; tint = (.05, .05, .053, .90); glow = 1; spot_at = None
    LIGHT = ((-.02, -.10, .90, (1, 1, 1), .11), (1.02, 1.08, .75, (1, 1, 1), .07))   # x, y, reach, colour, strength
    def frame(self, W, H): return 0, 0, W, H
    def move(self, x, y):
        if (x, y) != self.spot_at: self.spot_at = (x, y); self.back and self.queue_draw()
        super().move(x, y)
    def __init__(self, hint):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.set_type_hint(hint); self.set_decorated(False); self.set_resizable(False)
        self.set_skip_taskbar_hint(True); self.set_skip_pager_hint(True); self.set_keep_above(True); self.stick()
        self.set_app_paintable(True); self.back = None
        v = self.get_screen().get_rgba_visual()
        if v: self.set_visual(v)
        self.connect('draw', self.paint)
    def paint(self, w, cr):
        W, H = self.get_allocated_width(), self.get_allocated_height()
        cr.set_operator(cairo.OPERATOR_SOURCE); cr.set_source_rgba(0, 0, 0, 0); cr.paint(); cr.set_operator(cairo.OPERATOR_OVER)
        ox, oy, FW, FH = self.frame(W, H); b = self.back
        def shape(d, rad): cr.translate(ox + d, oy + d); rounded(cr, FW - 2*d, FH - 2*d, rad); cr.translate(-ox - d, -oy - d)
        cr.save(); shape(0, self.radius); cr.clip()
        if b:
            x, y = self.spot_at or self.get_position(); cr.save(); cr.translate(b.x - x, b.y - y); cr.scale(b.kx, b.ky); Gdk.cairo_set_source_pixbuf(cr, b.pix, 0, 0); cr.get_source().set_extend(cairo.EXTEND_PAD); cr.get_source().set_filter(cairo.FILTER_BILINEAR); cr.paint(); cr.restore()
        else: cr.set_source_rgba(*self.tint); cr.paint()
        cr.set_operator(cairo.OPERATOR_SCREEN)
        for lx, ly, reach, col, v in self.LIGHT:   # ellipses that follow the shape of the pane
            cr.save(); cr.translate(ox + lx*FW, oy + ly*FH); cr.scale(max(FW*reach, 1), max(FH*reach, 70)); g = cairo.RadialGradient(0, 0, 0, 0, 0, 1)
            for t in (0, .25, .5, .75, 1): g.add_color_stop_rgba(t, *col, v*self.glow*(1 - t)**2)
            cr.set_source(g); cr.paint(); cr.restore()
        g = cairo.LinearGradient(0, oy, 0, oy + min(FH, 120)); g.add_color_stop_rgba(0, 1, 1, 1, .13); g.add_color_stop_rgba(.3, 1, 1, 1, .045); g.add_color_stop_rgba(1, 1, 1, 1, 0); cr.set_source(g); cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        for d, lw, v in ((3, 6, .035), (1.5, 1, .10)): shape(d, self.radius - d); cr.set_source_rgba(1, 1, 1, v); cr.set_line_width(lw); cr.stroke()   # light caught in the edge
        g = cairo.LinearGradient(ox, oy, ox + FW, oy + FH)
        for t, c in ((0, (1, 1, 1, .85)), (.22, (1, 1, 1, .34)), (.55, (1, 1, 1, .15)), (.82, (1, 1, 1, .26)), (1, (1, 1, 1, .62))): g.add_color_stop_rgba(t, *c)
        shape(.5, self.radius - .5); cr.set_source(g); cr.set_line_width(1); cr.stroke()
        if not self.top: cr.set_source_rgba(1, 1, 1, .10); cr.rectangle(12, 0, W - 24, 1); cr.fill()
        cr.restore()
        return False

class Popup(Glass):
    """Closes on Esc or focus loss. Blurs whatever is behind it when it opens."""
    radius = 20
    def __init__(self, shell):
        super().__init__(Gdk.WindowTypeHint.UTILITY); self.shell = shell; self.closed_at = self.opened = 0; self.menu_open = self.held = False; self.connect('button-press-event', self.outside); self.connect('grab-broken-event', self.broken)
        self.connect('focus-out-event', lambda *_: GLib.timeout_add(60, self.lost)); self.connect('key-press-event', self.key)
        self.connect('delete-event', lambda *_: self.close_() or True)
        self.connect('focus-in-event', lambda *_: [p.close_() for p in shell.popups if p is not self] and False)
    def lost(self):
        if self.get_visible() and not self.is_active() and not self.menu_open:
            # right after opening, focus can bounce to the window behind the card that just closed: ask again
            if time.time() - self.opened < .5: self.present_with_time(GdkX11.x11_get_server_time(self.get_window())); GLib.timeout_add(200, self.lost)
            else: self.close_()
        return False
    def key(self, w, e):
        if e.keyval == Gdk.KEY_Escape: self.close_(); return True
        return False
    def close_(self):
        if self.held: self.held = False; Gdk.Display.get_default().get_default_seat().ungrab()
        if self.get_visible(): self.hide(); self.closed_at = time.time(); self.shell.bars_update()
    def take_pointer(self):
        """Take the pointer like a menu does, so a click anywhere else reaches us and closes the card."""
        if not self.get_visible(): return False
        if self.held or self.menu_open: return True
        self.held = Gdk.Display.get_default().get_default_seat().grab(self.get_window(), Gdk.SeatCapabilities.ALL_POINTING, True, None, None, None) == Gdk.GrabStatus.SUCCESS
        return not self.held   # busy while a button is still down: try again
    def outside(self, _, e):
        x, y = self.get_window().get_origin()[1:]; a = self.get_allocation()
        if x <= e.x_root < x + a.width and y <= e.y_root < y + a.height: return False
        self.close_()
        if e.button == 1: self.shell.press_at(e.x_root, e.y_root)
        return True
    def toggle(self):
        self.shell.cooled = True; self.shell.cool()   # a real opening ends the warming up
        if self.get_visible(): return self.close_()
        if time.time() - self.closed_at < .25: return
        seen = bool(self.shell.peek.key) or any(p.get_visible() for p in self.shell.popups); self.shell.peek.close_()
        for p in self.shell.popups: p is self or p.close_()
        if seen: GLib.timeout_add(50, lambda: self.reveal() and False)   # let the closed card leave the picture behind the glass
        else: self.reveal()
    def reveal(self):
        if self.get_visible(): return
        self.refresh(); self.get_child().show_all(); self.after_show()
        _, n = self.get_preferred_size(); X, Y, W, H = screen_size()
        x, y = self.place(X, Y, W, H, n.width, n.height); self.grab_back(x, y, n.width, n.height)
        self.opened = time.time(); self.move(x, y); self.show(); self.move(x, y)
        self.present_with_time(GdkX11.x11_get_server_time(self.get_window())); self.shell.bars_update(); GLib.timeout_add(20, self.take_pointer)
    def after_show(self): self.set_focus(None)   # a stray Space or Enter must not press a button
    def broken(self, _, e):   # a menu took the pointer, take it back when that is gone
        if self.held: self.held = False; GLib.timeout_add(150, self.take_pointer)
        return False
    def grab_back(self, x, y, w, h):
        self.spot_at = (x, y); self.back = Scene.grab(x, y, w, h)
    def app_menu(self, app, ev):
        i = app.get_id().removesuffix('.desktop'); m = Gtk.Menu()
        for key, name in (('pinned', 'Start'), ('dock', 'dock')):
            on = i in cfg[key]; it = Gtk.MenuItem(label=f'Unpin from {name}' if on else f'Pin to {name}')
            def flip(_, key=key, on=on):
                cfg[key] = [k for k in cfg[key] if k != i] if on else cfg[key] + [i]
                save_cfg(); self.shell.dock.rebuild(); self.refresh(); self.get_child().show_all(); self.after_show()
            it.connect('activate', flip); m.append(it)
        self.pop_menu(m, ev)
    def pop_menu(self, m, ev):
        self.menu_open = True
        def done(*_): self.menu_open = False; GLib.timeout_add(150, self.lost); self.held = False; GLib.timeout_add(150, self.take_pointer)
        m.connect('deactivate', done); m.attach_to_widget(self); m.show_all(); m.popup_at_pointer(ev)

class Start(Popup):
    def __init__(self, shell):
        super().__init__(shell); self.page = 'pins'
        head = pad(box(False, 10), 5, 16, 5, 14)
        av = Gtk.DrawingArea(); av.set_size_request(26, 26); self.av = av; self.load_face()
        def draw(_, cr):
            cr.arc(13, 13, 13, 0, 6.2832)
            if self.face: Gdk.cairo_set_source_pixbuf(cr, self.face, 0, 0)
            else: cr.set_source_rgb(.3, .3, .3)
            cr.fill()
        av.connect('draw', draw); av.set_valign(Gtk.Align.CENTER)
        import pics; self.me = label(pics.my_name(), 'h')
        me = btn(box(False, 10, av, self.me), lambda: shell.open_settings('you'), tip='Change your picture and the look of the desktop'); head.pack_start(me, False, False, 0); head.pack_start(Gtk.Box(), True, True, 0)
        def go(*c): return lambda: (self.close_(), spawn(*c))
        head.pack_start(btn(sym('emblem-system'), go(*desk.SETTINGS), tip='Settings'), False, False, 0)
        head.pack_start(btn(sym('system-shutdown'), go(*desk.LOGOUT), tip='Power'), False, False, 0)
        self.body = pad(box(True, 0), 14, 18, 14, 18); self.body.set_size_request(444, 500)
        self.add(box(True, 0, head, cls(Gtk.Box(), 'line'), self.body))
    def load_face(self):
        try: self.face = GdkPixbuf.Pixbuf.new_from_file_at_scale(HOME + '/.face', 26, 26, False)
        except GLib.Error: self.face = None
        self.av.queue_draw()
    def place(self, X, Y, W, H, w, h): return X + 8, Y + H - h - 62
    def close_(self): super().close_(); self.page = 'pins'
    def key(self, w, e):
        if super().key(w, e): return True
        u = Gdk.keyval_to_unicode(e.keyval)
        if u > 32 and not e.state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.MOD1_MASK):
            self.shell.search.open_with(chr(u)); return True   # stays open until search takes the focus, so no key is lost
        return False
    def flip(self, page): self.page = page; self.refresh(); self.get_child().show_all()
    def title(self, text, right=None, cb=None):
        t = box(False, 0); t.pack_start(pad(label(text, 'h'), 4, 0, 4, 6), True, True, 0)
        if right: t.pack_start(btn(label(right, 'small'), cb), False, False, 0)
        return t
    def run(self, a): self.close_(); launch(a)
    def refresh(self):
        for c in self.body.get_children(): c.destroy()
        (self.pins if self.page == 'pins' else self.all)()
    def pins(self):
        self.body.pack_start(self.title('Pinned', 'All  ›', lambda: self.flip('all')), False, False, 0)
        g = Gtk.Grid(column_homogeneous=True, row_spacing=4)
        apps = [self.shell.apps.by_id[i] for i in cfg['pinned'] if i in self.shell.apps.by_id]
        for n, a in enumerate(apps[:18]):
            l = label(a.get_display_name(), 'small', x=.5, wrap=True, chars=9); l.set_size_request(66, 32); l.set_yalign(0)
            b = btn(box(True, 6, app_img(a.get_icon(), 30), l), lambda a=a: self.run(a), tip=a.get_display_name()); b.set_size_request(74, -1)
            b.connect('button-press-event', lambda _, e, a=a: e.button == 3 and (self.app_menu(a, e) or True)); g.attach(b, n % 6, n//6, 1, 1)
        self.body.pack_start(pad(g, 6, 0, 10), False, False, 0)
        self.body.pack_start(self.title('Recommended'), False, False, 0)
        g = Gtk.Grid(column_homogeneous=True, column_spacing=6, row_spacing=2); n = 0
        items = sorted((i for i in Gtk.RecentManager.get_default().get_items() if i.is_local()), key=lambda i: -i.get_modified())
        for it in items:
            if n == 6: break
            if not it.exists(): continue
            t = box(True, 0, label(it.get_display_name(), chars=20), label(ago(it.get_modified()), 'dim', 'small'))
            b = btn(box(False, 12, app_img(it.get_gicon(), 26), t), lambda u=it.get_uri(): (self.close_(), spawn('xdg-open', u)), tip=it.get_uri_display())
            g.attach(b, n % 2, n//2, 1, 1); n += 1
        self.body.pack_start(pad(g, 4) if n else pad(label('Files you open will show here.', 'dim'), 6, 0, 0, 6), False, False, 0)
    def all(self):
        self.body.pack_start(self.title('All apps', '‹  Back', lambda: self.flip('pins')), False, False, 0)
        lst = box(True, 0); sc = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER); sc.add(lst); self.body.pack_start(sc, True, True, 4)
        apps = iter(list(self.shell.apps.shown)); body = self.body.get_children()[-1]
        def more():   # fill in slices, the Kali menu is long
            if body.get_parent() is None: return False
            for _ in range(15):
                a = next(apps, None)
                if a is None: return False
                b = btn(box(False, 12, app_img(a.get_icon(), 24), label(a.get_display_name())), lambda a=a: self.run(a))
                b.connect('button-press-event', lambda _, e, a=a: e.button == 3 and (self.app_menu(a, e) or True)); b.show_all(); lst.pack_start(b, False, False, 0)
            return True
        more(); GLib.idle_add(more)

OWN = (('Heat', 'sensors-temperature', 'cool', 'hot temperature cpu slow cool'), ('Screen time and data', 'x-office-calendar', 'usage', 'usage hours internet data mb traffic'), ('Study mode', 'alarm', 'study', 'focus learn quiet'), ('Text shortcuts', 'input-keyboard', 'snippets', 'snippets abbreviations typing'), ('Voice typing', 'audio-input-microphone', 'voice', 'speak dictate dictation speech'), ('Copy text from the screen', 'accessories-text-editor', 'words', 'ocr read'), ('Pick a colour', 'applications-graphics', 'colour', 'color picker hex'), ('Memory', 'utilities-system-monitor', 'memory', 'ram slow heavy apps'), ('Timetable', 'x-office-calendar', 'timetable', 'classes lectures school week'), ('Phone', 'phone', 'phone', 'android kde connect send files'), ('Quick settings', 'emblem-system', 'quick', 'wifi wi-fi bluetooth headphones volume brightness'), ('Battery', 'battery-good', 'battery', 'power charge'), ('Backgrounds', 'preferences-desktop-wallpaper', 'backgrounds', 'wallpaper picture'), ('Clipboard', 'edit-paste', 'clipboard', 'copied history'), ('Emoji', 'face-smile', 'emoji', 'smiley'),
    ('Screenshot', 'camera-photo', 'shot', 'capture'), ('Record the screen', 'media-record', 'record', 'video capture'), ('Focus timer', 'alarm', 'focus', 'pomodoro'), ('Saved layouts', 'view-grid', 'layouts', 'windows'), ('All windows', 'view-app-grid', 'overview', 'overview workspaces'), ('Shortcuts', 'input-keyboard', 'keys', 'keyboard help'), ('Calendar', 'x-office-calendar', 'calendar', 'events date'), ('Glassbar settings', 'preferences-system', 'settings', 'look accent dock widgets update backup login lock'))
class Search(Popup):
    W = 620
    def __init__(self, shell):
        super().__init__(shell); self.wait = 0; self.at = None; self.coming = self.hasty = False; self.indexed = 0; self.indexing = False; self.seed = ''
        self.entry = Gtk.Entry(placeholder_text='Search apps, files, the web, or type a sum'); self.entry.connect('changed', lambda *_: self.fill())
        top = pad(box(False, 12), 9, 16, 9, 16); top.pack_start(sym('edit-find'), False, False, 0); top.pack_start(self.entry, True, True, 0)
        self.list = Gtk.ListBox(); self.list.connect('row-activated', lambda _, r: self.go(r))
        self.list.set_header_func(self.header); self.hold = pad(box(True, 0, self.list), 4, 6, 6, 6); self.hold.set_size_request(self.W, 330)
        foot = pad(box(False, 18, *(label(t, 'dim', 'small') for t in ('Enter: open', 'Ctrl+Enter: show in folder', 'Esc: close'))), 7, 16, 8, 16)
        self.add(box(True, 0, top, cls(Gtk.Box(), 'line'), self.hold, cls(Gtk.Box(), 'line'), foot))
    def place(self, X, Y, W, H, w, h): return X + (W-w)//2, Y + int(H*.21)
    def header(self, r, prev):
        r.set_header(pad(label(r.sect, 'dim', 'small'), 7, 0, 4, 8) if not prev or prev.sect != r.sect else None)
        if r.get_header(): r.get_header().show()
    def open_with(self, text):
        if self.get_visible(): self.entry.set_text(self.entry.get_text() + text); self.entry.set_position(-1); return
        self.seed += text
        for p in self.shell.popups:   # the start menu stays until this card has the keyboard, so no letter goes to the app behind
            if p.held: p.held = False; Gdk.Display.get_default().get_default_seat().ungrab()
        self.reveal()
    def refresh(self):
        self.entry.set_text(self.seed); self.seed = ''; self.fill()
        if not self.indexing and time.time() - self.indexed > 600: self.indexing = True; bg(self.index, self.got)
    def after_show(self): self.entry.grab_focus_without_selecting(); self.entry.set_position(-1)
    def index(self):
        """In its own process, so what it needs is given back when it ends."""
        subprocess.run([sys.executable, HERE + '/finder.py', '--index', *([] if cfg['inside'] else ['--no-text'])], stdout=subprocess.DEVNULL)
    def got(self, _):
        self.indexed = time.time(); self.indexing = False
        if self.get_visible() and self.entry.get_text(): self.ask()
    def ask(self):
        """Files come from the disk a moment after the rest."""
        if self.wait: GLib.source_remove(self.wait)
        q = self.entry.get_text().strip(); self.wait = 0; self.coming = len(q) > 1
        def go():
            self.wait = 0; import finder; bg(lambda: finder.search(q), lambda r: self.files(q, r)); return False
        if self.coming: self.wait = GLib.timeout_add(70, go)
    def files(self, q, r):
        if q != self.entry.get_text().strip() or not self.get_visible(): return
        self.coming = False; old = self.list.get_selected_row(); moved = old and old.get_index() > 0; rows = self.list.get_children()
        for w in [w for w in rows if w.sect.startswith(('Files', 'Inside'))]:
            if w is old: moved = False
            self.list.remove(w)
        self.at = sum(w.sect != 'Web' for w in self.list.get_children()); names, found = r
        def put(sect, p, d, sub): self.add_row(sect, app_img(Gio.ThemedIcon.new('folder') if d else Gio.content_type_get_icon(Gio.content_type_guess(p, None)[0]), 22), os.path.basename(p), sub, lambda: spawn('xdg-open', p), p)
        for p, d in names: put('Files (still looking around)' if self.indexing and not self.indexed else 'Files', p, d, os.path.dirname(p).replace(HOME, '~', 1))
        for p, t in found if cfg['inside'] else (): put('Inside files', p, False, t)
        self.at = None; self.list.show_all(); self.list.invalidate_headers(); moved and old.get_parent() or self.list.select_row(self.list.get_row_at_index(0))
        if self.hasty: self.hasty = False; self.go(self.list.get_selected_row())
    def add_row(self, sect, icon, text, sub, act, path=None):
        t = box(True, 0, label(text)); t.set_valign(Gtk.Align.CENTER)
        if sub: t.pack_start(label(sub, 'dim', 'small'), False, False, 0)
        b = box(False, 12); b.pack_start(icon, False, False, 0); b.pack_start(t, True, True, 0); b.pack_start(label('Enter', 'dim', 'small', 'hit'), False, False, 0)
        r = Gtk.ListBoxRow(); r.add(b); r.sect, r.act, r.path = sect, act, path
        if self.at is None: self.list.add(r)
        else: self.list.insert(r, self.at); self.at += 1
    def fill(self):
        for c in self.list.get_children(): c.destroy()
        q = self.entry.get_text().strip(); ql = q.lower(); apps = []; self.hasty = False; self.ask()
        for a in self.shell.apps.shown:
            n = a.get_display_name().lower(); kw = ' '.join(a.get_keywords() or []).lower()
            s = 0 if n.startswith(ql) else 1 if ' ' + ql in ' ' + n else 2 if ql in n else 3 if len(ql) > 2 and ql in kw else None
            if ql and s is not None: apps.append((s, len(n), n, a))
        if not ql: hits = [self.shell.apps.by_id[i] for i in cfg['pinned'] if i in self.shell.apps.by_id][:6]
        else: hits = [x[3] for x in sorted(apps, key=lambda x: x[:3])[:4]]
        for l in self.shell.layouts.all if len(ql) > 1 else ():
            if ql in l['name'].lower() or ql in 'layout': self.add_row('Saved layouts', sym('view-grid', 20), l['name'], 'Opens ' + ', '.join(dict.fromkeys(a.get_display_name() for a in (self.shell.apps.by_id.get(v['app']) for v in l['wins']) if a)), lambda l=l: self.shell.layouts.open(l))
        if (v := calc(q)) is not None: self.add_row('Calculator', sym('accessories-calculator', 20), f'= {v}', 'Enter copies the answer', lambda: self.shell.clips.put(v))
        import extras; m = extras.change(q) if ql else None
        if m: self.add_row('Currency', sym('accessories-calculator', 20), m[0], m[1], lambda: self.shell.clips.put(m[2]))
        elif m is False and time.time() - extras.RATES.get('asked', 0) > 10: extras.RATES['asked'] = time.time(); bg(extras.rates, lambda r: r and self.get_visible() and extras.money(self.entry.get_text()) and self.fill())
        for a in hits: self.add_row('Apps', app_img(a.get_icon(), 22), a.get_display_name(), None, lambda a=a: launch(a))
        for n, ic, act, more in [x for x in OWN if len(ql) > 1 and any(w.startswith(ql) for w in (x[0].lower(), *x[0].lower().split(), *x[3].split()))][:2]: self.add_row('Glassbar', sym(ic, 20), n, None, lambda act=act: GLib.timeout_add(120, lambda: self.shell.activate_action(act) and False))
        if q: self.add_row('Web', sym('edit-find', 18), f'Search the web for “{q}”', 'Google', lambda: spawn('xdg-open', 'https://www.google.com/search?q=' + urllib.parse.quote_plus(q)))
        self.list.show_all(); self.list.select_row(self.list.get_row_at_index(0))
    def go(self, r, reveal=False):
        if not r: return
        if self.coming and r.sect == 'Web' and not self.hasty: self.hasty = True; return   # Enter was faster than the files
        self.close_()
        if reveal and r.path: spawn('xdg-open', os.path.dirname(r.path))
        else: r.act()
    def key(self, w, e):
        if super().key(w, e): return True
        r = self.list.get_selected_row(); k = e.keyval
        if k in (Gdk.KEY_Down, Gdk.KEY_Up, Gdk.KEY_Tab):
            n = len(self.list.get_children()); i = r.get_index() if r else -1
            if n: self.list.select_row(self.list.get_row_at_index((i + (-1 if k == Gdk.KEY_Up else 1)) % n))
            return True
        if k in (Gdk.KEY_Return, Gdk.KEY_KP_Enter): self.go(r, bool(e.state & Gdk.ModifierType.CONTROL_MASK)); return True
        return False

def calc(q): import extras; return extras.calc(q)

class Card(Popup):
    """Sits on the status strip: same width, same surface, bottom edge pinned to it whatever the height."""
    bottom = False; radius = 16
    def frame(self, W, H): return 0, 0, W, H + Bar.H
    def __init__(self, shell):
        super().__init__(shell); self.set_size_request(360, -1)
        self.connect('size-allocate', lambda _, a: (self.pin(a.width, a.height), getattr(shell, 'status', None) and shell.status.queue_draw()))
    def pin(self, w, h):
        X, Y, W, H = screen_size(); self.move(*self.place(X, Y, W, H, w, h))
    def place(self, X, Y, W, H, w, h): return X + W - w - 8, Y + H - h - 8 - Bar.H + 1
    def grab_back(self, x, y, w, h):
        """The whole column above the strip, so the card can grow. The strip shows the same picture while a card is open."""
        X, Y, W, H = screen_size(); sh = self.shell; self.spot_at = (x, y)
        if not (sh.column and any(p is not self and isinstance(p, Card) and time.time() - p.closed_at < .3 for p in sh.popups)): sh.column = Scene.grab(X + W - 368, Y, 360, H - 8 - Bar.H, Bar.H)   # a card that just closed is still in the picture
        self.back = sh.column

class Quick(Card):
    W = 340
    def __init__(self, shell):
        super().__init__(shell); self.busy = True; self.clicked = self.acting = 0; self.d = None; self.nets = False; self.art_url = None; self.tick = 0; self.mp = None
        b = pad(box(True, 8), 10, 10, 10, 10); b.set_size_request(self.W, -1)
        self.wifi = self.tile('network-wireless-signal-excellent', 'Wi-Fi', lambda: self.d and self.t_wifi(), self.t_nets)
        self.bt = self.tile('bluetooth-active', 'Bluetooth', lambda: self.d and self.t_bt(), self.t_blue)
        self.eth = self.tile('network-wired', 'Ethernet', None, lambda: self.out('nm-connection-editor'))
        two = box(False, 8); two.set_homogeneous(True); two.pack_start(self.wifi['w'], True, True, 0); two.pack_start(self.bt['w'], True, True, 0)
        self.netbox = cls(box(True, 0), 'card'); self.asking = None; import near; self.near = near; self.blue = near.Blue(self); b.pack_start(two, False, False, 0); b.pack_start(self.netbox, False, False, 0); b.pack_start(self.blue, False, False, 0); self.cell = self.tile('phone', 'Phone', lambda: shell.toggle_from(shell.phone), lambda: shell.toggle_from(shell.phone)); self.cells = []; two = box(False, 8); two.set_homogeneous(True); two.pack_start(self.eth['w'], True, True, 0); two.pack_start(self.cell['w'], True, True, 0); b.pack_start(two, False, False, 0)
        # media
        self.art = Gtk.Image(); self.m_app, self.m_title, self.m_by, self.m_time = label('', 'dim', 'small', chars=1), label('', 'h', chars=1), label('', 'dim', 'small', chars=1), label('', 'dim', 'small', ell=False)
        self.play = sym('media-playback-start'); self.prog = Gtk.ProgressBar()
        info = box(True, 1, self.m_app, self.m_title, self.m_by); row = box(False, 10); row.pack_start(self.art, False, False, 0); row.pack_start(info, True, True, 0)
        ctl = box(True, 2, box(False, 2, btn(sym('media-skip-backward'), lambda: self.mpris('Previous')), btn(self.play, lambda: self.mpris('PlayPause')), btn(sym('media-skip-forward'), lambda: self.mpris('Next'))), self.m_time)
        self.m_time.set_xalign(.5); ctl.set_valign(Gtk.Align.CENTER); row.pack_start(ctl, False, False, 0); self.media = cls(box(True, 8, row, self.prog), 'card'); b.pack_start(self.media, False, False, 0)
        # sliders
        self.vic = sym('audio-volume-high'); self.vol = self.slider(150, self.set_vol); self.mic = btn(sym('audio-input-microphone', 14), self.t_mic, 'round', 'mini', tip='Microphone')
        self.sink = label('', 'dim', 'small', chars=1); r = box(False, 6); r.pack_start(btn(self.vic, self.t_mute, tip='Mute'), False, False, 0); r.pack_start(self.vol, True, True, 0)
        r.pack_start(self.mic, False, False, 0); r.pack_start(btn(sym('view-list', 14), self.t_apps, 'round', 'mini', tip='Volume per app'), False, False, 0)
        r.pack_start(btn(sym('pan-up', 14), self.t_outs, 'round', 'mini', tip='Output devices'), False, False, 0); self.outbox = box(True, 0); self.outs = False; self.appbox = box(True, 2); self.apps_on = False; self.lanes = {}
        b.pack_start(cls(box(True, 4, r, pad(self.sink, 0, 0, 0, 6), self.appbox, self.outbox), 'card'), False, False, 0)
        r = box(False, 6); r.pack_start(cls(label('1', x=.5), 'num'), False, False, 0); self.bri = self.slider(100, self.set_bri); self.bri.set_range(2, 100); r.pack_start(self.bri, True, True, 0)
        self.bl = next((f'/sys/class/backlight/{d}' for d in (os.listdir('/sys/class/backlight') if os.path.isdir('/sys/class/backlight') else [])), None)
        if self.bl: b.pack_start(cls(box(True, 4, r, pad(label('Brightness', 'dim', 'small'), 0, 0, 0, 6)), 'card'), False, False, 0)
        # toggles
        self.night_on = cfg['night']; self.kb = None; row = box(False, 0); self.tg = {}; known = lambda f: lambda: self.d and f()
        def later(*c): self.close_(); GLib.timeout_add(300, lambda: spawn(*c) and False)   # card must be gone from the picture
        for t in (('night', 'night-light', 'Night light', self.t_night), ('awake', 'weather-clear', 'Keep awake', known(self.t_awake)),
                ('perf', 'power-profile-performance', 'Performance mode', known(self.t_perf)), ('lock', 'system-lock-screen', 'Lock', lambda: self.out(*desk.LOCK)), ('dnd', 'notifications', 'Do not disturb', known(self.t_dnd)),
                ('air', 'airplane-mode', 'Airplane mode', known(self.t_air)), ('keys', 'input-keyboard', 'On-screen keyboard', self.t_keys), ('disp', 'video-display', 'Displays', lambda: self.out(*desk.DISPLAYS)), None,
                ('eq', 'multimedia-equalizer', 'Sound effects', lambda: self.out('easyeffects')), ('shot', 'edit-cut', 'Screenshot', lambda: (self.close_(), GLib.timeout_add(300, lambda: shell.shots.start() and False))), ('study', 'alarm', 'Study mode', lambda: (self.close_(), GLib.timeout_add(300, lambda: shell.study.toggle() and False))), ('set', 'emblem-system', 'Settings', lambda: self.out(*desk.SETTINGS))):
            if not t: g = Gtk.Box(); g.set_size_request(8, -1); row.pack_start(g, False, False, 0); continue
            k, ic, tip, cb = t; self.tg[k] = btn(sym(ic, 13), cb, 'round', 'tiny', tip=tip); row.pack_start(self.tg[k], True, False, 0)
        b.pack_start(pad(row, 2), False, False, 0); self.add(b)
    def tile(self, icon, name, cb, more):
        im = sym(icon); r = btn(im, cb, 'round'); r.set_valign(Gtk.Align.CENTER); s = label('…', 'dim', 'small', chars=1)
        t = box(True, 0, label(name, 'h'), s); t.set_valign(Gtk.Align.CENTER); w = cls(box(False, 10), 'card'); w.pack_start(r, False, False, 0); w.pack_start(t, True, True, 0)
        w.pack_start(btn(sym('pan-down', 12), more), False, False, 0); return dict(w=w, r=r, s=s, i=im)
    def slider(self, top, cb):
        s = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, top, 1); s.set_draw_value(False); s.set_can_focus(False); s.connect('value-changed', lambda s: self.busy or cb(int(s.get_value()))); return s
    def out(self, *c): self.close_(); spawn(*c)
    def do(self, *cmds): self.act(lambda: [sh(*c) for c in cmds])
    def act(self, work):
        """Do it, then read again. Nothing read before it is through may show."""
        self.acting += 1
        def done(_): self.acting -= 1; self.clicked = time.monotonic(); self.poll()
        bg(work, done)
    def on(self, w, v): c = w.get_style_context(); (c.add_class if v else c.remove_class)('on')
    def refresh(self): self.nets = self.outs = self.apps_on = False; self.asking = None; self.blue.open and self.blue.shut(); self.poll(); GLib.timeout_add(1000, self.loop)
    def close_(self): super().close_(); self.blue.open and self.blue.shut()
    def loop(self):
        if self.get_visible(): self.poll(); self.blue.open and self.blue.read(); self.apps_on and bg(self.streams, self.show_apps)
        return self.get_visible()
    def after_show(self): super().after_show(); self.netbox.set_visible(self.nets); self.blue.set_visible(self.blue.open); self.outbox.set_visible(self.outs); self.appbox.set_visible(self.apps_on); self.media.set_visible(bool(self.mp))
    def poll(self):
        """Read the state and show it. What was read before the last click is old news and would flip the button back."""
        t = time.monotonic(); bg(self.read, lambda d: t >= self.clicked and not self.acting and self.show_state(d))
    def read(self):
        """The state of everything on the card. All questions go out at the same time, so it takes as long as the slowest and not as long as all together."""
        from concurrent.futures import ThreadPoolExecutor
        ask = dict(dev=('nmcli', '-t', '-f', 'TYPE,STATE,CONNECTION', 'device'), radio=('nmcli', 'radio', 'wifi'), vol=('pactl', 'get-sink-volume', '@DEFAULT_SINK@'), mute=('pactl', 'get-sink-mute', '@DEFAULT_SINK@'),
            mic=('pactl', 'get-source-mute', '@DEFAULT_SOURCE@'), sink=('pactl', 'get-default-sink'), sinks=('pactl', 'list', 'sinks'))
        with ThreadPoolExecutor(8) as ex: f = {k: ex.submit(sh, *c) for k, c in ask.items()}; dnd, awake, perf, media, blue = ex.submit(desk.quiet), ex.submit(desk.awake), ex.submit(profile), ex.submit(self.read_media), ex.submit(self.near.devices); o = {k: v.result() for k, v in f.items()}
        self.tick += 1; d = {'bri': None}; dev = [l.split(':') for l in o['dev'].splitlines()]; d['radio'] = o['radio'].strip() == 'enabled'
        d['wifi'] = next((x[2] for x in dev if x[0] == 'wifi' and x[1] == 'connected'), None); d['eth'] = any(x[0] == 'ethernet' and x[1] == 'connected' for x in dev)
        blue = blue.result(); d['bt'] = blue['on']; d['btdev'] = [self.near.said(x) for x in blue['devs'] if x['on']]
        v = re.search(r'(\d+)%', o['vol']); d['vol'] = int(v[1]) if v else 0; d['mute'] = 'yes' in o['mute']; d['mic'] = 'no' in o['mic']; name = o['sink'].strip(); blk = o['sinks'].split('Name: ' + name, 1)[-1].split('\nSink #')[0]
        d['sink'] = (re.search(r'Description: (.+)', blk) or [0, name])[1]; d['max'] = 150 if 'Active Port: analog-output-speaker' in blk else 100
        if self.bl: d['bri'] = round(100*int(open(self.bl + '/brightness').read())/int(open(self.bl + '/max_brightness').read()))
        d['perf'] = perf.result() == 'performance'; d['dnd'] = dnd.result(); d['awake'] = awake.result(); d['media'] = media.result()
        if self.tick % 4 == 1: self.cells = sys.modules['phone'].phones()
        d['phone'] = self.cells; return d
    def call(self, name, path, iface, meth, args=None): return Gio.bus_get_sync(Gio.BusType.SESSION).call_sync(name, path, iface, meth, args, None, Gio.DBusCallFlags.NONE, 700, None).unpack()
    def read_media(self):
        try:
            best, top = None, -1   # what plays comes first, and Spotify before a browser tab
            for n in self.call('org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus', 'ListNames')[0]:
                if not n.startswith('org.mpris.MediaPlayer2.'): continue
                try: p = self.call(n, '/org/mpris/MediaPlayer2', 'org.freedesktop.DBus.Properties', 'GetAll', GLib.Variant('(s)', ('org.mpris.MediaPlayer2.Player',)))[0]
                except GLib.Error: continue
                m = p.get('Metadata') or {}
                rank = 2*(p.get('PlaybackStatus') == 'Playing') + ('.spotify' in n.lower())
                if m.get('xesam:title') and rank > top: top = rank; best = dict(shuffle=p.get('Shuffle'), loop=p.get('LoopStatus'), bus=n, app=n.split('.')[3].capitalize(), title=m['xesam:title'], by=', '.join(m.get('xesam:artist') or []), art=m.get('mpris:artUrl'), len=m.get('mpris:length') or 0, pos=p.get('Position') or 0, on=p.get('PlaybackStatus') == 'Playing')
            return best
        except GLib.Error: return None
    def mpris(self, meth):
        if self.mp: self.act(lambda: self.try_call(meth))
    def try_call(self, meth, *args):
        try: self.call(self.mp['bus'], '/org/mpris/MediaPlayer2', 'org.mpris.MediaPlayer2.Player', meth, *args)
        except GLib.Error as e: print(e.message, file=sys.stderr)
    def set_mp(self, name, v):
        try: self.call(self.mp['bus'], '/org/mpris/MediaPlayer2', 'org.freedesktop.DBus.Properties', 'Set', GLib.Variant('(ssv)', ('org.mpris.MediaPlayer2.Player', name, v)))
        except GLib.Error as e: print(e.message, file=sys.stderr)
    def load_art(self, url):
        try:
            if not url or not url.startswith(('file://', 'https://')): return None
            data = urllib.request.urlopen(url, timeout=5).read(8 << 20); l = GdkPixbuf.PixbufLoader(); l.write(data); l.close(); return l.get_pixbuf().scale_simple(44, 44, GdkPixbuf.InterpType.BILINEAR)
        except (OSError, GLib.Error, ValueError): return None
    def show_state(self, d):
        self.shell.status.feed(d); P = sys.modules['phone']; t, on = P.line(d['phone']); self.cell['s'].set_text(t); self.on(self.cell['r'], on); self.busy = True; self.d = d; had = bool(self.mp)
        self.on(self.wifi['r'], d['radio']); self.wifi['s'].set_text(d['wifi'] or ('Not connected' if d['radio'] else 'Off')); self.on(self.bt['r'], d['bt']); self.bt['s'].set_text(', '.join(d['btdev']) or ('On' if d['bt'] else 'Off'))
        self.bt['i'].set_from_icon_name(('bluetooth-active' if d['bt'] else 'bluetooth-disabled') + '-symbolic', Gtk.IconSize.MENU); self.on(self.eth['r'], d['eth']); self.eth['s'].set_text('Connected' if d['eth'] else 'Not connected')
        if not self.vol.get_state_flags() & Gtk.StateFlags.ACTIVE and time.time() - getattr(self, 'moved', 0) > 1.2:
            self.vol.set_range(0, d['max']); self.vol.set_value(d['vol'])
            if d['bri'] is not None: self.bri.set_value(d['bri'])
        self.vic.set_from_icon_name(('audio-volume-muted' if d['mute'] else 'audio-volume-high') + '-symbolic', Gtk.IconSize.MENU); self.sink.set_text(f"{d['sink']}  ·  {d['vol']}%"); self.on(self.mic, d['mic'])
        for k in ('perf', 'dnd', 'awake'): self.on(self.tg[k], d[k])
        self.on(self.tg['study'], self.shell.study.on); self.on(self.tg['night'], self.night_on); self.on(self.tg['keys'], bool(self.kb and self.kb.poll() is None)); self.on(self.tg['air'], not d['radio'] and not d['bt']); m = self.mp = d['media']
        if m:
            self.m_app.set_text(m['app']); self.m_title.set_text(m['title']); self.m_by.set_text(m['by']); f = lambda u: f'{int(u/6e7)}:{int(u/1e6) % 60:02d}'
            self.m_time.set_text(f"{f(m['pos'])} / {f(m['len'])}" if m['len'] else ''); self.prog.set_fraction(min(1, m['pos']/m['len']) if m['len'] else 0); self.play.set_from_icon_name(f"media-playback-{'pause' if m['on'] else 'start'}-symbolic", Gtk.IconSize.MENU)
            if m['art'] != self.art_url: self.art_url = m['art']; bg(lambda: self.load_art(m['art']), lambda p: self.art.set_from_pixbuf(p) if p else self.art.set_from_icon_name('audio-x-generic', Gtk.IconSize.DIALOG))
        if had != bool(m): self.media.show_all(); self.media.set_visible(bool(m)); self.fit()
        self.busy = False
    def fit(self): self.resize(360, 1)   # shrink to the content, pin() keeps it on the strip
    def t_wifi(self): self.do(('nmcli', 'radio', 'wifi', 'off' if self.d['radio'] else 'on'))
    def t_bt(self): self.do(('rfkill', 'unblock', 'bluetooth'), ('bluetoothctl', 'power', 'on')) if not self.d['bt'] else self.do(('bluetoothctl', 'power', 'off'))
    def t_blue(self):
        if self.nets: self.t_nets()
        self.blue.toggle()
    def t_nets(self):
        self.nets = not self.nets; self.asking = None
        for c in self.netbox.get_children(): c.destroy()
        if self.nets: self.blue.open and self.blue.toggle(); self.netbox.pack_start(label('Looking for networks…', 'dim'), False, False, 0); self.look_nets()
        self.netbox.show_all(); self.netbox.set_visible(self.nets); self.fit()
    def look_nets(self): bg(lambda: (sh('nmcli', '-t', '-f', 'IN-USE,SIGNAL,SECURITY,SSID', 'device', 'wifi', 'list'), sh('nmcli', '-t', '-f', 'NAME', 'connection', 'show').splitlines()), self.got_nets)
    # one slider per app that makes sound
    def streams(self):
        """{name: dict(ids, vol, mute, icon)}. An app with several sounds, like a browser with two tabs, is one line."""
        out = {}
        try: l = json.loads(sh('pactl', '-f', 'json', 'list', 'sink-inputs') or '[]')
        except ValueError: return out
        for i in l:
            p = i.get('properties', {}); n = p.get('application.name') or p.get('media.name') or 'Sound'
            if 'easyeffects' in (p.get('application.id', '') + p.get('node.name', '')).lower() or p.get('media.role') == 'event': continue
            v = [int(x.get('value_percent', '0%').rstrip('%')) for x in i.get('volume', {}).values()] or [0]; b = p.get('application.process.binary', ''); d = out.setdefault(n, dict(ids=[], vol=max(v), mute=True, bin=b, icon=p.get('application.icon_name'))); d['ids'].append(str(i['index'])); d['mute'] = d['mute'] and bool(i.get('mute'))
        return out
    def t_apps(self):
        self.apps_on = not self.apps_on; self.lanes = {}
        for c in self.appbox.get_children(): c.destroy()
        if self.apps_on: bg(self.streams, self.show_apps)
        else: self.appbox.hide(); self.fit()
    def show_apps(self, l):
        if not self.apps_on: return
        if set(l) != set(self.lanes) or not self.appbox.get_children():
            for c in self.appbox.get_children(): c.destroy()
            self.lanes = {}; self.appbox.pack_start(pad(cls(Gtk.Box(), 'line'), 6, 4, 4, 4), False, False, 0); A = self.shell.apps
            for n, d in l.items():
                a = next((A.by_id[k] for k in (d['bin'].lower(), n.lower(), A.by_class.get(d['bin'].lower()), A.by_class.get(n.lower())) if k and k in A.by_id), None); im = app_img(a.get_icon() if a else Gio.ThemedIcon.new(d['icon'] or 'audio-x-generic'), 20); m = btn(im, lambda n=n: self.app_mute(n), tip=n + ': mute'); s = self.slider(100, lambda v, n=n: self.app_vol(n, v)); num = label('', 'dim', 'small', x=1, ell=False); num.set_width_chars(6)
                t = label(a.get_display_name() if a else n, 'small', chars=1); t.set_size_request(74, -1); r = box(False, 6, m, t); r.pack_start(s, True, True, 0); r.pack_start(num, False, False, 0); self.appbox.pack_start(r, False, False, 0); self.lanes[n] = dict(s=s, num=num, im=im, at=0, **d)
            if not l: self.appbox.pack_start(pad(label('No app is making sound', 'dim', 'small', x=.5), 4, 0, 4, 0), False, False, 0)
            self.appbox.show_all(); self.fit()
        for n, d in l.items():
            t = self.lanes[n]; t['ids'] = d['ids']
            if time.monotonic() - t['at'] > 1.2: t['mute'] = d['mute']; q, self.busy = self.busy, True; t['s'].set_value(d['vol']); self.busy = q; t['num'].set_text('Muted' if d['mute'] else f"{d['vol']}%"); t['im'].set_opacity(.4 if d['mute'] else 1)
    def app_vol(self, n, v):
        t = self.lanes[n]; t['at'] = time.monotonic(); t['num'].set_text(f'{v}%'); t['want'] = v
        if t.get('wait'): return
        def go(): t['wait'] = 0; ids, w = t['ids'], t['want']; bg(lambda: [sh('pactl', 'set-sink-input-volume', i, f'{w}%') for i in ids]); return False
        t['wait'] = GLib.timeout_add(60, go)
    def app_mute(self, n):
        t = self.lanes[n]; t['mute'] = not t['mute']; t['at'] = time.monotonic(); t['num'].set_text('Muted' if t['mute'] else f"{int(t['s'].get_value())}%"); t['im'].set_opacity(.4 if t['mute'] else 1); ids, m = t['ids'], '1' if t['mute'] else '0'; bg(lambda: [sh('pactl', 'set-sink-input-mute', i, m) for i in ids])
    def t_outs(self):
        self.outs = not self.outs
        for c in self.outbox.get_children(): c.destroy()
        if not self.outs: self.outbox.hide(); return self.fit()
        def got(o):
            if not self.outs: return
            cur = o[0].strip()
            for n, d in re.findall(r'Name: (.+)\n\s*Description: (.+)', o[1]):
                w = box(False, 8); w.pack_start(label(d, chars=1), True, True, 0); w.pack_start(label('In use' if n == cur else '', 'dim', 'small'), False, False, 0)
                self.outbox.pack_start(btn(w, lambda n=n: self.do(('pactl', 'set-default-sink', n))), False, False, 0)
            self.outbox.show_all(); self.fit()
        bg(lambda: (sh('pactl', 'get-default-sink'), sh('pactl', 'list', 'sinks')), got)
    def got_nets(self, r):
        if not self.nets or self.asking: return   # somebody types a password
        for c in self.netbox.get_children(): c.destroy()
        seen = {}
        for l in r[0].splitlines():
            use, sig, sec, ssid = l.split(':', 3); ssid = ssid.replace('\\:', ':')
            if ssid and (ssid not in seen or use == '*'): seen[ssid] = (use == '*', int(sig or 0), sec)
        for ssid, (use, sig, sec) in sorted(seen.items(), key=lambda x: (-x[1][0], -x[1][1]))[:6]:
            lv = 'excellent' if sig > 75 else 'good' if sig > 50 else 'ok' if sig > 25 else 'weak'; row = box(False, 10); row.pack_start(sym('network-wireless-signal-' + lv, 14), False, False, 0); row.pack_start(label(ssid, chars=1), True, True, 0)
            row.pack_start(label('Connected' if use else 'Saved' if ssid in r[1] else 'Secured' if sec else 'Open', 'dim', 'small'), False, False, 0)
            say = row.get_children()[-1]; b = btn(row, None); self.netbox.pack_start(b, False, False, 0)
            def join(_, s=ssid, use=use, sec=sec, say=say, b=b):
                if use: return
                if sec and s not in r[1]: return self.out('nm-connection-editor') if '802.1X' in sec else self.ask_word(s, b)
                say.set_text('Connecting…'); c = ('nmcli', 'connection', 'up', 'id', s) if s in r[1] else ('nmcli', 'device', 'wifi', 'connect', s)
                def done(ok): self.poll(); self.look_nets() if ok else say.set_text('Could not connect')
                bg(lambda: subprocess.run(c, capture_output=True).returncode == 0, done)
            b.connect('clicked', join)
        if not seen: self.netbox.pack_start(label('No networks found', 'dim'), False, False, 0)
        self.netbox.show_all(); self.fit()
    def ask_word(self, ssid, b):
        if self.asking: old = self.asking.ssid; self.asking.destroy(); self.asking = None; self.fit()
        else: old = None
        if old == ssid: return
        a = self.asking = self.near.Ask(self, ssid); self.netbox.pack_start(a, False, False, 0); self.netbox.reorder_child(a, self.netbox.get_children().index(b) + 1); a.show_all(); self.fit(); a.e.grab_focus()
    def later(self, key, fn):   # one call per 60 ms while dragging
        self.moved = time.time(); p = self.__dict__.setdefault('pend', {}); first = key not in p; p[key] = fn
        if first: GLib.timeout_add(60, lambda: (bg(p.pop(key)), False)[1])
    def set_vol(self, v): self.later('v', lambda: sh('pactl', 'set-sink-volume', '@DEFAULT_SINK@', f'{v}%'))
    def set_bri(self, v):
        raw = max(1, int(int(open(self.bl + '/max_brightness').read())*v/100))
        self.later('b', lambda: sh('busctl', 'call', 'org.freedesktop.login1', '/org/freedesktop/login1/session/auto', 'org.freedesktop.login1.Session', 'SetBrightness', 'ssu', 'backlight', os.path.basename(self.bl), str(raw)))
    def t_mute(self): self.do(('pactl', 'set-sink-mute', '@DEFAULT_SINK@', 'toggle'))
    def t_mic(self): self.do(('pactl', 'set-source-mute', '@DEFAULT_SOURCE@', 'toggle'))
    def said(self, k, on, text):
        """Instant answer to a click: light the button and name the new state."""
        self.clicked = time.monotonic()
        self.on(self.tg[k], on); im = self.tg[k].get_child().get_icon_name()[0]; self.shell.osd.pop(im.removesuffix('-symbolic'), None, f"{text} {'on' if on else 'off'}")
    def t_night(self): self.night_on = cfg['night'] = not self.night_on; save_cfg(); self.said('night', self.night_on, 'Night light'); self.shell.sun.fading += 1; self.shell.sun.paint(int(self.night_on))
    def t_keys(self):
        if self.kb and self.kb.poll() is None: self.kb.terminate(); self.kb.wait(); self.kb = None; return self.said('keys', False, 'On-screen keyboard')
        try: self.kb = subprocess.Popen(['onboard'], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError: return
        self.said('keys', True, 'On-screen keyboard'); self.close_()
    def t_dnd(self): cfg['quiet_until'] = None; on = not self.d['dnd']; self.said('dnd', on, 'Do not disturb'); self.act(lambda: desk.set_quiet(on))
    def t_awake(self): on = not self.d['awake']; self.said('awake', on, 'Keep awake'); self.act(lambda: desk.set_awake(on))
    def t_perf(self): cfg['saver_from'] = None; self.said('perf', not self.d['perf'], 'Performance mode'); self.do(('powerprofilesctl', 'set', 'balanced' if self.d['perf'] else 'performance'))
    def t_air(self): off = self.d['radio'] or self.d['bt']; self.said('air', off, 'Airplane mode'); self.do(('nmcli', 'radio', 'wifi', 'off' if off else 'on'), ('bluetoothctl', 'power', 'off' if off else 'on'))

def day_dot(w, cr, now):
    """A small dot under a day with events."""
    cr.new_path(); cr.arc(w.get_allocated_width()/2, w.get_allocated_height() - 5, 2, 0, 7); cr.set_source_rgb(*((.1, .1, .1) if now else ACCENT)); cr.fill(); return False
class Calendar(Card):
    """Clock and month view. Arrows or scroll change the month, Home or a click on the date returns to today."""
    def __init__(self, shell):
        super().__init__(shell); self.month = None; self.timer = 0
        self.time, self.date = label('', 'clock'), label('', 'dim'); self.name = label('', 'h')
        top = btn(box(True, 0, self.time, self.date), lambda: self.jump(0), tip='Back to today')
        nav = box(False, 2); nav.pack_start(pad(self.name, 0, 0, 0, 6), True, True, 0)
        for ic, n, tip in (('go-previous', -1, 'Previous month'), ('go-next', 1, 'Next month')): nav.pack_start(btn(sym(ic, 14), lambda n=n: self.jump(n), tip=tip), False, False, 0)
        self.grid = Gtk.Grid(column_homogeneous=True, row_homogeneous=True, column_spacing=4, row_spacing=2); self.day = datetime.date.today()
        ev = Gtk.EventBox(); ev.set_visible_window(False); ev.add(self.grid); ev.add_events(Gdk.EventMask.SCROLL_MASK)
        ev.connect('scroll-event', lambda _, e: self.jump({Gdk.ScrollDirection.UP: -1, Gdk.ScrollDirection.DOWN: 1}.get(e.direction)) or True)
        self.title = label('', 'h'); self.rows = box(True, 2); self.sc = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, propagate_natural_height=True); self.sc.set_max_content_height(118); self.sc.add(self.rows)
        self.entry = Gtk.Entry(placeholder_text='Add an event, like Lunch 13:00'); self.entry.connect('activate', self.write); f = cls(box(False, 6), 'field', 'slim'); f.pack_start(self.entry, True, True, 0); p = btn(sym('list-add', 14), lambda: self.write(None), 'plus', tip='Add'); p.set_valign(Gtk.Align.CENTER); f.pack_start(p, False, False, 0)
        self.slot = box(False, 0); self.add(box(True, 0, pad(top, 8, 10, 8, 10), cls(Gtk.Box(), 'line'), pad(box(True, 6, nav, ev), 10, 14, 8, 14), cls(Gtk.Box(), 'line'), pad(box(True, 7, self.head(), self.sc, f), 11, 14, 10, 14), pad(self.slot, 0, 14, 12, 14)))
    def head(self):
        r = box(False, 6); r.pack_start(self.title, True, True, 0); b = btn(label('Timetable', 'small', ell=False), lambda: self.shell.table.toggle(), 'pill', 'wipe', tip='Your classes, week by week'); b.set_valign(Gtk.Align.CENTER); r.pack_start(b, False, False, 0); return r
    def join(self, agenda):
        """The agenda starts after the cards."""
        self.agenda = agenda; self.row = sys.modules['agenda'].FocusRow(agenda.focus); self.slot.pack_start(self.row, True, True, 0); agenda.hear.append(lambda: self.get_visible() and (self.jump(None), self.show_day()))
    def show_focus(self): self.row.show_now()
    def write(self, _):
        t = self.entry.get_text().strip(); d = self.agenda.add(t, self.day) if t else None
        if d: self.entry.set_text(''); self.pick(d)
        self.entry.grab_focus()
    def pick(self, d):
        self.day = d
        if (d.year, d.month) != self.month: self.month = (d.year, d.month)
        self.jump(None); self.show_day()
    def show_day(self):
        for c in self.rows.get_children(): c.destroy()
        d = self.day; n = (d - datetime.date.today()).days; self.title.set_text({0: 'Today', 1: 'Tomorrow', -1: 'Yesterday'}.get(n, d.strftime('%A')) + d.strftime(', %-d %B') + (f' {d.year}' if d.year != datetime.date.today().year else '')); l = self.agenda.on(d); A = sys.modules['agenda']; day = self.shell.table.on(d)
        for e in day:
            t = label(sys.modules['classes'].words(e['start']), 'dim', 'small', ell=False); t.set_size_request(56, -1); c = box(False, 6, t); c.pack_start(label(e['name'] + (' · ' + e['room'] if e['room'] else ''), chars=1), True, True, 0); r = cls(box(False, 4), 'task'); r.pack_start(btn(c, lambda: self.shell.table.toggle(), 'bare', tip='Open the timetable'), True, True, 0); self.rows.pack_start(r, False, False, 0)
        for e in l:
            t = label(A.clock(self.agenda.begin(e, d)) if e.get('time') else 'All day', 'dim', 'small', ell=False); t.set_size_request(56, -1); c = box(False, 6, t); c.pack_start(label(e['text'], chars=1), True, True, 0); b = btn(c, None, 'bare', tip=e['text'] + '\nClick: reminder and repeat')
            if e.get('every'): i = sym('view-refresh', 12); i.set_opacity(.7); c.pack_end(i, False, False, 4)
            b.connect('button-release-event', lambda _, v, e=e: self.agenda.options(e, self, v) or True); x = btn(sym('window-close', 13), lambda e=e: GLib.idle_add(lambda: self.agenda.drop(e) and False), 'gone', tip='Remove'); x.set_valign(Gtk.Align.CENTER); r = cls(box(False, 4), 'task'); r.pack_start(b, True, True, 0); r.pack_start(x, False, False, 0); self.rows.pack_start(r, False, False, 0)
        if not l and not day: self.rows.pack_start(pad(label('Nothing planned', 'dim', 'small'), 0, 0, 2, 0), False, False, 0)
        self.rows.show_all()
    def refresh(self):
        self.month = None; self.day = datetime.date.today(); self.entry.set_text(''); self.tick(); self.jump(0); self.show_focus()
        if not self.timer: self.timer = GLib.timeout_add(1000, self.tick)
    def close_(self):
        super().close_()
        if self.timer: GLib.source_remove(self.timer); self.timer = 0
    def tick(self):
        n = datetime.datetime.now(); self.time.set_text(n.strftime('%-I:%M:%S ') + ('am' if n.hour < 12 else 'pm')); self.date.set_text(n.strftime('%A, %-d %B %Y')); return True
    def jump(self, step):
        """None: draw the same month again. 0: back to today."""
        t = datetime.date.today()
        if step == 0: self.day = t; self.show_day()
        y, m = (t.year, t.month) if step == 0 else self.month; m += step or 0; y, m = y + (m - 1)//12, (m - 1) % 12 + 1
        if not 1 < y < 9998: return
        self.month = (y, m); self.name.set_text(f'{calendar.month_name[m]} {y}')
        for c in self.grid.get_children(): c.destroy()
        for i in range(7): self.grid.attach(label(calendar.day_abbr[i][:2], 'dim', 'small', x=.5), i, 0, 1, 1)
        first = datetime.date(y, m, 1); first -= datetime.timedelta(first.weekday())
        for i in range(42):   # always six weeks, so the window keeps its size
            d = first + datetime.timedelta(i); b = btn(label(str(d.day), x=.5), lambda d=d: GLib.idle_add(lambda: self.pick(d) and False), 'day'); b.set_size_request(34, 34); b.set_halign(Gtk.Align.CENTER); d.month != m and cls(b, 'off'); d == t and cls(b, 'today'); d == self.day and cls(b, 'picked'); self.agenda.on(d) and b.connect_after('draw', day_dot, d == t); self.grid.attach(b, i % 7, i//7 + 1, 1, 1)
        self.grid.show_all()
    def key(self, w, e):
        if super().key(w, e): return True
        if self.entry.is_focus(): return False
        n = {Gdk.KEY_Left: -1, Gdk.KEY_Right: 1, Gdk.KEY_Up: -12, Gdk.KEY_Down: 12, Gdk.KEY_Page_Up: -1, Gdk.KEY_Page_Down: 1, Gdk.KEY_Home: 0}.get(e.keyval)
        if n is None: return False
        self.jump(n); return True

class Battery(Card):
    """Charge, time left, health and power mode."""
    MODES = (('power-saver', 'Saver', 'power-profile-power-saver'), ('balanced', 'Balanced', 'power-profile-balanced'), ('performance', 'Performance', 'power-profile-performance'))
    def __init__(self, shell):
        super().__init__(shell); P = '/sys/class/power_supply'; self.dir = next((f'{P}/{d}' for d in sorted(os.listdir(P)) if d.startswith('BAT')), None) if os.path.isdir(P) else None
        self.pc, self.state, self.left = label('', 'clock'), label('', 'h', x=1, ell=False), label('', 'dim', 'small', x=1, ell=False); self.bar = Gtk.ProgressBar(); cls(self.bar, 'fat')
        side = box(True, 1, self.state, self.left); side.set_valign(Gtk.Align.CENTER); row = box(False, 8); row.pack_start(self.pc, True, True, 0); row.pack_start(side, False, False, 0)
        b = pad(box(True, 8), 10, 10, 10, 10); b.pack_start(cls(box(True, 8, row, self.bar), 'card'), False, False, 0)
        modes = box(False, 6); modes.set_homogeneous(True); self.mode = {}
        for k, n, ic in self.MODES:
            i = sym(ic, 16); self.mode[k] = m = btn(box(True, 5, i, label(n, 'small', x=.5)), lambda k=k: self.pick(k), 'mode'); modes.pack_start(m, True, True, 0)
        b.pack_start(cls(box(True, 8, label('Power mode', 'dim', 'small'), modes), 'card'), False, False, 0)
        self.info = {}; g = box(True, 6)
        for k in ('Battery health', 'Power use', 'Charge cycles'):
            v = self.info[k] = label('', x=1, ell=False); l = box(False, 8); l.pack_start(label(k, 'dim'), True, True, 0); l.pack_start(v, False, False, 0); g.pack_start(l, False, False, 0)
        b.pack_start(cls(g, 'card'), False, False, 0)
        import care; self.lim = care.limit_row(shell); b.pack_start(self.lim, False, False, 0)
        b.pack_start(btn(label('Power settings', x=.5), lambda: (self.close_(), spawn(*desk.POWER)), 'pill'), False, False, 0); self.add(b)
    def refresh(self): self.read(); self.modes(); self.lim.read(); GLib.timeout_add(2000, lambda: self.get_visible() and (self.read() or True))
    def num(self, *names):
        for n in names:
            try:
                with open(f'{self.dir}/{n}') as f: return abs(int(f.read()))
            except (OSError, ValueError): pass
        return 0
    def read(self):
        if not self.dir: return
        try:
            with open(self.dir + '/status') as f: st = f.read().strip()
        except OSError: st = 'Unknown'
        pc = self.num('capacity'); now, full, new = self.num('energy_now', 'charge_now'), self.num('energy_full', 'charge_full'), self.num('energy_full_design', 'charge_full_design'); rate = self.num('power_now', 'current_now')
        watts = self.num('power_now')/1e6 or self.num('current_now')*self.num('voltage_now')/1e12
        self.pc.set_text(f'{pc}%'); self.bar.set_fraction(min(1, pc/100)); c = self.bar.get_style_context(); (c.add_class if pc <= 15 and st == 'Discharging' else c.remove_class)('low')
        self.state.set_text({'Discharging': 'On battery', 'Not charging': 'Plugged in'}.get(st, st)); h = (now if st == 'Discharging' else full - now)/rate if rate and st in ('Discharging', 'Charging') else 0
        t = f'{int(h)} h {int(h*60) % 60:02d} min' if h >= 1 else f'{int(h*60)} min'; self.left.set_text((t + (' left' if st == 'Discharging' else ' to full')) if 0 < h < 48 else '')
        self.info['Battery health'].set_text(f'{min(100, round(100*full/new))}%' if new else 'Unknown'); self.info['Power use'].set_text(f'{watts:.1f} W' if watts else 'None'); n = self.num('cycle_count'); self.info['Charge cycles'].set_text(str(n) if n else 'Not reported')
    def modes(self):
        def show(o):
            for k, b in self.mode.items(): b.set_sensitive(k in o[1]); c = b.get_style_context(); (c.add_class if k == o[0].strip() else c.remove_class)('on')
        bg(lambda: (profile(), self.offer), show) if getattr(self, 'offer', '') else bg(self.offers, show)
    def offers(self): self.offer = sh('powerprofilesctl', 'list'); return profile(), self.offer   # which there are does not change
    def pick(self, k): cfg['saver_from'] = None; save_cfg(); bg(lambda: sh('powerprofilesctl', 'set', k), lambda _: self.modes())   # chosen by hand, so nothing puts it back

class Level(Glass):
    """Short level bar above the dock when volume or brightness changes."""
    radius = 18
    def __init__(self):
        super().__init__(Gdk.WindowTypeHint.NOTIFICATION); self.set_accept_focus(False); self.timer = 0
        self.img = sym('audio-volume-high', 18); self.bar = cls(Gtk.ProgressBar(), 'fat'); self.bar.set_valign(Gtk.Align.CENTER); self.bar.set_size_request(170, -1); self.num = label('', 'h', x=1, ell=False); self.num.set_width_chars(6)
        self.add(pad(box(False, 14, self.img, self.bar, self.num), 13, 16, 13, 18)); self.get_child().show_all(); self.connect('realize', lambda *_: self.input_shape_combine_region(cairo.Region()))
        self.connect('size-allocate', lambda *_: self.spot())
    def spot(self): X, Y, W, H = screen_size(); a = self.get_allocation(); self.move(X + (W - a.width)//2, Y + H - a.height - 8 - Bar.H - 14)
    def pop(self, icon, v, text=None):
        self.bar.set_no_show_all(v is None); self.bar.set_visible(v is not None); self.num.set_width_chars(5 if v is not None else -1); v = v or 0; self.resize(1, 1)
        if not self.get_visible(): X, Y, W, H = screen_size(); self.back = Scene.grab(X + W//2 - 250, Y + H - 190, 500, 120)
        self.img.set_from_icon_name(icon + '-symbolic', Gtk.IconSize.MENU); self.bar.set_fraction(min(1, v/100)); self.num.set_text(text or f'{v}%')
        c = self.bar.get_style_context(); (c.add_class if v > 100 else c.remove_class)('low'); Gtk.Widget.set_opacity(self, 1); self.show(); self.spot()
        if self.timer: GLib.source_remove(self.timer)
        def fade():
            o = Gtk.Widget.get_opacity(self) - .12
            if o > 0: Gtk.Widget.set_opacity(self, o); return True
            self.hide(); self.timer = 0; return False
        def start(): self.timer = GLib.timeout_add(16, fade); return False
        self.timer = GLib.timeout_add(1300, start)

class Switcher(Glass):
    """Alt+Tab the Mac way: one row of apps, each a live preview with its icon, last used first, previous app preselected. Letting go of Alt switches.
    While it is open: Tab, Shift+Tab, arrows or mouse move, Q quits the app, H hides it, Esc cancels."""
    radius = 28; TW, TH = 480, 300; PW, PH = 640, 400   # a preview at most this big, and the size pictures are kept in
    def __init__(self, shell):
        super().__init__(Gdk.WindowTypeHint.NOTIFICATION); self.shell = shell; self.set_accept_focus(False); self.on = self.grabbed = False; self.cells = []; self.shots = {}; self.sel = 0
        self.row = box(False, 0); self.add(pad(self.row, 16, 16, 10, 16)); self.connect('key-press-event', self.key); self.connect('size-allocate', lambda *_: self.spot())
        s = shell.scr; self.recent = [w.get_xid() for w in sorted(reversed(s.get_windows_stacked()), key=lambda w: (w.is_minimized(), w is not s.get_active_window()))]
        GLib.timeout_add_seconds(5, self.fresh); s.connect('active-window-changed', self.focus); s.connect('window-closed', self.gone)
    def spot(self): X, Y, W, H = screen_size(); a = self.get_allocation(); self.move(X + (W - a.width)//2, Y + (H - a.height)//2)
    def focus(self, s, _):
        w = s.get_active_window()
        if not w or w.is_skip_tasklist(): return
        x = w.get_xid(); self.recent = [x] + [i for i in self.recent if i != x]
        GLib.timeout_add(500, lambda: self.fresh() and False)
    def fresh(self):
        """Keep the picture of the window in front up to date, so a minimized page shows what was on it last."""
        w = self.shell.scr.get_active_window()
        if w and not self.on and not w.is_skip_tasklist(): self.shoot(w)
        return True
    def shoot(self, w, most=None, into=None):
        """Small picture of a window, also when others cover it."""
        if w.is_minimized(): return
        d = Gdk.Display.get_default(); d.error_trap_push(); p = g = src = sf = cr = None
        try:
            g = GdkX11.X11Window.foreign_new_for_display(d, w.get_xid())
            if g:   # halved step by step on the X server: sharp, and only the small picture travels
                W, H = g.get_width(), g.get_height(); k = min((most or (self.PW, self.PH))[0]/W, (most or (self.PW, self.PH))[1]/H, 1); w1, h1 = max(1, round(W*k)), max(1, round(H*k)); src = None
                while True:
                    last = W < 2*w1 or H < 2*h1; nw, nh = (w1, h1) if last else ((W + 1)//2, (H + 1)//2); sf = g.create_similar_surface(cairo.CONTENT_COLOR, nw, nh); cr = cairo.Context(sf); cr.scale(nw/W, nh/H)
                    if src: cr.set_source_surface(src)
                    else: Gdk.cairo_set_source_window(cr, g, 0, 0)
                    cr.get_source().set_filter(cairo.FILTER_BILINEAR); cr.paint(); src, W, H = sf, nw, nh
                    if last: break
                p = Gdk.pixbuf_get_from_surface(src, 0, 0, w1, h1)
        except (GLib.Error, TypeError, AttributeError, cairo.Error): p = None
        g = src = sf = cr = None   # let go while errors are still caught: the window may be gone by now, and X would end the program
        if not d.error_trap_pop() and p:
            t = getattr(self.shell, 'tiler', None); l, r, a, b = (round(v*k) for v in t.shadow(w)) if t else (0, 0, 0, 0)   # without the shadow some apps draw round themselves, it would be black here
            if l + r + a + b and l + r < w1 - 40 and a + b < h1 - 40: p = p.new_subpixbuf(l, a, w1 - l - r, h1 - a - b).copy()
            (self.shots if into is None else into)[w.get_xid()] = p
    def gone(self, _, w):
        self.shots.pop(w.get_xid(), None)
        if w.get_xid() in self.recent: self.recent.remove(w.get_xid())
        if self.on:
            for g in self.apps: g['wins'] = [x for x in g['wins'] if x is not w]
            self.prune()
    def alt(self): return bool(Gdk.get_default_root_window().get_device_position(Gdk.Display.get_default().get_default_seat().get_pointer())[3] & Gdk.ModifierType.MOD1_MASK)
    def groups(self):
        """Open windows by app, both levels newest first."""
        s = self.shell.scr; ws = s.get_active_workspace(); rank = {x: i for i, x in enumerate(self.recent)}; g = {}
        for w in sorted((w for w in s.get_windows() if not w.is_skip_tasklist() and w.get_window_type() not in (Wnck.WindowType.DOCK, Wnck.WindowType.DESKTOP) and (not ws or w.is_on_workspace(ws))), key=lambda w: rank.get(w.get_xid(), 999)):
            g.setdefault(self.shell.apps.for_window(w), []).append(w)
        name = lambda k, w: (lambda a: re.sub(r' (Web Browser|File Manager)$', '', a.get_display_name()) if a else w.get_class_group_name() or w.get_name())(self.shell.apps.by_id.get(k))
        out = [dict(key=k, wins=v, name=name(k, v[0])) for k, v in g.items()]
        if len(out) == 1 and len(out[0]['wins']) > 1: out = [dict(key=out[0]['key'], wins=[w], name=w.get_name()) for w in out[0]['wins']]   # a single app: switch its windows
        return out
    def step(self, n):
        if self.on: return self.pick(self.sel + n)
        s = self.shell.scr; s.force_update(); w = s.get_active_window()   # the cached state can lag right after a switch
        if w and not w.is_skip_tasklist() and w.get_xid() != (self.recent or [0])[0]: x = w.get_xid(); self.recent = [x] + [i for i in self.recent if i != x]
        self.apps = self.groups()
        if not self.apps: return
        here = w in self.apps[0]['wins']; self.on = True; self.cells = []; self.sel = 0 if n > 0 and not here else n % len(self.apps); self.t0 = time.monotonic()
        self.shell.close_cards()
        GLib.timeout_add(12, self.watch)
    def same_app(self):
        """Alt+` goes round the windows of the app in front."""
        if self.on: return self.pick(self.sel - 1)
        a = self.shell.scr.get_active_window(); k = a and self.shell.apps.for_window(a); rank = {x: i for i, x in enumerate(self.recent)}
        ws = [w for w in self.shell.scr.get_windows() if a and not w.is_skip_tasklist() and self.shell.apps.for_window(w) == k]
        if len(ws) > 1: self.front(max(ws, key=lambda w: rank.get(w.get_xid(), 999)))
    def watch(self):
        if not self.on: return False
        if not self.alt(): self.finish(True); return False
        if not self.cells and time.monotonic() - self.t0 > .09: self.build()   # a quick tap never shows the card
        if self.cells and not self.grabbed:
            self.grabbed = Gdk.Display.get_default().get_default_seat().grab(self.get_window(), Gdk.SeatCapabilities.KEYBOARD, False, None, None, None) == Gdk.GrabStatus.SUCCESS
        return True
    def fill(self):
        for c in self.row.get_children(): c.destroy()
        W = screen_size()[2]; self.cells = []; k = min(1, max(.3, ((W - 120)/len(self.apps) - 20)/self.TW)); tw, th = int(self.TW*k), int(self.TH*k); px = 26
        for i, g in enumerate(self.apps):
            a = self.shell.apps.by_id.get(g['key']); im = lambda px, a=a, g=g: app_img(a.get_icon(), px) if a else Gtk.Image.new_from_pixbuf(g['wins'][0].get_icon().scale_simple(px, px, GdkPixbuf.InterpType.BILINEAR))
            pic = Gtk.DrawingArea(); pic.set_size_request(tw, th + 14); pic.connect('draw', self.paint_pic, g, im, tw, th)
            ic = cls(box(False), 'appcell'); ic.pack_start(pad(pic, 10, 10, 8, 10), False, False, 0); l = label(g['name'], 'appname'); l.set_max_width_chars(max(6, int((tw - 50)/8))); t = box(False, 9, im(px), l); t.set_halign(Gtk.Align.CENTER); t.set_size_request(-1, 28)
            c = Gtk.EventBox(); c.set_visible_window(False); c.add(box(True, 4, ic, t)); c.ic, c.t = ic, t; c.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.POINTER_MOTION_MASK)
            c.connect('motion-notify-event', self.hover, i); c.connect('button-press-event', lambda _, e, i=i: (self.pick(i), self.finish(True))); self.row.pack_start(c, False, False, 0); self.cells.append(c)
        self.get_child().show_all(); self.pick(self.sel); self.resize(1, 1)
    def paint_pic(self, _, cr, g, icon, tw, th):
        """Newest window in front, up to two more peeking out above it."""
        def card(x, y, w, h): cr.save(); cr.translate(x, y); rounded(cr, w, h, 9); cr.restore()
        back = min(2, len(g['wins']) - 1); lift = 7*back; top = 7
        p = self.shots.get(g['wins'][0].get_xid()); f = min(tw/p.get_width(), (th - lift)/p.get_height()) if p else 1
        w, h = (p.get_width()*f, p.get_height()*f) if p else (tw*.86, (th - lift)*.9); x, y = (tw - w)/2, top + lift + (th - lift - h)/2
        for n in range(back, 0, -1): card(x + 9*n, y - 7*n, w - 18*n, 30); cr.set_source_rgb(*(3*[.30 - .07*n])); cr.fill()
        card(x, y, w, h); cr.set_source_rgb(.16, .16, .17); cr.fill_preserve()
        if p: cr.save(); cr.clip(); cr.translate(x, y); cr.scale(f, f); Gdk.cairo_set_source_pixbuf(cr, p, 0, 0); cr.get_source().set_filter(cairo.FILTER_GOOD); cr.paint_with_alpha(.78 if g['wins'][0].is_minimized() else 1); cr.restore()
        cr.new_path(); card(x + .5, y + .5, w - 1, h - 1); cr.set_source_rgba(1, 1, 1, .16); cr.set_line_width(1); cr.stroke()
        if not p:   # never seen open: the icon stands in for the page
            i = icon(72).get_pixbuf()
            if i: Gdk.cairo_set_source_pixbuf(cr, i, int((tw - i.get_width())/2), int(y + (h - i.get_height())/2)); cr.paint()
        return False
    def build(self):
        at = [0]
        def live():   # the card opens at once, then the pictures keep following the windows, one per turn
            if not self.on: return False
            g = self.apps[at[0] % len(self.apps)]; at[0] += 1
            if g['wins']: self.shoot(g['wins'][0]); self.row.queue_draw()
            if at[0] == len(self.apps): GLib.timeout_add(max(40, 240//len(self.apps)), live); return False
            return True
        GLib.idle_add(live)
        self.fill(); _, z = self.get_preferred_size(); X, Y, W, H = screen_size(); self.mouse = None
        Popup.grab_back(self, X + (W - z.width)//2, Y + (H - z.height)//2, z.width, z.height); self.show(); self.spot()
    def hover(self, _, e, i):   # only a mouse that really moves counts, not the card opening under it
        at = (e.x_root, e.y_root)
        if self.mouse and abs(at[0] - self.mouse[0]) + abs(at[1] - self.mouse[1]) > 3: self.pick(i)
        self.mouse = self.mouse or at
    def pick(self, i):
        self.sel = i % len(self.apps)
        for n, c in enumerate(self.cells): x = c.ic.get_style_context(); (x.add_class if n == self.sel else x.remove_class)('on'); c.t.set_opacity(1 if n == self.sel else .6)
    def prune(self):
        keep = [g for g in self.apps if g['wins']]
        if len(keep) == len(self.apps): return
        self.apps = keep; self.sel = min(self.sel, len(keep) - 1)
        if not keep: self.sel = 0; return self.finish(False)
        if self.cells: self.fill()
    def key(self, _, e):
        k = Gdk.keyval_to_lower(e.keyval); t = GdkX11.x11_get_server_time(self.get_window())
        if k == Gdk.KEY_Escape: self.finish(False)
        elif k in (Gdk.KEY_Return, Gdk.KEY_KP_Enter): self.finish(True)
        elif k in (Gdk.KEY_ISO_Left_Tab, Gdk.KEY_Left, Gdk.KEY_grave) or (k == Gdk.KEY_Tab and e.state & Gdk.ModifierType.SHIFT_MASK): self.pick(self.sel - 1)
        elif k in (Gdk.KEY_Tab, Gdk.KEY_Right): self.pick(self.sel + 1)
        elif k == Gdk.KEY_q: [w.close(t) for w in self.apps[self.sel]['wins']]
        elif k == Gdk.KEY_h: [w.minimize() for w in self.apps[self.sel]['wins']]
        return True
    def front(self, w):
        if w.is_minimized() or w is not self.shell.scr.get_active_window(): w.activate(GdkX11.x11_get_server_time(self.shell.dock.get_window()))
    def finish(self, go):
        if not self.on: return
        self.on = False
        if self.grabbed: Gdk.Display.get_default().get_default_seat().ungrab(); self.grabbed = False
        self.hide(); self.cells = []
        if go and self.apps: self.front(self.apps[self.sel]['wins'][0])

class Peek(Glass):
    """Every open window of one app, as pictures above its dock icon. Opens on hover or click, closes when the pointer leaves."""
    radius = 18; TW, TH = 352, 220
    def __init__(self, shell):
        super().__init__(Gdk.WindowTypeHint.NOTIFICATION); self.shell = shell; self.set_accept_focus(False); self.key = None; self.wins = []; self.timer = self.away = 0; self.pinned = False
        self.grid = Gtk.Grid(column_spacing=4, row_spacing=4); self.head = box(False, 2); self.foot = box(False, 2); self.add(pad(box(True, 4, self.head, self.grid, self.foot), 8, 8, 8, 8)); self.connect('size-allocate', lambda *_: self.spot())
    def item(self): return self.shell.dock.items.get(self.key)
    def busy(self): return self.shell.menu or self.shell.dock.moving or self.shell.switch.on or any(p.get_visible() for p in self.shell.popups)
    def cancel(self):
        if self.timer: GLib.source_remove(self.timer); self.timer = 0
    def want(self, it):   # the pointer rests on an icon
        self.cancel()
        def go():
            self.timer = 0
            if it.wins and self.shell.dock.items.get(it.key) is it and not self.busy() and self.over(it): self.open(it)
            return False
        self.timer = GLib.timeout_add(60 if self.key else 350, go)
    def click(self, it):
        if self.key == it.key and self.pinned: return self.close_()
        if self.key != it.key: self.open(it)
        self.pinned = True
    def open(self, it):
        self.cancel()
        if self.key == it.key: return
        fresh = not self.key; self.key = it.key
        if fresh: self.back = Scene.grab(*screen_size())
        self.pinned = False; self.away = 0; self.fill()
        if fresh: GLib.timeout_add(80, self.watch)
        self.shell.bars_update()
    def close_(self):
        self.cancel()
        if self.key: self.key = None; self.wins = []; self.hide(); self.shell.later_update(200)
    def area(self, it): a = it.get_allocation(); _, ox, oy = self.shell.dock.get_window().get_origin(); return ox + a.x, oy + a.y, a.width, a.height
    def over(self, it):
        x, y, w, h = self.area(it); _, px, py = Gdk.Display.get_default().get_default_seat().get_pointer().get_position(); return x <= px < x + w and y - 4 <= py <= y + h + 20
    def spot(self):
        it = self.item()
        if not it: return
        X, Y, W, H = screen_size(); a = self.get_allocation(); x, _, w, _ = self.area(it); self.move(max(X + 8, min(X + W - a.width - 8, x + (w - a.width)//2)), Y + H - a.height - 8 - Bar.H - 8)
    def watch(self):
        it = self.item()
        if not self.key: return False
        if not it or self.busy(): self.close_(); return False
        _, px, py = Gdk.Display.get_default().get_default_seat().get_pointer().get_position(); a = self.get_allocation(); x, y = self.get_position()
        inside = self.over(it) or (x - 6 <= px <= x + a.width + 6 and y - 6 <= py <= y + a.height + 14)   # the gap down to the dock counts too
        self.away = 0 if inside else self.away + 1
        if self.away > 4: self.close_(); return False
        return True
    def sync(self):   # windows opened or closed meanwhile
        it = self.item()
        if self.key and (not it or not it.wins): self.close_()
        elif self.key and it.wins != self.wins: self.fill()
    def fill(self):
        for c in self.grid.get_children(): c.destroy()
        it = self.item(); self.wins = list(it.wins); n = len(self.wins); _, _, W, H = screen_size(); k = 1
        while True:   # shrink until every window fits on the screen
            tw, th = int(self.TW*k), int(self.TH*k); cols = max(1, (W - 40)//(tw + 20)); rows = -(-n//cols)
            if rows*(th + 50) <= H - 190 or k < .3: break
            k -= .05
        cols = min(cols, -(-n//rows)); act = self.shell.scr.get_active_window()
        for i, w in enumerate(self.wins): self.grid.attach(self.cell(it, w, tw, th, w is act), i % cols, i//cols, 1, 1)
        self.header(it); self.get_child().show_all(); self.resize(1, 1); self.show(); self.spot()
        ws = self.shell.scr.get_active_workspace(); self.turn = turn = getattr(self, 'turn', 0) + 1; at = [0]
        def live():   # the card opens at once, then the pictures keep following the windows, one per turn
            if not self.key or self.turn != turn: return False
            todo = [w for w in self.wins if not w.is_minimized() and (not ws or w.is_visible_on_workspace(ws))]
            if not todo: return False
            self.shell.switch.shoot(todo[at[0] % len(todo)]); self.grid.queue_draw(); at[0] += 1
            if at[0] % len(todo): return True
            GLib.timeout_add(max(40, 240//len(todo)), live); return False
        GLib.idle_add(live)
    def header(self, it):
        for c in (*self.head.get_children(), *self.foot.get_children()): c.destroy()
        ws, n = self.wins, len(self.wins); now = lambda: GdkX11.x11_get_server_time(self.get_window())
        def then(f): return lambda: (self.close_(), f())
        t = label(it.app.get_display_name() if it.app else ws[0].get_class_group_name() or '', 'h', chars=1); self.head.pack_start(pad(t, 0, 4, 0, 8), True, True, 0)
        if n > 1: self.head.pack_start(pad(label(f'{n} windows', 'dim', 'small', ell=False), 0, 6), False, False, 0)
        if it.app: self.head.pack_start(btn(sym('list-add', 13), then(lambda: launch(it.app)), 'tiny', tip='New window'), False, False, 0)
        if any(not w.is_minimized() for w in ws): self.head.pack_start(btn(sym('window-minimize', 13), then(lambda: [w.minimize() for w in ws]), 'tiny', tip='Minimize all' if n > 1 else 'Minimize'), False, False, 0)
        else: self.head.pack_start(btn(sym('window-restore', 13), then(lambda: [w.unminimize(now()) for w in ws]), 'tiny', tip='Restore all' if n > 1 else 'Restore'), False, False, 0)
        if n > 1: self.head.pack_start(btn(sym('window-close', 13), lambda: [w.close(now()) for w in list(ws)], 'tiny', tip='Close all'), False, False, 0)
        key = self.key; bg(self.shell.quick.read_media, lambda m: self.key == key and self.music(m))
    def music(self, m):
        """Previous, play and next when this app is the one playing."""
        for c in self.foot.get_children(): c.destroy()
        if not m or not self.key.lower().startswith(m['app'].lower()): return
        def do(meth):
            key = self.key; self.shell.quick.mp = m
            def work(): self.shell.quick.try_call(meth); time.sleep(.25); return self.shell.quick.read_media()
            bg(work, lambda r: self.key == key and self.music(r))
        self.foot.pack_start(pad(label(m['title'] + (f"  ·  {m['by']}" if m['by'] else ''), 'small', 'dim', chars=1), 0, 4, 0, 8), True, True, 0)
        for ic, meth, tip in (('media-skip-backward', 'Previous', 'Previous'), ('media-playback-' + ('pause' if m['on'] else 'start'), 'PlayPause', 'Pause' if m['on'] else 'Play'), ('media-skip-forward', 'Next', 'Next')): self.foot.pack_start(btn(sym(ic, 14), lambda meth=meth: do(meth), 'tiny', tip=tip), False, False, 0)
        self.foot.show_all()
    def cell(self, it, w, tw, th, on):
        name = label(w.get_name(), 'small', chars=1); name.set_hexpand(True); x = btn(sym('window-close', 12), lambda: w.close(GdkX11.x11_get_server_time(self.get_window())), 'tiny', tip='Close window'); x.set_opacity(0)
        top = box(False, 6, app_img(it.app.get_icon(), 16) if it.app else Gtk.Image.new_from_pixbuf(w.get_mini_icon())); top.pack_start(name, True, True, 0); top.pack_start(x, False, False, 0); top.set_size_request(tw, -1)
        pic = Gtk.DrawingArea(); pic.set_size_request(tw, th); pic.connect('draw', self.paint_pic, it, w, tw, th)
        c = Gtk.EventBox(); cls(c, 'peek', *(['on'] if on else [])); c.add(pad(box(True, 4, top, pic), 4, 8, 8, 8)); c.add_events(Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        def cross(_, e):
            if e.detail == Gdk.NotifyType.INFERIOR: return False
            inn = e.type == Gdk.EventType.ENTER_NOTIFY; q = c.get_style_context(); (q.add_class if inn else q.remove_class)('over'); x.set_opacity(inn); return False
        def pick(_, e):
            if x.get_state_flags() & Gtk.StateFlags.PRELIGHT: return False   # that click was for the X
            if e.button == 2: w.close(e.time)
            elif e.button == 1: self.close_(); it.show_win(w, GdkX11.x11_get_server_time(self.get_window()))
            return True
        c.connect('enter-notify-event', cross); c.connect('leave-notify-event', cross); c.connect('button-release-event', pick)
        w_id = w.connect('name-changed', lambda *_: name.set_text(w.get_name())); c.connect('destroy', lambda *_: w.disconnect(w_id)); return c
    def paint_pic(self, _, cr, it, w, tw, th):
        p = self.shell.switch.shots.get(w.get_xid())
        if p:
            f = min(tw/p.get_width(), th/p.get_height()); pw, ph = p.get_width()*f, p.get_height()*f; cr.translate((tw - pw)/2, (th - ph)/2); rounded(cr, pw, ph, 7); cr.clip(); cr.scale(f, f)
            Gdk.cairo_set_source_pixbuf(cr, p, 0, 0); cr.get_source().set_filter(cairo.FILTER_GOOD); cr.paint_with_alpha(.78 if w.is_minimized() else 1); return False
        rounded(cr, tw, th, 7); cr.set_source_rgba(1, 1, 1, .06); cr.fill(); i = w.get_icon()   # never seen yet: its icon
        if i: Gdk.cairo_set_source_pixbuf(cr, i, (tw - i.get_width())//2, (th - i.get_height())//2); cr.paint()
        return False

# ---------- bars ----------
class Bar(Glass):
    H = 46
    def __init__(self, shell):
        super().__init__(Gdk.WindowTypeHint.DOCK); self.shell = shell; self.shown = True; self.off = 0; self.anim = 0; self.set_accept_focus(False); self.connect('button-press-event', lambda *_: shell.close_cards())
        self.add_events(Gdk.EventMask.LEAVE_NOTIFY_MASK | Gdk.EventMask.ENTER_NOTIFY_MASK); self.connect('leave-notify-event', lambda *_: self.shell.later_update(350)); self.connect('size-allocate', lambda *_: self.lay())
    def rect(self):
        X, Y, W, H = screen_size(); _, n = self.get_preferred_size(); return self.xpos(X, W, n.width), Y + H - n.height - 8, n.width, n.height, Y + H
    def lay(self):
        x, y, w, h, b = self.rect(); self.move(x, y + int(self.off*(h + 10)))
    def hovered(self, at=None):
        x, y, w, h, b = self.rect(); px, py = at or pointer(); return self.shown and x - 4 <= px <= x + w + 4 and y - 4 <= py <= b
    def set_shown(self, on):
        if on == self.shown: return
        self.shown = on
        if self.anim: GLib.source_remove(self.anim)
        def step():
            self.off = max(0, self.off - .17) if on else min(1, self.off + .17); self.lay()
            if self.off in (0, 1): self.anim = 0; return False
            return True
        self.anim = GLib.timeout_add(16, step)

class Tray:
    """The desktop's own panel holds only app tray icons. It stays off screen until a right-click on the ^ button asks for it. Its own auto-hide must be off."""
    def __init__(self, shell): self.shell = shell; self.on = False; self.win = None; self.away = 0
    def find(self):
        w = next((w for w in Wnck.Screen.get_default().get_windows() if w.get_window_type() == Wnck.WindowType.DOCK and (w.get_class_group_name() or '').lower() == desk.PANEL), None) if desk.PANEL else None
        if w is not self.win:
            self.win = w
            if w: w.connect('geometry-changed', lambda *_: GLib.idle_add(lambda: self.lay() and False))
        if w: self.lay()
    def rect(self):
        x, y, w, h, b = self.shell.status.rect(); _, _, pw, ph = self.win.get_geometry(); return max(x, x + 4), y - ph - 6, pw, ph, b
    def lay(self):
        if not self.win: return
        x, y, w, h, b = self.rect(); y = y if self.on else b + 2; gx, gy, _, _ = self.win.get_geometry()
        if (gx, gy) != (x, y): self.win.set_geometry(Wnck.WindowGravity.STATIC, Wnck.WindowMoveResizeMask.X | Wnck.WindowMoveResizeMask.Y, x, y, w, h)
    def hovered(self):
        if not self.on or not self.win: return False
        x, y, w, h, b = self.rect(); _, px, py = Gdk.Display.get_default().get_default_seat().get_pointer().get_position(); return x - 6 <= px <= x + w + 6 and y - 6 <= py <= y + h + 6
    def set(self, on):
        if on == self.on or not self.win: return
        self.on = on; self.away = 0; self.lay(); self.shell.status.mark(); self.shell.bars_update()
        if on:
            for p in self.shell.popups: p.close_()
            self.win.make_above(); GLib.timeout_add(300, self.watch)
    def watch(self):   # closes a moment after the pointer leaves, but not under an open menu
        self.away = 0 if self.hovered() or self.shell.status.hovered() else self.away + 1
        if self.away > 4 and not self.shell.menu_grab(): self.set(False)
        return self.on

class PanelTray(Tray):
    """The same on Cinnamon. Its panels are no windows, so the settings show and hide the one that cinnamon.py made, at the top of the screen."""
    KEYS = ('panels-show-delay', '0', '2000000000'), ('panels-autohide', 'false', 'true')   # shown, hidden. The delay first, it counts from the moment the other one changes
    def __init__(self, shell): super().__init__(shell); self.set_ = Gio.Settings.new('org.cinnamon'); self.seen = False; self.lay()
    def find(self): pass
    def id(self):
        try:
            with open(HERE + '/backup/cinnamon.json') as f: n = str(json.load(f)['panel'])
        except (OSError, ValueError, KeyError): return None
        return n if any(p.split(':')[0] == n for p in self.set_.get_strv('panels-enabled')) else None
    def lay(self):
        n = self.id()
        for key, shown, hidden in self.KEYS if n else ():
            old = self.set_.get_strv(key); new = [v for v in old if v.split(':')[0] != n] + [f'{n}:{shown if self.on else hidden}']
            if sorted(new) != sorted(old): self.set_.set_strv(key, new)
        Gio.Settings.sync()
    def hovered(self): X, Y, W, H = screen_size(); x, y = pointer(); return self.on and X <= x < X + W and Y <= y < Y + 40
    def set(self, on):
        if on == self.on or (on and not self.id()): return
        self.on = on; self.away = 0; self.seen = False; self.lay(); self.shell.status.mark(); self.shell.bars_update()
        if on:
            for p in self.shell.popups: p.close_()
            GLib.timeout_add(300, self.watch)
    def watch(self):   # it is far from the ^ button: time to get there first, then it closes like the other one
        if self.hovered(): self.seen = True; self.away = 0
        else: self.away += 1
        if self.away > (4 if self.seen else 25) and not self.shell.menu_grab(): self.set(False)
        return self.on

class ShellTray(Tray):
    """The same on GNOME. Its top bar is no window either, our extension (gnome/body.js) shows and hides it."""
    def find(self): pass
    def lay(self): spawn('gdbus', 'call', '--session', '-d', 'org.gnome.Shell', '-o', '/org/glassbar/Panel', '-m', 'org.glassbar.Panel.Show', 'true' if self.on else 'false')
    def hovered(self): X, Y, W, H = screen_size(); x, y = pointer(); return self.on and X <= x < X + W and Y <= y < Y + 40
    def set(self, on):
        if on == self.on: return
        self.on = on; self.away = 0; self.seen = False; self.lay(); self.shell.status.mark(); self.shell.bars_update()
        if on:
            for p in self.shell.popups: p.close_()
            GLib.timeout_add(300, self.watch)
    watch = PanelTray.watch

class Status(Bar):
    """Bottom right strip: ^, VPN, network, volume, battery, clock, notifications."""
    W = 360
    def __init__(self, shell):
        super().__init__(shell); self.st = {}; T = shell.toggle_from
        def ic(name, cb, tip): i = sym(name, 15); b = btn(i, cb, 'stat', tip=tip); b.img = i; b.set_valign(Gtk.Align.CENTER); return b
        def own(kind, cb, tip):
            a = Gtk.DrawingArea(); a.set_size_request(18, 18); a.set_valign(Gtk.Align.CENTER); a.show(); b = btn(a, cb, 'stat', tip=tip); b.set_valign(Gtk.Align.CENTER); b.lit = b.off = False; b.face = a
            a.connect('draw', lambda _, cr: draw_glyph(cr, kind, b.lit, b.off, tuple(int(cfg['accent'][i:i+2], 16)/255 for i in (1, 3, 5)))); return b
        self.up = own('menu', lambda: T(shell.quick), 'Quick settings (right-click: app tray icons)'); self.up.connect('button-press-event', lambda _, e: e.button == 3 and (shell.tray.set(not shell.tray.on) or True)); self.vpn = own('shield', lambda: spawn('nm-connection-editor'), 'VPN')
        self.net = ic('network-wireless-signal-excellent', lambda: T(shell.quick), 'Network'); self.vol = ic('audio-volume-high', lambda: T(shell.quick), 'Volume')
        self.cell = Gtk.DrawingArea(); self.cell.set_size_request(26, 14); self.cell.set_valign(Gtk.Align.CENTER); self.charge = (50, False); self.cell.connect('draw', lambda _, cr: draw_battery(cr, *self.charge)); self.cell.show(); self.bat = btn(self.cell, lambda: T(shell.power), 'stat', tip='Battery'); self.bat.set_valign(Gtk.Align.CENTER); self.muted = False; self.news = 0; self.bell = own('bell', lambda: T(shell.notes), 'Notifications'); self.bell.connect_after('draw', self.draw_dot)
        self.vol.add_events(Gdk.EventMask.SCROLL_MASK); self.vol.connect('scroll-event', self.wheel)
        self.t1, self.t2 = label('', x=1, ell=False), label('', x=1, ell=False); now = btn(box(True, 0, self.t1, self.t2), lambda: shell.shots.rec.stop() if shell.shots.rec else T(shell.cal), 'now'); now.set_valign(Gtk.Align.CENTER)
        b = pad(box(False, 3), 4, 8, 4, 8); sep = lambda: pad(cls(Gtk.Box(), 'line'), 9, 5, 9, 5)
        for w in (self.bell, now, sep(), self.bat, self.vol, self.net, self.vpn, sep(), self.up): b.pack_end(w, False, False, 0)
        b.set_size_request(self.W - 16, self.H - 8); self.add(b); self.tick(); self.slow(); GLib.timeout_add(1000, self.tick); GLib.timeout_add(5000, self.slow)
        def plug(*_): self.turn = -1; GLib.timeout_add(400, lambda: self.slow() and False)   # the cable in or out shows at once
        try: self.sys = Gio.bus_get_sync(Gio.BusType.SYSTEM); self.sys.signal_subscribe('org.freedesktop.UPower', 'org.freedesktop.DBus.Properties', 'PropertiesChanged', '/org/freedesktop/UPower', None, 0, plug)
        except GLib.Error: pass
        threading.Thread(target=self.listen, daemon=True).start()
    def xpos(self, X, W, w): return X + W - w - 8
    def frame(self, W, H):   # under an open card this is its lower end
        c = None if self.top else next((p for p in self.shell.cards if p.get_visible()), None); h = c.get_allocated_height() if c else 0; return 0, -h, W, H + h
    def wheel(self, _, e):
        d = {Gdk.ScrollDirection.UP: 'up', Gdk.ScrollDirection.DOWN: 'down'}.get(e.direction); k = HOME + '/.local/bin/volume-key'
        if d: spawn(k, d) if os.path.exists(k) else spawn('pactl', 'set-sink-volume', '@DEFAULT_SINK@', '+5%' if d == 'up' else '-5%')
        return True
    def tick(self):
        n = datetime.datetime.now(); a, b = n.strftime('%-I:%M ') + ('am' if n.hour < 12 else 'pm'), n.strftime('%d.%m.%Y')
        rec = getattr(self.shell, 'shots', None); rec = rec and rec.rec and rec.rec.line()
        if rec: b = '● ' + rec
        foc = not rec and getattr(self.shell, 'agenda', None) and self.shell.agenda.focus.line()
        if foc: b = foc
        c = self.t2.get_style_context(); (c.add_class if rec else c.remove_class)('filming'); (c.add_class if foc else c.remove_class)('focusing')
        if self.t1.get_text() != a: self.t1.set_text(a)
        if self.t2.get_text() != b: self.t2.set_text(b)
        return True
    def icon(self, b, name, tip):
        if self.st.get(b) != (name, tip): self.st[b] = (name, tip); b.img.set_from_icon_name(name + '-symbolic', Gtk.IconSize.MENU); b.set_tooltip_text(tip)
    def slow(self):   # plain file reads, no processes
        def rd(p):
            try:
                with open(p) as f: return f.read().strip()
            except OSError: return ''
        N = '/sys/class/net'; devs = os.listdir(N); up = lambda d: rd(f'{N}/{d}/operstate') == 'up'
        wl = next((d for d in devs if os.path.isdir(f'{N}/{d}/wireless') and up(d)), None); eth = any(d.startswith(('en', 'eth')) and up(d) for d in devs); vpn = [d for d in devs if d.startswith(('tun', 'tap', 'wg', 'ppp', 'proton'))]
        if eth: self.icon(self.net, 'network-wired', 'Ethernet connected')
        elif wl:
            m = re.search(re.escape(wl) + r':\s+\S+\s+([\d.]+)', rd('/proc/net/wireless')); q = float(m[1])/70 if m else 1
            self.icon(self.net, 'network-wireless-signal-' + ('excellent' if q > .75 else 'good' if q > .5 else 'ok' if q > .25 else 'weak'), 'Wi-Fi connected')
        else: self.icon(self.net, 'network-wireless-offline', 'Not connected')
        if self.vpn.lit != bool(vpn): self.vpn.lit = bool(vpn); self.vpn.face.queue_draw()
        self.vpn.set_tooltip_text('VPN on: ' + ', '.join(vpn) if vpn else 'VPN off')
        self.turn = getattr(self, 'turn', -1) + 1
        if self.turn % 3: return True   # the battery takes its time to answer
        P = '/sys/class/power_supply'; bat = next((d for d in sorted(os.listdir(P)) if d.startswith('BAT')), None) if os.path.isdir(P) else None; self.bat.set_no_show_all(not bat); self.bat.set_visible(bool(bat))
        if bat:
            pc = int(rd(f'{P}/{bat}/capacity') or 0); st = rd(f'{P}/{bat}/status'); at = (pc, st == 'Charging'); self.bat.set_tooltip_text(f'Battery {pc}%, {st.lower()}')
            if at != self.charge: self.charge = at; self.cell.queue_draw()
            care = getattr(self.shell, 'care', None); care and care.power(pc, st)
        return True
    def listen(self):
        """Volume changes arrive as events, so nothing polls."""
        def read(): v = re.search(r'(\d+)%', sh('pactl', 'get-sink-volume', '@DEFAULT_SINK@')); m = 'yes' in sh('pactl', 'get-sink-mute', '@DEFAULT_SINK@'); GLib.idle_add(lambda: self.volume(int(v[1]) if v else 0, m) and False)
        dnd = desk.quiet(); GLib.idle_add(lambda: self.quiet(dnd) and False)
        while True:
            read()
            try:
                p = self.sub = subprocess.Popen(['pactl', 'subscribe'], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, env={**os.environ, 'LC_ALL': 'C'})
                for l in p.stdout:
                    if ' on sink #' in l or ' on server' in l: read()
            except OSError: return
            time.sleep(3)
    def level(self, *a):
        if not self.shell.quick.get_visible(): self.shell.osd.pop(*a)   # quick settings already shows the sliders
    def watch_light(self):
        bl = self.shell.quick.bl
        if not bl: return
        fd = os.open(bl + '/actual_brightness', os.O_RDONLY); top = int(open(bl + '/max_brightness').read())
        def get(): os.lseek(fd, 0, 0); return round(100*int(os.read(fd, 16) or 0)/top)
        self.light = get()
        def moved(*_):   # the kernel signals this file, nothing polls
            v = get()
            if v != self.light: self.light = v; self.level('display-brightness', v)
            return True
        GLib.io_add_watch(fd, GLib.PRIORITY_DEFAULT, GLib.IOCondition.PRI, moved)
    def volume(self, v, m):
        old, self.heard = getattr(self, 'heard', None), (v, m)
        if old and old != (v, m): self.level('audio-volume-' + ('muted' if m or not v else 'low' if v < 34 else 'medium' if v < 67 else 'high'), 0 if m else v, 'Muted' if m else None)
        self.icon(self.vol, 'audio-volume-' + ('muted' if m or not v else 'low' if v < 34 else 'medium' if v < 67 else 'high'), 'Muted' if m else f'Volume {v}%')
    def draw_dot(self, w, cr):
        if self.news: cr.set_source_rgb(*(int(cfg['accent'][i:i+2], 16)/255 for i in (1, 3, 5))); cr.arc(w.get_allocated_width() - 8, 8, 3.5, 0, 6.2832); cr.fill()
        return False
    def dot(self, n):
        if n == self.news: return
        self.news = n; self.bell.lit = bool(n); self.bell.queue_draw()
    def quiet(self, on):
        if on == self.muted: return
        self.muted = on; self.bell.off = on; self.bell.set_tooltip_text('Do not disturb is on' if on else 'Notifications'); self.bell.queue_draw()
    def feed(self, d): self.volume(d['vol'], d['mute']); self.quiet(d['dnd'])
    def mark(self):
        """Join the strip to an open card, and light the button that owns it."""
        q, c, p, n, *_ = seen = [x.get_visible() for x in self.shell.cards]; self.top = not any(seen); self.back = self.shell.behind() if self.top else self.shell.column; at = (*seen, self.shell.tray.on, self.back)
        if at == getattr(self, 'marked', None): return
        self.marked = at; self.queue_draw()
        for b, on in ((self.vol, q), (self.net, q), (self.bell, n), (self.bat, p), (self.up, q or self.shell.tray.on)): x = b.get_style_context(); (x.add_class if on else x.remove_class)('on')

class Left(Bar):
    def __init__(self, shell):
        super().__init__(shell); im = self.logo = Gtk.Image(); self.load_logo()
        self.word = label('Search', 'dim'); s = self.find = btn(box(False, 10, sym('edit-find', 14), self.word), lambda: shell.search.toggle(), 'pill'); self.folded = False; s.set_size_request(190, -1); s.set_valign(Gtk.Align.CENTER)
        go = btn(im, lambda: shell.start.toggle(), 'dockbtn', tip='Start (right-click: widgets)'); go.connect('button-press-event', lambda _, e: e.button == 3 and (shell.desk.menu(e, go) or True)); b = pad(box(False, 6, go, s), 4, 8, 4, 5); b.set_size_request(-1, self.H - 8); self.add(b)
    def fold(self, on):
        if on == self.folded: return
        self.folded = on; self.word.set_no_show_all(on); self.word.set_visible(not on); self.find.set_size_request(-1 if on else 190, -1); self.resize(1, 1)
    def load_logo(self):
        try: self.logo.set_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_size(logo_file() or '', 26, 26))
        except GLib.Error: self.logo.set_from_icon_name('view-app-grid-symbolic', Gtk.IconSize.MENU); self.logo.set_pixel_size(20)
    def xpos(self, X, W, w): return X + 8

class Lifted(Gtk.Window):
    """The icon while it is out of the dock. It follows the pointer, clicks pass through it."""
    PX = 42
    def __init__(self, image):
        super().__init__(type=Gtk.WindowType.POPUP); self.set_app_paintable(True); v = self.get_screen().get_rgba_visual(); v and self.set_visual(v)
        self.connect('draw', lambda w, cr: (cr.set_operator(cairo.OPERATOR_SOURCE), cr.set_source_rgba(0, 0, 0, 0), cr.paint(), cr.set_operator(cairo.OPERATOR_OVER), False)[-1])
        self.add(image); image.set_size_request(self.PX, self.PX); self.input_shape_combine_region(cairo.Region())
    def at(self, x, y): self.x, self.y = x, y; self.move(int(x - self.PX/2), int(y - self.PX/2))
    def land(self, x, y, done):
        """Glide to the free slot, then hand over to the icon in the dock."""
        x0, y0, t0 = self.x, self.y, time.monotonic()
        def step():
            t = min(1, (time.monotonic() - t0)/.14); k = 1 - (1 - t)**3; self.at(x0 + (x - x0)*k, y0 + (y - y0)*k)
            if t < 1: return True
            done(); self.destroy(); return False
        GLib.timeout_add(12, step)

def draggable(b, row, dock, dropped):
    """Hold and slide to reorder b inside row. b.drag stays set until the next press, so the release is not taken as a click."""
    b.drag = False; b.lift = None; b.from_x = None; b.add_events(Gdk.EventMask.BUTTON1_MOTION_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK)
    def press(_, e):
        if e.button == 1: b.drag = False; b.from_x = e.x_root
        return False
    def move(_, e):
        if b.from_x is None or not e.state & Gdk.ModifierType.BUTTON1_MASK: return False   # pressed elsewhere
        if not b.drag:
            if abs(e.x_root - b.from_x) < 8: return False
            b.drag = dock.moving = dock.shell.menu = True; dock.shell.peek.close_(); b.set_opacity(0); b.set_has_tooltip(False); b.lift = Lifted(b.big()); b.lift.at(e.x_root, e.y_root - 6); b.lift.show_all()
        b.lift.at(e.x_root, e.y_root - 6)
        x = e.x_root - row.get_window().get_origin()[1]; kids = row.get_children(); to = 0
        for k in kids:
            a = k.get_allocation(); to += k is not b and a.x + a.width/2 < x
        if kids.index(b) != to: row.reorder_child(b, to)
        return True
    def end(*_):
        if dock.moving and b.drag:
            f, b.lift = b.lift, None; row.check_resize(); a = b.get_allocation(); _, ox, oy = row.get_window().get_origin()
            def done():
                dock.moving = False; b.set_opacity(1); b.set_has_tooltip(True); dock.shell.menu = False; dropped(); dock.shell.later_update(400)
            f.land(ox + a.x + a.width/2, oy + a.y + a.height/2, done) if f else done()
        return False
    b.connect('button-press-event', press); b.connect('motion-notify-event', move); b.connect('button-release-event', end); b.connect('grab-broken-event', end)

class DockItem(Gtk.Button):
    def __init__(self, dock, key):
        super().__init__(); self.dock, self.key, self.wins = dock, key, []; self.app = dock.shell.apps.by_id.get(key); cls(self, 'dockbtn'); self.set_relief(Gtk.ReliefStyle.NONE); self.img = None
        self.connect('clicked', lambda *_: self.drag or self.hit()); draggable(self, dock.row, dock, lambda: dock.dropped(self)); self.connect('button-press-event', self.press); self.connect_after('draw', self.dots)
        self.rolled = 0; self.add_events(Gdk.EventMask.SCROLL_MASK); self.connect('scroll-event', self.roll)
        self.connect('enter-notify-event', lambda *_: dock.shell.peek.want(self) and False); self.connect('leave-notify-event', lambda *_: dock.shell.peek.cancel() and False)
    def big(self):
        if self.app: return app_img(self.app.get_icon(), Lifted.PX)
        return Gtk.Image.new_from_pixbuf(self.wins[0].get_icon().scale_simple(Lifted.PX, Lifted.PX, GdkPixbuf.InterpType.BILINEAR))
    def update(self, wins, active):
        was = getattr(self, 'seen', None); self.wins, self.act = wins, active in wins if active else False; self.seen = (len(wins), self.act)
        if self.img and was == self.seen: return
        if not self.img:
            if self.app: self.img = app_img(self.app.get_icon(), 30)
            else: self.img = Gtk.Image.new_from_pixbuf(wins[0].get_icon().scale_simple(30, 30, GdkPixbuf.InterpType.BILINEAR))
            self.add(self.img)
        self.set_tooltip_text(None if wins else self.app.get_display_name()); self.queue_draw()   # open apps show their windows instead
    def dots(self, w, cr):
        if not self.wins: return False
        W, H = self.get_allocated_width(), self.get_allocated_height(); bits = ([12] if self.act else [4]) + [4]*(min(3, len(self.wins)) - 1); x = (W - sum(bits) - 3*(len(bits) - 1))/2   # one mark per window, three at most
        for n in bits: cr.set_source_rgba(1, 1, 1, .95 if n > 4 else .55); cr.rectangle(x, H - 3, n, 2.5); cr.fill(); x += n + 3
        return False
    def roll(self, _, e):   # the wheel goes through the windows of the app
        if e.direction not in (Gdk.ScrollDirection.UP, Gdk.ScrollDirection.DOWN) or not self.wins or time.monotonic() - self.rolled < .15: return True
        self.rolled = time.monotonic(); a = self.dock.shell.scr.get_active_window(); n = 1 if e.direction == Gdk.ScrollDirection.DOWN else -1
        self.dock.shell.peek.cancel(); self.show_win(self.wins[(self.wins.index(a) + n) % len(self.wins)] if a in self.wins else self.wins[0], GdkX11.x11_get_server_time(self.dock.get_window())); return True
    def hit(self):
        t = Gtk.get_current_event_time(); peek = self.dock.shell.peek
        for p in self.dock.shell.popups: p.close_()
        if len(self.wins) > 1: return peek.click(self)
        peek.close_()
        if not self.wins: return launch(self.app)
        if self.act: return self.wins[0].minimize()
        self.show_win(self.wins[0], t)
    def show_win(self, w, t):
        s = w.get_workspace()
        if s and s != w.get_screen().get_active_workspace(): s.activate(t)
        w.activate(t)
    def press(self, _, e):
        self.dock.shell.peek.cancel()
        if e.button != 1: self.dock.shell.peek.close_()
        if e.button == 2 and self.app: launch(self.app); return True
        if e.button != 3: return False
        m = Gtk.Menu()
        def add(t, cb): i = Gtk.MenuItem(label=t); i.connect('activate', lambda *_: cb()); m.append(i)
        for w in self.wins: n = w.get_name(); add(n if len(n) < 50 else n[:48] + '…', lambda w=w: self.show_win(w, Gtk.get_current_event_time()))
        if self.wins: m.append(Gtk.SeparatorMenuItem())
        if self.app:
            add('New window' if self.wins else 'Open', lambda: launch(self.app))
            for a in self.app.list_actions(): add(self.app.get_action_name(a), lambda a=a: self.app.launch_action(a, None))
            pin = self.key in cfg['dock']
            def flip(): cfg['dock'] = [k for k in cfg['dock'] if k != self.key] if pin else cfg['dock'] + [self.key]; save_cfg(); self.dock.rebuild()
            add('Unpin from dock' if pin else 'Pin to dock', flip)
        if self.wins: add('Close' if len(self.wins) == 1 else 'Close all', lambda ws=list(self.wins): [w.close(GdkX11.x11_get_server_time(self.dock.get_window())) for w in ws])
        self.dock.pop(m, self, e); return True

class Dock(Bar):
    def __init__(self, shell):
        super().__init__(shell); self.items = {}; self.moving = False; self.loose = []; self.row = box(False, 3); self.tail = box(False, 3); self.sep = pad(cls(Gtk.Box(), 'line'), 9, 4, 9, 4)
        b = pad(box(False, 0, self.row, self.sep, self.tail), 3, 6, 3, 6); b.set_size_request(-1, self.H - 6); self.add(b); self.places()
    PLACES = {'trash': ('user-trash', 'Trash', lambda: 'trash:///'), 'downloads': ('folder-download', 'Downloads', lambda: GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOWNLOAD) or HOME)}
    def places(self):
        for c in self.tail.get_children(): c.destroy()
        for k in cfg['places']:
            if k not in self.PLACES: continue
            ic, tip, uri = self.PLACES[k]; b = btn(app_img(Gio.ThemedIcon.new(ic), 30), None, 'dockbtn', tip=tip); b.key = k; b.big = lambda ic=ic: app_img(Gio.ThemedIcon.new(ic), Lifted.PX); b.connect('clicked', lambda w, u=uri: w.drag or (self.shell.close_cards(), spawn(desk.FILES, u()))); draggable(b, self.tail, self, self.dropped_place)
            b.connect('button-press-event', lambda w, e, k=k: e.button == 3 and (self.place_menu(w, e, k) or True)); self.tail.pack_start(b, False, False, 0)
        self.tail.show_all(); on = bool(self.tail.get_children()); self.sep.set_no_show_all(not on); self.sep.set_visible(on); self.resize(1, 1)
    def set_place(self, k, on): cfg['places'] = [p for p in cfg['places'] if p != k] + [k]*on; save_cfg(); self.places()
    def dropped_place(self): cfg['places'] = [b.key for b in self.tail.get_children()]; save_cfg()
    def dropped(self, it):
        """Save the new order. An open app dropped among the pinned ones gets pinned there."""
        order = [w.key for w in self.row.get_children()]; pins = cfg['dock']; after = order[order.index(it.key) + 1:]
        new = [k for k in order if k in pins or (k == it.key and it.app and any(a in pins for a in after))]
        cfg['dock'] = new + [k for k in pins if k not in order]; self.loose = [k for k in order if k not in new]; save_cfg(); self.sync()
    def place_menu(self, w, e, k):
        m = Gtk.Menu()
        for t, cb in (('Open', w.clicked), ('Unpin from dock', lambda: self.set_place(k, False))): i = Gtk.MenuItem(label=t); i.connect('activate', lambda _, cb=cb: cb()); m.append(i)
        self.pop(m, w, e)
    def pop(self, m, w, e):
        for k in self.PLACES:   # a way back for anything removed
            if k not in cfg['places']: i = Gtk.MenuItem(label=f'Add {self.PLACES[k][1]} to dock'); i.connect('activate', lambda _, k=k: self.set_place(k, True)); m.append(i)
        self.shell.menu = True
        def done(*_): self.shell.menu = False; self.shell.later_update(400)
        m.connect('deactivate', done); m.attach_to_widget(w); m.show_all(); m.popup_at_widget(w, Gdk.Gravity.NORTH, Gdk.Gravity.SOUTH, e)
    def xpos(self, X, W, w):
        """In the middle. On a small screen it makes room for the clock side, and the search box folds to its icon."""
        st = getattr(self.shell, 'status', None); side = st.get_preferred_size()[1].width + 16 if st else 0; return max(X + 8, min(X + (W - w)//2, X + W - side - w))
    def lay(self):
        super().lay(); X, _, W, _ = screen_size(); getattr(self.shell, 'left', None) and self.shell.left.fold(self.xpos(X, W, self.get_preferred_size()[1].width) < X + 272)
    def nth(self, n):   # Super+number
        k = self.row.get_children()
        if n > len(k): return
        it = k[n - 1]; t = GdkX11.x11_get_server_time(self.get_window()); self.shell.close_cards()
        if not it.wins: return launch(it.app)
        if not it.act: return it.show_win(it.wins[0], t)
        if len(it.wins) == 1: return it.wins[0].minimize()
        it.show_win(it.wins[(it.wins.index(self.shell.scr.get_active_window()) + 1) % len(it.wins)], t)
    def rebuild(self):
        for c in self.row.get_children(): c.destroy()
        self.items = {}; self.sync()
    def sync(self):
        if self.moving: return   # dropped() syncs
        s = Wnck.Screen.get_default(); act = s.get_active_window(); g = {}
        for w in s.get_windows():
            if w.is_skip_tasklist() or w.get_window_type() in (Wnck.WindowType.DOCK, Wnck.WindowType.DESKTOP): continue
            g.setdefault(self.shell.apps.for_window(w), []).append(w)
        want = [k for k in cfg['dock'] if k in self.shell.apps.by_id] + sorted((k for k in g if k not in cfg['dock']), key=lambda k: self.loose.index(k) if k in self.loose else 99)
        for k in [k for k in self.items if k not in want]: self.items.pop(k).destroy()
        for n, k in enumerate(want):
            if k not in self.items: self.items[k] = DockItem(self, k); self.row.pack_start(self.items[k], False, False, 0)
            self.row.reorder_child(self.items[k], n); self.items[k].update(g.get(k, []), act)
        self.row.show_all(); self.resize(1, 1); self.shell.peek.sync()

class Shell(Gtk.Application):
    def __init__(self): super().__init__(application_id='org.glassbar.Shell', flags=Gio.ApplicationFlags.HANDLES_OPEN); self.warming = None; self.cooled = False; self.menu = False; self.newer = None; self.pending = 0; self.dock = None; self.column = self.strip = self.desk = self.settings = None
    def do_startup(self):
        Gtk.Application.do_startup(self)
        for n, f in (('settings', lambda: self.dock and self.open_settings()), ('start', lambda: self.start.toggle()), ('search', lambda: self.search.toggle()), ('quick', lambda: self.quick.toggle()), ('calendar', lambda: self.cal.toggle()), ('battery', lambda: self.power.toggle()), ('clipboard', lambda: self.clips.toggle()), ('emoji', lambda: self.emoji.toggle()), ('notifications', lambda: self.toggle_from(self.notes)), ('keys', lambda: self.keys.toggle()), ('tiles', lambda: self.tiles.toggle()), ('tileall', lambda: self.tiler.all()), ('backgrounds', lambda: self.papers.toggle()), ('nextbackground', lambda: self.walls.step()), ('overview', lambda: self.over.toggle()), ('shot', lambda: self.shots.start()), ('record', lambda: self.shots.start(True)), ('focus', lambda: self.agenda.focus.toggle()), ('layouts', lambda: self.layouts.toggle()), ('memory', lambda: self.toggle_from(self.mem)), ('phone', lambda: self.toggle_from(self.phone)), ('timetable', lambda: self.table.toggle()), ('cool', lambda: self.toggle_from(self.heat)), ('usage', lambda: self.toggle_from(self.used)), ('study', lambda: self.study.toggle()), ('snippets', lambda: self.snips.toggle()), ('voice', lambda: self.voice.toggle()), ('words', lambda: self.shots.start(what='words')), ('colour', lambda: self.shots.start(what='colour')), ('left', lambda: self.tiler.side(0)), ('right', lambda: self.tiler.side(1)), *((f'app{i}', lambda i=i: self.dock.nth(i)) for i in range(1, 10)), ('next', lambda: self.switch.step(1)), ('previous', lambda: self.switch.step(-1)), ('window', lambda: self.switch.same_app()), ('quit', self.leave)):
            a = Gio.SimpleAction.new(n, None); a.connect('activate', lambda *_, f=f: f()); self.add_action(a)
    def do_open(self, files, n, hint):
        """Quick look from the file manager lands here."""
        if self.dock: self.look.show_files([f.get_path() for f in files if f.get_path()])
    def leave(self):
        p = getattr(self.status, 'sub', None); p and p.terminate(); self.shots.rec and self.shots.rec.stop(); self.usage.save(); self.cooler.free(); self.snips.hush(); self.notes.end(); self.tray.on = True; self.tray.lay(); Gdk.Display.get_default().sync(); self.quit()
    def toggle_from(self, p): self.tray.set(False); p.toggle()
    def menu_grab(self):
        """True while some menu (battery, volume, network) holds the pointer."""
        seat = Gdk.Display.get_default().get_default_seat(); st = seat.grab(self.dock.get_window(), Gdk.SeatCapabilities.ALL_POINTING, True, None, None, None)
        if st == Gdk.GrabStatus.SUCCESS: seat.ungrab()
        return st == Gdk.GrabStatus.ALREADY_GRABBED
    def do_activate(self):
        if self.dock: return
        try: calm()
        except AttributeError as e: print('x errors:', e, file=sys.stderr)
        p = self.css = Gtk.CssProvider(); p.load_from_data(css()); Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), p, 900)   # above ~/.config/gtk-3.0/gtk.css
        Gtk.Settings.get_default().set_property('gtk-application-prefer-dark-theme', True)
        self.set_icons()
        self.apps = Apps(); self.start, self.search, self.quick, self.cal, self.power = Start(self), Search(self), Quick(self), Calendar(self), Battery(self); import extras, tiles, walls, overview, shots, agenda, quicklook, ambient, layouts, notes, care, classes, phone, cool, usage, helpers, study; self.shots = shots.Shots(self); self.papers = walls.Papers(self); self.tiles, self.fill = tiles.Tiles(self), tiles.Fill(self); self.clips, self.emoji, self.notes, self.keys = extras.Clips(self), extras.Emoji(self), notes.Notes(self), extras.Keys(self); self.mem, self.phone, self.table = care.Memory(self), phone.Phone(self), classes.Table(self); self.heat, self.used, self.snips, self.hands, self.voice, self.study = cool.Cool(self), usage.Usage(self), helpers.Snips(self), helpers.Hands(self), helpers.Voice(self), study.Study(self); self.cards = (self.quick, self.cal, self.power, self.notes, self.mem, self.phone, self.heat, self.used); self.popups = (self.mem, self.phone, self.table, self.heat, self.used, self.snips, self.start, self.search, self.quick, self.cal, self.power, self.clips, self.emoji, self.notes, self.keys, self.tiles, self.fill, self.papers); self.peek = Peek(self); self.dock, self.left = Dock(self), Left(self); self.osd = Level(); self.tray = (PanelTray if desk.CINNAMON else ShellTray if desk.KIND == "GNOME" else Tray)(self); self.status = Status(self); self.status.connect('size-allocate', lambda *_: self.dock.lay()); self.status.watch_light(); self.quick.night_on and bg(lambda: [sh(*c) for c in self.quick.gamma()]); self.bars = [self.dock, self.left, self.status]
        for w in (*self.popups, *self.bars, self.peek): self.add_window(w)
        s = self.scr = Wnck.Screen.get_default(); s.force_update(); self.over = overview.Overview(self); self.look = quicklook.Look(self); self.dock.sync()
        [b.show_all() for b in self.bars]; self.tray.find()
        for g in ('active-window-changed', 'active-workspace-changed', 'window-closed'): s.connect(g, lambda *_: self.changed())
        self.switch = Switcher(self); self.tiler = tiles.Tiler(self); self.layouts = layouts.Layouts(self); self.popups += (self.over, self.look, self.layouts); [self.add_window(p) for p in self.popups[-3:]]; self.corners = ambient.Corners(self); self.sun = ambient.Sun(self)
        try: quicklook.hook(cfg['look'])
        except OSError as e: print('no quick look:', e, file=sys.stderr)
        s.connect('window-opened', lambda _, w: (self.watch(w), self.changed())); [self.watch(w) for w in s.get_windows()]
        self.care = care.Care(self); self.cooler = cool.Cooler(self); self.usage = usage.Tracker(self); self.agenda = agenda.Agenda(self); self.cal.join(self.agenda); import widgets; self.desk = widgets.Desk(self); self.follow(); self.walls = walls.Walls(self); GLib.timeout_add(2500, lambda: self.quick.poll() or self.warm()); GLib.timeout_add_seconds(90, lambda: trim() or True)
        self.paper_wait = 0
        def moved(*_):
            if self.paper_wait: GLib.source_remove(self.paper_wait)
            def now(): self.paper_wait = 0; return self.new_paper()
            self.paper_wait = GLib.timeout_add(400, now)
        self.paper_file = desk.watch_wallpaper(moved)
        if desk.OTHER: import grab; self.grab = grab.Keys(self)
        self.apps.mon.connect_after('changed', lambda *_: self.dock.rebuild()); Gdk.Screen.get_default().connect('size-changed', lambda *_: [b.lay() for b in self.bars]); self.later_update(300)
    def warm(self):
        """Draw every card once, invisible and out of reach, while nobody waits. The first drawing loads all icons and would take a third of a second."""
        todo = [p for p in self.popups if p not in (self.fill, self.papers, self.over, self.look, self.mem, self.phone, self.table, self.heat, self.used, self.snips)]
        def one():
            while todo and todo[0].opened: todo.pop(0)   # they opened it themselves, so it is drawn already
            if self.cooled or not todo or self.menu or self.switch.on or any(q.get_visible() for q in self.popups): return False   # somebody is at work: leave it
            p = self.warming = todo.pop(0); p.get_child().show_all(); p.set_opacity(0); p.set_accept_focus(False); p.input_shape_combine_region(cairo.Region()); Gtk.Window.show(p); GLib.timeout_add(90, done, p); return False
        def done(p):
            if self.warming is p: self.cool(); GLib.timeout_add(30, one)
            return False
        self.cooled = False; one(); return False
    def cool(self):
        """End the drawing of one card. It never stays on the screen."""
        p, self.warming = self.warming, None; GLib.timeout_add(1500, trim)
        if p: p.hide(); p.input_shape_combine_region(None); p.set_accept_focus(True); p.set_opacity(1); self.later_update(60)
    def set_icons(self):
        if cfg['icons'] and any(os.path.isdir(d + '/' + cfg['icons']) for d in ('/usr/share/icons', HOME + '/.local/share/icons', HOME + '/.icons')): Gtk.Settings.get_default().set_property('gtk-icon-theme-name', cfg['icons'])
    def open_settings(self, page=None):
        import settings; self.close_cards()
        if not self.settings: self.settings = settings.Settings(self); self.add_window(self.settings)
        self.settings.open(page)
    def restyle(self, wall=False):
        """Colour, glass, logo or wallpaper changed: show it at once."""
        import widgets; global ACCENT; self.css.load_from_data(css()); widgets.ACC = ACCENT = tuple(int(cfg['accent'][i:i+2], 16)/255 for i in (1, 3, 5)); self.left.load_logo()
        if wall: self.desk.paper()
        for w in self.desk.live.values(): w.frost(*(w.pos or w.get_position()))
        for b in self.bars: b.back = self.behind()
        self.bars_update()
        for w in (*self.bars, *self.desk.live.values()): w.queue_draw()
    def follow(self, done=None):
        """Accent from the wallpaper. A grey one has none to give, then their own colour stays."""
        own = cfg['own'] or cfg['accent']; c = (self.desk.hue if cfg['follow'] else None) or own; cfg['own'] = own
        if c == cfg['accent']: return False
        cfg['accent'] = c; save_cfg(); self.restyle(); s = self.settings
        if s: [d.queue_draw() for d in s.dots]; s.pic.queue_draw()
        bg(lambda: subprocess.run([sys.executable, HERE + '/look.py', '--reload'], capture_output=True), done); return True
    def new_paper(self):
        """The wallpaper changed, from our settings or from anywhere else."""
        old = self.desk.path; self.desk.paper()
        if self.desk.path != old: self.follow() or self.restyle()
        if self.desk.path != old and self.settings: self.settings.back = self.desk.soft; self.settings.queue_draw()
        return False
    def watch(self, w):
        for g in ('geometry-changed', 'state-changed', 'workspace-changed'): w.connect(g, lambda *_: self.later_update())
        w.connect('geometry-changed', self.tiler.moved)
        for g in ('class-changed',): w.connect(g, lambda *_: self.changed())
    def changed(self):
        if not getattr(self, 'syncing', 0): self.syncing = GLib.timeout_add(40, self.do_sync)
    def do_sync(self): self.syncing = 0; self.dock.sync(); self.tray.find(); self.bars_update(); return False
    def later_update(self, ms=120):
        if self.pending: GLib.source_remove(self.pending)
        def f(): self.pending = 0; self.bars_update(); return False
        self.pending = GLib.timeout_add(ms, f)
    def press_at(self, x, y):
        """A tooltip over a bar can catch a click meant for the button below it. Hand it on."""
        for b in self.bars:
            ox, oy = b.get_window().get_origin()[1:]; todo = [b.get_child()]
            while b.shown and todo:
                w = todo.pop(); a = w.get_allocation()
                if not w.get_visible() or not (a.x <= x - ox < a.x + a.width and a.y <= y - oy < a.y + a.height): continue
                if isinstance(w, Gtk.Button): return w.clicked()
                if isinstance(w, Gtk.Container): todo += w.get_children()
    def close_cards(self):
        self.peek.close_()
        for p in self.popups: p.close_()
    def behind(self): return self.strip or (self.desk.wall if self.desk else None)   # windows under the bars, else the wallpaper
    def at_edge(self, px, at=None):
        X, Y, W, H = screen_size(); x, y = at or pointer(); return X <= x < X + W and Y + H - px <= y < Y + H
    def edge(self):
        """Looks at the pointer while the bars are hidden. A strip window at the edge could be covered by other windows, this cannot."""
        if self.dock.shown: self.edging = 0; return False
        at = pointer(); X, Y, W, H = screen_size(); ms = 60 if at[1] > Y + H - 260 else 150   # often near the edge, seldom far from it or while the mouse rests
        if at != self.rested[0]: self.rested = (at, time.monotonic())
        elif time.monotonic() - self.rested[1] > 4: ms = 250
        if self.at_edge(3, at): self.bars_update(True)
        self.edging = 0 if self.dock.shown else GLib.timeout_add(ms, self.edge); return False
    def bars_update(self, reveal=False):
        """Hide the bars together when a window sits on top of them, show them on hover or on a free desktop."""
        if self.warming: return
        ws = self.scr.get_active_workspace(); act = self.scr.get_active_window(); full = bool(act and act.is_fullscreen()); rects = [b.rect() for b in self.bars]; cover = False
        for w in self.scr.get_windows():
            if w.is_minimized() or w.is_skip_tasklist() or w.get_window_type() in (Wnck.WindowType.DOCK, Wnck.WindowType.DESKTOP) or (ws and not w.is_visible_on_workspace(ws)): continue
            x, y, wd, h = w.get_client_window_geometry(); cover |= any(x < rx + rw and x + wd > rx and y < ry + rh and y + h > ry for rx, ry, rw, rh, _ in rects)
        at = pointer(); self.status.mark(); hover = any(b.hovered(at) for b in self.bars) or self.at_edge(66 if self.dock.shown else 3, at); pop = self.tray.on or bool(self.peek.key) or any(p.get_visible() for p in self.popups); on = not cfg['autohide'] or not cover or self.menu or pop or hover or (reveal and not full)
        if not on and self.dock.shown and self.menu_grab(): return self.later_update(400)
        if not cover: self.strip = None
        elif on and not self.dock.shown and self.dock.off == 1: X, Y, W, H = screen_size(); self.strip = Scene.grab(X, Y + H - 72, W, 72, soft=False)
        for b in self.bars:
            if b is not self.status and b.back is not self.behind(): b.back = self.behind(); b.queue_draw()
            b.set_shown(on)
        self.status.mark()
        if not on and not getattr(self, 'edging', 0): self.rested = (None, 0); self.edging = GLib.timeout_add(70, self.edge)
        if on and cover and not pop and (hover or reveal): self.later_update(400)   # keep checking until the pointer leaves

def calm():
    """X may tell us that a preview's picture is already gone, because its window closed first. That is fine, but GTK would end the program over it.
    So one of GTK's own traps stays open for good. An XSetErrorHandler of ours is not enough: GTK puts its own back for a moment each time it opens a trap."""
    Gdk.Display.get_default().error_trap_push()
if __name__ == '__main__':
    import signal; signal.signal(signal.SIGINT, signal.SIG_DFL); GLib.set_prgname('glassbar'); app = Shell()
    if '--settings' in sys.argv:   # the entry in the app menu
        app.register(); app.activate()
        if app.get_is_remote(): app.activate_action('settings'); app.get_dbus_connection().flush_sync(None); sys.exit()
        GLib.idle_add(lambda: app.open_settings() and False)
    sys.exit(app.run([]))
