"""Desktop widgets for glassbar: clock, weather, system, music, calendar, tasks. Loaded by glassbar.py."""
import calendar, datetime, json, math, os, time, urllib.parse, urllib.request
import gi
from gi.repository import Gtk, Gdk, GdkPixbuf, Gio, GLib
import cairo
from PIL import Image
from __main__ import Glass, Popup, cfg, save_cfg, Scene, cls, label, box, sym, btn, pad, bg, sh, spawn, screen_size, GLib, HERE

ACC = tuple(int(cfg['accent'][i:i+2], 16)/255 for i in (1, 3, 5)); GAP = 16; W = max(270, (screen_size()[2] - 64 - 3*GAP)//4)   # four columns, edge to edge
CONF = os.path.join(GLib.get_user_config_dir(), 'glassbar')

class Widget(Glass):
    """One glass card that lives under all windows. Drag to move, right-click for the menu."""
    radius = 22; H = 168; focus = False
    def __init__(self, desk):
        super().__init__(Gdk.WindowTypeHint.NORMAL); self.desk = desk; self.set_skip_taskbar_hint(True); self.set_skip_pager_hint(True);   # not UTILITY: xfwm4 lifts those with every popup
        self.set_title('glassbar widget'); self.set_keep_above(False); self.set_keep_below(True); self.set_accept_focus(self.focus); self.set_focus_on_map(False)
        self.set_size_request(W, self.H); self.dragged = 0; self.pos = None
        body = pad(self.make(), 16, 18, 16, 18); self.add(body); body.show_all()
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK); self.connect('button-press-event', self.press); self.connect('configure-event', self.moved); self.connect('delete-event', lambda *_: True)
    def press(self, _, e):
        if e.button == 3: self.desk.menu(e, self); return True
        if e.button == 1: self.dragged = time.time(); self.begin_move_drag(1, int(e.x_root), int(e.y_root), e.time); return True
    def moved(self, _, e):
        if (e.x, e.y) == self.pos: return False
        self.pos = (e.x, e.y)
        if self.dragged:
            if getattr(self, 'wait', 0): GLib.source_remove(self.wait)
            self.wait = GLib.timeout_add(350, self.settle)
        return False
    def settle(self):   # snap to a 16 px grid and remember
        self.wait = 0
        if Gdk.get_default_root_window().get_device_position(Gdk.Display.get_default().get_default_seat().get_pointer())[3] & Gdk.ModifierType.BUTTON1_MASK: self.wait = GLib.timeout_add(200, self.settle); return False
        self.dragged = 0; x, y = (round(v/16)*16 for v in self.pos); self.move(x, y); cfg['widgets']['at'][self.key] = [x, y]; save_cfg(); self.frost(x, y); return False
    def frost(self, x, y):
        """Blurred wallpaper behind the glass."""
        self.back = self.desk.wall; self.spot_at = (x, y)
        self.queue_draw()
    def start(self): pass
    def tick(self): pass

class Clock(Widget):
    key, name = 'clock', 'Clock'
    def make(self):
        self.t, self.ap, self.d, self.g = label('', 'wclock', ell=False), label('', 'dim', ell=False), label('', 'wday'), label('', 'dim'); self.ap.set_valign(Gtk.Align.END); self.ap.set_margin_bottom(14)
        b = box(True, 0, box(False, 6, self.t, self.ap), self.d, self.g); b.set_valign(Gtk.Align.CENTER); return b
    def tick(self):
        n = datetime.datetime.now(); t = n.strftime('%-I:%M')
        if t == self.t.get_text(): return
        self.t.set_text(t); self.ap.set_text('am' if n.hour < 12 else 'pm'); self.d.set_text(n.strftime('%A, %-d %B')); last = datetime.date(n.year, 12, 31); left = (last - n.date()).days
        self.g.set_text(f'Week {n.isocalendar()[1]}  ·  ' + (f'{left} days left in {n.year}' if left > 1 else 'Last day of the year' if not left else f'1 day left in {n.year}'))

class Weather(Widget):
    """Open-Meteo, no account. Only the city typed here is ever sent."""
    key, name = 'weather', 'Weather'; focus = True
    CODES = ((0, 'Clear', 'weather-clear'), (2, 'Partly cloudy', 'weather-few-clouds'), (3, 'Cloudy', 'weather-overcast'), (48, 'Fog', 'weather-fog'), (57, 'Drizzle', 'weather-showers-scattered'), (67, 'Rain', 'weather-showers'), (77, 'Snow', 'weather-snow'), (82, 'Showers', 'weather-showers'), (86, 'Snow showers', 'weather-snow'), (99, 'Thunderstorm', 'weather-storm'))
    def code(self, c, night=False): _, t, i = next(x for x in self.CODES if c <= x[0]); return t, i + ('-night' if night and i in ('weather-clear', 'weather-few-clouds') else '')
    def make(self):
        self.stack = Gtk.Stack(); self.temp, self.desc, self.city = label('', 'wtemp', ell=False), label('', 'h'), label('', 'dim', 'small'); self.ic = sym('weather-clear', 44); self.days = box(False, 0); self.days.set_homogeneous(True)
        side = box(True, 1, self.desc, btn(self.city, self.ask, 'bare', tip='Change city')); side.set_valign(Gtk.Align.CENTER); top = box(False, 14); top.pack_start(self.temp, False, False, 0); top.pack_start(side, True, True, 0); top.pack_start(self.ic, False, False, 0)
        a = box(True, 8); a.pack_start(top, True, True, 0); a.pack_start(self.days, False, False, 0); self.stack.add_named(a, 'now')
        self.entry = Gtk.Entry(placeholder_text='Your city'); cls(self.entry, 'field'); self.entry.connect('activate', lambda *_: self.find(self.entry.get_text().strip())); self.entry.connect('key-press-event', lambda _, e: e.keyval == Gdk.KEY_Escape and bool(cfg['weather']) and (self.stack.set_visible_child_name('now') or True)); self.msg = label('Type a city and press Enter', 'dim', 'small')
        q = box(True, 8, label('Weather', 'h'), self.entry, self.msg); q.set_valign(Gtk.Align.CENTER); self.stack.add_named(q, 'ask'); return self.stack
    def ask(self): self.entry.set_text(''); self.msg.set_text('Type a city and press Enter'); self.stack.set_visible_child_name('ask'); self.present_with_time(Gtk.get_current_event_time()); self.entry.grab_focus()
    def get(self, url, **q):
        with urllib.request.urlopen(url + '?' + urllib.parse.urlencode(q), timeout=10) as r: return json.load(r)
    def find(self, name):
        if not name: return
        self.msg.set_text('Looking…')
        def work():
            try: return (self.get('https://geocoding-api.open-meteo.com/v1/search', name=name, count=1).get('results') or [None])[0]
            except (OSError, ValueError): return 'offline'
        def done(r):
            if not r or r == 'offline': self.msg.set_text('No connection, try again' if r else 'City not found'); return
            cfg['weather'] = dict(city=r['name'], lat=r['latitude'], lon=r['longitude']); save_cfg(); self.load()
        bg(work, done)
    def start(self):
        self.stack.set_visible_child_name('now' if cfg['weather'] else 'ask'); self.load(); GLib.timeout_add_seconds(1800, lambda: self.load() or True)
    def load(self):
        w = cfg['weather']
        if not w: return
        def work():
            try: return self.get('https://api.open-meteo.com/v1/forecast', latitude=round(w['lat'], 2), longitude=round(w['lon'], 2), current='temperature_2m,weather_code,is_day', daily='weather_code,temperature_2m_max,temperature_2m_min', timezone='auto', forecast_days=5)
            except (OSError, ValueError): return None
        def done(r):
            self.city.set_text(w['city'])
            if not r:
                if not self.temp.get_text(): self.temp.set_text('–'); self.desc.set_text('Offline')
                GLib.timeout_add_seconds(60, lambda: self.load() and False); return
            c = r['current']; t, i = self.code(c['weather_code'], not c['is_day']); self.temp.set_text(f"{round(c['temperature_2m'])}°"); self.desc.set_text(t); self.ic.set_from_icon_name(i + '-symbolic', Gtk.IconSize.DIALOG); d = r['daily']
            for x in self.days.get_children(): x.destroy()
            for n in range(1, 5):
                b = box(False, 6, sym(self.code(d['weather_code'][n])[1], 16), box(True, 0, label(datetime.date.fromisoformat(d['time'][n]).strftime('%a'), 'dim', 'small', ell=False), label(f"{round(d['temperature_2m_max'][n])}° {round(d['temperature_2m_min'][n])}°", 'small', ell=False))); self.days.pack_start(b, True, True, 0)
            self.days.show_all(); self.stack.set_visible_child_name('now')
        bg(work, done)

class System(Widget):
    key, name = 'system', 'System'; H = 168
    def make(self):
        self.v = {}; r = box(False, 0); r.set_homogeneous(True); self.last = None
        for k in ('CPU', 'Memory', 'Disk', 'Heat'):
            a = Gtk.DrawingArea(); a.set_size_request(62, 62); self.v[k] = [0, '', a]; a.connect('draw', self.ring, k); a.set_halign(Gtk.Align.CENTER); r.pack_start(box(True, 8, a, label(k, 'dim', 'small', x=.5)), True, True, 0)
        r.set_valign(Gtk.Align.CENTER); self.zone = None
        for h in sorted(os.listdir('/sys/class/hwmon')) if os.path.isdir('/sys/class/hwmon') else []:
            p = '/sys/class/hwmon/' + h
            try:
                if open(p + '/name').read().strip() in ('coretemp', 'k10temp') and os.path.exists(p + '/temp1_input'): self.zone = p + '/temp1_input'
            except OSError: pass
        b = btn(r, lambda: spawn('xfce4-taskmanager'), 'bare', tip='Open task manager'); return b
    def ring(self, a, cr, k):
        f, t, _ = self.v[k]; cr.set_line_width(5); cr.set_line_cap(cairo.LINE_CAP_ROUND); cr.arc(31, 31, 27, 0, 2*math.pi); cr.set_source_rgba(1, 1, 1, .12); cr.stroke()
        if f > .005: cr.arc(31, 31, 27, -math.pi/2, -math.pi/2 + 2*math.pi*min(1, f)); cr.set_source_rgb(*((1, .42, .42) if f > .9 else ACC)); cr.stroke()
        cr.select_font_face('Open Sans', 0, 1); cr.set_font_size(13); e = cr.text_extents(t); cr.move_to(31 - e.width/2 - e.x_bearing, 31 + 5); cr.set_source_rgb(.95, .95, .95); cr.show_text(t); return False
    def put(self, k, f, t):
        v = self.v[k]
        if v[1] != t: v[0], v[1] = f, t; v[2].queue_draw()
    def tick(self):
        with open('/proc/stat') as f: n = [int(x) for x in f.readline().split()[1:9]]
        idle, tot = n[3] + n[4], sum(n)
        if self.last and tot > self.last[1]: u = 1 - (idle - self.last[0])/(tot - self.last[1]); self.put('CPU', u, f'{round(u*100)}%')
        self.last = (idle, tot)
        with open('/proc/meminfo') as f: m = {l.split(':')[0]: int(l.split()[1]) for l in f}
        u = 1 - m['MemAvailable']/m['MemTotal']; self.put('Memory', u, f'{round(u*100)}%'); s = os.statvfs('/'); u = 1 - s.f_bavail/s.f_blocks; self.put('Disk', u, f'{round(u*100)}%')
        try: c = int(open(self.zone).read())/1000; self.put('Heat', c/100, f'{round(c)}°')
        except (OSError, TypeError, ValueError): self.put('Heat', 0, '–')

class Music(Widget):
    key, name = 'music', 'Music'; H = 168
    def make(self):
        self.art = Gtk.DrawingArea(); self.art.set_size_request(104, 104); self.art.connect('draw', self.cover); self.art.set_valign(Gtk.Align.CENTER); self.pic = None; self.url = 0; self.m = None
        self.a, self.t, self.b = label('', 'dim', 'small', chars=1), label('', 'wday', chars=1), label('', 'dim', chars=1); self.p = sym('media-playback-start', 18); self.bar = Gtk.ProgressBar()
        self.ctl = box(False, 6, btn(sym('media-skip-backward'), lambda: self.do('Previous')), btn(self.p, lambda: self.do('PlayPause')), btn(sym('media-skip-forward'), lambda: self.do('Next')))
        s = box(True, 2, self.a, self.t, self.b, self.ctl, self.bar); s.set_valign(Gtk.Align.CENTER); r = box(False, 16); r.pack_start(self.art, False, False, 0); r.pack_start(s, True, True, 0); return r
    def cover(self, _, cr):
        cr.new_sub_path()
        for x, y, a in ((92, 12, -90), (92, 92, 0), (12, 92, 90), (12, 12, 180)): cr.arc(x, y, 12, math.radians(a), math.radians(a + 90))
        cr.close_path(); cr.set_source_rgba(1, 1, 1, .08); cr.fill_preserve(); cr.clip(); q = self.pic or self.note
        if q: Gdk.cairo_set_source_pixbuf(cr, q, (104 - q.get_width())/2, (104 - q.get_height())/2); cr.paint_with_alpha(1 if self.pic else .6)
        return False
    def start(self):
        i = Gtk.IconTheme.get_default().lookup_icon('folder-music-symbolic', 36, Gtk.IconLookupFlags.FORCE_SIZE) or Gtk.IconTheme.get_default().lookup_icon('audio-x-generic-symbolic', 36, Gtk.IconLookupFlags.FORCE_SIZE); self.note = i.load_symbolic(Gdk.RGBA(1, 1, 1, 1))[0] if i else None
        c = Gio.bus_get_sync(Gio.BusType.SESSION); again = lambda *_: self.soon()   # players announce changes, nothing polls
        c.signal_subscribe(None, 'org.freedesktop.DBus.Properties', 'PropertiesChanged', '/org/mpris/MediaPlayer2', None, 0, again); c.signal_subscribe('org.freedesktop.DBus', 'org.freedesktop.DBus', 'NameOwnerChanged', None, 'org.mpris.MediaPlayer2', Gio.DBusSignalFlags.MATCH_ARG0_NAMESPACE, again); self.soon()
    def soon(self):
        if not getattr(self, 'due', 0): self.due = GLib.timeout_add(150, self.read)
    def read(self): self.due = 0; bg(self.desk.shell.quick.read_media, self.show_it); return False
    def show_it(self, m):
        self.m = m; self.at = time.monotonic(); self.ctl.set_sensitive(bool(m)); self.bar.set_opacity(1 if m and m['len'] else 0)
        self.a.set_text(m['app'] if m else 'Music'); self.t.set_text(m['title'] if m else 'Nothing playing'); self.b.set_text(m['by'] if m else 'Play something and it shows here'); self.p.set_from_icon_name(f"media-playback-{'pause' if m and m['on'] else 'start'}-symbolic", Gtk.IconSize.MENU)
        u = m and m['art']
        if u != self.url:
            self.url = u
            def got(p):
                if u == self.url: self.pic = p; self.art.queue_draw()
            bg(lambda: self.load(u), got)
        self.tick()
    def load(self, u):
        try:
            if not u or not u.startswith(('file://', 'https://')): return None
            with urllib.request.urlopen(u, timeout=6) as r: d = r.read(8 << 20)
            l = GdkPixbuf.PixbufLoader(); l.write(d); l.close(); p = l.get_pixbuf(); k = 104/min(p.get_width(), p.get_height()); return p.scale_simple(max(104, round(p.get_width()*k)), max(104, round(p.get_height()*k)), GdkPixbuf.InterpType.BILINEAR)
        except (OSError, ValueError, GLib.Error): return None
    def tick(self):
        m = self.m
        if m and m['len']: self.bar.set_fraction(min(1, (m['pos'] + (time.monotonic() - self.at)*1e6*m['on'])/m['len']))
    def do(self, what):
        if not self.m: return
        q = self.desk.shell.quick; q.mp = self.m; bg(lambda: q.try_call(what), lambda _: self.soon())

class Month(Widget):
    key, name = 'calendar', 'Calendar'; H = 300
    def make(self): self.day = None; self.title = label('', 'wday'); self.g = Gtk.Grid(column_homogeneous=True, row_homogeneous=True); b = box(True, 10); b.pack_start(self.title, False, False, 0); b.pack_start(self.g, True, True, 0); return b
    def tick(self):
        t = datetime.date.today()
        if t == self.day: return
        self.day = t; self.title.set_text(t.strftime('%B %Y'))
        for c in self.g.get_children(): c.destroy()
        for i in range(7): self.g.attach(label(calendar.day_abbr[i][:2], 'dim', 'small', x=.5), i, 0, 1, 1)
        for r, wk in enumerate(calendar.Calendar().monthdatescalendar(t.year, t.month)):
            for i, d in enumerate(wk):
                b = cls(box(False), 'day'); b.set_size_request(30, 30); b.set_halign(Gtk.Align.CENTER); b.set_valign(Gtk.Align.CENTER); b.pack_start(label(str(d.day), x=.5, ell=False), True, True, 0); d.month != t.month and cls(b, 'off'); d == t and cls(b, 'today'); self.g.attach(b, i, r + 1, 1, 1)
        self.g.show_all()

class Tasks(Widget):
    key, name = 'tasks', 'To-do'; H = 300; focus = True; FILE = CONF + '/tasks.json'
    def make(self):
        try: self.items = json.load(open(self.FILE))
        except (OSError, ValueError): self.items = []
        self.count = label('', 'dim', 'small', x=1, ell=False); self.clear = btn(label('Clear done', 'small', ell=False), self.sweep, 'bare'); top = box(False, 8); top.pack_start(label('To-do', 'wday'), True, True, 0); top.pack_start(self.clear, False, False, 0); top.pack_start(self.count, False, False, 0)
        self.list = box(True, 0); sc = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER); sc.add(self.list); self.entry = Gtk.Entry(placeholder_text='Add a task'); cls(self.entry, 'field'); self.entry.connect('activate', self.new)
        b = box(True, 8); b.pack_start(top, False, False, 0); b.pack_start(sc, True, True, 0); b.pack_start(self.entry, False, False, 0); return b
    def start(self): self.fill()
    def save(self):
        os.makedirs(CONF, exist_ok=True)
        with open(self.FILE + '.tmp', 'w') as f: json.dump(self.items, f, indent=1, ensure_ascii=False)
        os.replace(self.FILE + '.tmp', self.FILE); self.fill()
    def new(self, _):
        t = self.entry.get_text().strip()
        if t: self.items.append(dict(text=t, done=False)); self.entry.set_text(''); self.save()
    def flip(self, i): i['done'] = not i['done']; self.save()
    def sweep(self): self.items = [i for i in self.items if not i['done']]; self.save()
    def fill(self):
        for c in self.list.get_children(): c.destroy()
        for i in sorted(self.items, key=lambda i: i['done']):
            dot = Gtk.DrawingArea(); dot.set_size_request(18, 18); dot.set_valign(Gtk.Align.CENTER); dot.connect('draw', self.dot, i['done']); l = label(i['text'], *(('dim',) if i['done'] else ()), chars=1); l.set_tooltip_text(i['text'])
            if i['done']: l.set_markup(f"<s>{GLib.markup_escape_text(i['text'])}</s>")
            r = box(False, 11); r.pack_start(dot, False, False, 0); r.pack_start(l, True, True, 0); self.list.pack_start(btn(r, lambda i=i: self.flip(i)), False, False, 0)
        if not self.items: self.list.pack_start(pad(label('Nothing to do. Add one below.', 'dim'), 6, 0, 0, 2), False, False, 0)
        n = sum(not i['done'] for i in self.items); self.count.set_text(f'{n} left' if self.items else ''); self.list.show_all(); self.clear.set_no_show_all(True); self.clear.set_visible(n < len(self.items))
    def dot(self, _, cr, done):
        cr.arc(9, 9, 7.5, 0, 2*math.pi); cr.set_line_width(1.5)
        if done: cr.set_source_rgb(*ACC); cr.fill(); cr.move_to(5.6, 9.2); cr.line_to(8, 11.6); cr.line_to(12.4, 6.8); cr.set_source_rgb(.1, .07, .11); cr.stroke()
        else: cr.set_source_rgba(1, 1, 1, .45); cr.stroke()
        return False

class Desk:
    ALL = (Clock, Weather, System, Music, Month, Tasks)
    def __init__(self, shell):
        self.shell = shell; c = cfg['widgets'] = {'on': [w.key for w in self.ALL], 'at': {}, **cfg.get('widgets', {})}; self.live = {}; self.wall = None; self.paper()
        for w in self.ALL:
            if w.key in c['on']: self.add(w)
        GLib.timeout_add(2000, self.tick)
    def paper(self):
        out = sh('xfconf-query', '-c', 'xfce4-desktop', '-lv'); on = [l.split()[0] for l in sorted(sh('xrandr', '--current').splitlines(), key=lambda l: ' primary ' not in l) if ' connected ' in l]; ws = {l.split()[0]: l.split(None, 1)[1].strip() for l in out.splitlines() if 'workspace0/last-image' in l and len(l.split()) > 1}
        p = next((ws[k] for m in on for k in ws if f'/monitor{m}/' in k), HERE + '/wallpaper.png')   # what xfdesktop shows on the main screen
        try: im = Image.open(p).convert('RGB')
        except OSError: return
        X, Y, SW, SH = screen_size()
        if im.size != (SW, SH):   # xfdesktop "zoomed"
            k = max(SW/im.width, SH/im.height); im = im.resize((round(im.width*k), round(im.height*k))); l, t = (im.width - SW)//2, (im.height - SH)//2; im = im.crop((l, t, l + SW, t + SH))
        self.wall = Scene(im, X, Y)
    def home(self, w):
        """Four across the top, calendar under the first, to-do under the last."""
        X, Y, SW, SH = screen_size(); col, row = {'clock': (0, 0), 'weather': (1, 0), 'system': (2, 0), 'music': (3, 0), 'calendar': (0, 1), 'tasks': (3, 1)}[w.key]
        return X + 32 + col*(W + GAP), Y + 32 + row*(168 + GAP)
    def add(self, c):
        w = self.live[c.key] = c(self); self.shell.add_window(w); x, y = cfg['widgets']['at'].get(c.key) or self.home(w); X, Y, SW, SH = screen_size(); x, y = max(X, min(x, X + SW - W)), max(Y, min(y, Y + SH - w.H))
        w.frost(x, y); w.move(x, y); w.show(); w.move(x, y); w.start(); w.tick()
    def drop(self, k): w = self.live.pop(k); w.hide(); w.destroy()
    def flip(self, c):
        if c.key in self.live: self.drop(c.key)
        else: self.add(c)
        cfg['widgets']['on'] = [w.key for w in self.ALL if w.key in self.live]; save_cfg()
    def reset(self):
        cfg['widgets']['at'] = {}; save_cfg()
        for w in self.live.values(): x, y = self.home(w); w.frost(x, y); w.move(x, y)
    def tick(self):
        a = self.shell.scr.get_active_window()
        if not (a and not a.is_minimized() and (a.is_maximized() or a.is_fullscreen())):   # nothing to see, nothing to do
            for w in self.live.values(): w.tick()
        return True
    def menu(self, e, at):
        m = Gtk.Menu()
        for c in self.ALL: i = Gtk.CheckMenuItem(label=c.name, active=c.key in self.live); i.connect('toggled', lambda _, c=c: GLib.idle_add(lambda: self.flip(c) and False)); m.append(i)
        m.append(Gtk.SeparatorMenuItem()); i = Gtk.MenuItem(label='Reset layout'); i.connect('activate', lambda *_: self.reset()); m.append(i); i = Gtk.MenuItem(label='Settings'); i.connect('activate', lambda *_: self.shell.open_settings()); m.append(i)
        self.shell.menu = True; self.open = m
        def done(*_): self.shell.menu = False; self.shell.later_update(400)
        m.connect('deactivate', done); m.attach_to_widget(self.shell.left); m.show_all(); m.popup_at_pointer(e)
