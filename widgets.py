"""Desktop widgets for glassbar: clock, weather, system, music, calendar, tasks. Loaded by glassbar.py."""
import calendar, colorsys, datetime, io, json, math, os, time, urllib.parse, urllib.request
import gi
gi.require_version('PangoCairo', '1.0'); gi.require_version('Wnck', '3.0')
from gi.repository import Gtk, Gdk, GdkPixbuf, Gio, GLib, Pango, PangoCairo, Wnck
import cairo, numpy as np
from PIL import Image, ImageFilter
from __main__ import Glass, Popup, cfg, save_cfg, Scene, cls, label, box, sym, btn, pad, bg, sh, spawn, screen_size, rounded, app_img, launch, GLib, HERE, day_dot
import agenda, desk, lyrics

ACC = tuple(int(cfg['accent'][i:i+2], 16)/255 for i in (1, 3, 5)); GAP = 16; SIDE = 32; W = int(max(270, min(420, screen_size()[2]*.22)))   # one card. A column of them left and right, the clock between
CONF = os.path.join(GLib.get_user_config_dir(), 'glassbar')

class Widget(Glass):
    """One glass card that lives under all windows. Drag to move, right-click for the menu."""
    radius = 22; H = 168; focus = False; wide = property(lambda self: W)
    def __init__(self, desk):
        super().__init__(Gdk.WindowTypeHint.NORMAL); self.desk = desk; self.set_skip_taskbar_hint(True); self.set_skip_pager_hint(True);   # not UTILITY: xfwm4 lifts those with every popup
        self.set_title('glassbar widget'); cls(self, 'paper'); self.set_keep_above(False); self.set_keep_below(True); self.set_accept_focus(self.focus); self.set_focus_on_map(False)
        self.set_size_request(self.wide, self.H); self.dragged = 0; self.pos = None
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
    """The centre piece: no card, just the time on the picture, like on the login screen."""
    key, name = 'clock', 'Clock'; H = 336; wide = property(lambda self: min(860, screen_size()[2] - 2*(SIDE + W + GAP)))
    def make(self): self.now = self.soon = None; self.face = Gtk.DrawingArea(); self.face.set_size_request(self.wide - 36, self.H - 32); self.face.connect('draw', self.show_time); return self.face
    def paint(self, w, cr): cr.set_operator(cairo.OPERATOR_SOURCE); cr.set_source_rgba(0, 0, 0, 0); cr.paint(); cr.set_operator(cairo.OPERATOR_OVER); return False
    def tick(self):
        n = datetime.datetime.now(); t = getattr(self.desk.shell, 'table', None); self.soon = t and t.line(n); k = (n.date(), n.hour, n.minute, self.soon)
        if k != self.now: self.now = k; self.face.queue_draw()
    def show_time(self, a, cr):
        w, h = a.get_allocated_width(), a.get_allocated_height(); n = datetime.datetime.now(); last = datetime.date(n.year, 12, 31); left = (last - n.date()).days; big = min(176, int(w*.27))
        rows = [(n.strftime('%-I:%M'), 'Open Sans Light', big, 1), (n.strftime('%A, %-d %B'), 'Open Sans SemiBold', max(19, big//7), .96), (self.soon or f'Week {n.isocalendar()[1]}  ·  ' + (f'{left} days left in {n.year}' if left > 1 else 'Last day of the year' if not left else f'1 day left in {n.year}'), 'Open Sans', max(14, big//11), .95)]
        lay = []
        for t, font, px, v in rows:
            l = self.face.create_pango_layout(t); f = Pango.FontDescription(font); f.set_absolute_size(px*Pango.SCALE); l.set_font_description(f); ink, box_ = l.get_pixel_extents(); lay.append((l, ink, v))
        gaps = (0, big*.16, big*.09); y = (h - sum(i.height for _, i, _ in lay) - sum(gaps))/2; glow = cairo.ImageSurface(cairo.FORMAT_A8, w, h); g = cairo.Context(glow); spots = []
        for (l, ink, v), gap in zip(lay, gaps): y += gap; spots.append((l, (w - ink.width)/2 - ink.x, y - ink.y, v)); y += ink.height
        for l, x, yy, _ in spots: g.move_to(x, yy + 2); PangoCairo.show_layout(g, l)
        glow.flush(); s = glow.get_stride(); im = Image.frombytes('L', (s, h), bytes(glow.get_data()))   # a soft shadow keeps it readable on snow and sky
        for rad, v in ((22, .75), (4, .7)):
            q = bytearray(im.filter(ImageFilter.GaussianBlur(rad)).tobytes()); m = cairo.ImageSurface.create_for_data(q, cairo.FORMAT_A8, w, h, s); cr.set_source_rgba(0, 0, 0, v); cr.mask_surface(m, 0, 0)
        for l, x, yy, v in spots: cr.move_to(x, yy); cr.set_source_rgba(1, 1, 1, v); PangoCairo.show_layout(cr, l)
        return False

def sky(cr, s, kind, night=False):
    """A small weather picture, s pixels wide. kind: clear, some, cloud, fog, rain, snow, storm."""
    cr.save(); cr.scale(s/48, s/48); cr.set_line_cap(cairo.LINE_CAP_ROUND)
    def orb(x, y, rad):
        if night:   # a moon: a disc with a bite out of it
            cr.push_group(); cr.arc(x, y, rad, 0, 7); cr.set_source_rgb(.93, .94, 1); cr.fill(); cr.set_operator(cairo.OPERATOR_CLEAR); cr.arc(x + rad*.55, y - rad*.35, rad*.86, 0, 7); cr.fill(); cr.set_operator(cairo.OPERATOR_OVER); cr.pop_group_to_source(); cr.paint(); return
        g = cairo.RadialGradient(x - rad*.3, y - rad*.4, 0, x, y, rad); g.add_color_stop_rgb(0, 1, .90, .45); g.add_color_stop_rgb(1, 1, .73, .16); cr.arc(x, y, rad, 0, 7); cr.set_source(g); cr.fill(); cr.set_source_rgb(1, .80, .28); cr.set_line_width(2.6)
        for i in range(8): a = i*math.pi/4 + math.pi/8; cr.move_to(x + math.cos(a)*(rad + 4), y + math.sin(a)*(rad + 4)); cr.line_to(x + math.cos(a)*(rad + 7.5), y + math.sin(a)*(rad + 7.5)); cr.stroke()
    def cloud(dy=0, v=1):
        g = cairo.LinearGradient(0, 12 + dy, 0, 38 + dy); g.add_color_stop_rgb(0, v, v, v); g.add_color_stop_rgb(1, v*.80, v*.85, v*.92); cr.new_path()
        for x, y, q in ((15, 29, 8), (24, 22, 10.5), (34, 28, 8.5)): cr.arc(x, y + dy, q, 0, 7); cr.close_path(); cr.new_sub_path()
        cr.rectangle(15, 25 + dy, 19, 11.7); cr.set_source(g); cr.fill()
    if kind == 'clear': orb(24, 24, 15 if night else 11)
    elif kind == 'some': orb(32, 16, 11 if night else 8.5); cloud(4)
    elif kind == 'cloud': cloud(0)
    elif kind == 'fog':
        cloud(-7, .95); cr.set_source_rgba(1, 1, 1, .75); cr.set_line_width(2.8)
        for y, a, b in ((36, 9, 39), (42, 14, 34)): cr.move_to(a, y); cr.line_to(b, y); cr.stroke()
    else:
        cloud(-6, .92)
        if kind == 'rain':
            cr.set_source_rgb(.42, .75, 1); cr.set_line_width(2.8)
            for x, y in ((16, 35), (24.5, 38), (33, 35)): cr.move_to(x + 1.5, y); cr.line_to(x - 1, y + 6); cr.stroke()
        elif kind == 'snow':
            cr.set_source_rgb(1, 1, 1)
            for x, y in ((15, 37), (24, 41), (33, 37)): cr.arc(x, y, 2.3, 0, 7); cr.fill()
        else: cr.set_source_rgb(1, .82, .25); cr.move_to(26, 29); cr.line_to(18, 39); cr.line_to(23.5, 39); cr.line_to(21, 47); cr.line_to(30.5, 36); cr.line_to(25, 36); cr.close_path(); cr.fill()
    cr.restore()

class Weather(Widget):
    """Open-Meteo, no account. Only the city chosen here is ever sent. A click on the lower row changes between hours and days."""
    key, name = 'weather', 'Weather'; focus = True
    CODES = ((0, 'Clear', 'clear'), (1, 'Mostly clear', 'some'), (2, 'Partly cloudy', 'some'), (3, 'Cloudy', 'cloud'), (48, 'Fog', 'fog'), (57, 'Drizzle', 'rain'), (67, 'Rain', 'rain'), (77, 'Snow', 'snow'), (82, 'Showers', 'rain'), (86, 'Snow showers', 'snow'), (99, 'Thunderstorm', 'storm'))
    def code(self, c): return next(x[1:] for x in self.CODES if c <= x[0])
    def pic(self, size, kind, night=False):
        a = Gtk.DrawingArea(); a.set_size_request(size, size); a.set_halign(Gtk.Align.CENTER); a.set_valign(Gtk.Align.CENTER); a.what = (kind, night); a.connect('draw', lambda a, cr: sky(cr, size, *a.what) or False); return a
    def make(self):
        self.r = None; self.by_day = False; self.stack = Gtk.Stack(); self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.temp, self.desc, self.city = label('', 'wtemp', ell=False), label('', 'dim', 'small', chars=1), label('', 'wday', chars=1); self.ic = self.pic(54, 'some'); self.row = box(False, 0); self.row.set_homogeneous(True)
        name = btn(self.city, self.ask, 'bare', tip='Change city'); side = box(True, 1, name, self.desc); side.set_valign(Gtk.Align.CENTER); top = box(False, 14); top.pack_start(self.temp, False, False, 0); top.pack_start(side, True, True, 0); top.pack_start(self.ic, False, False, 0)
        a = box(True, 6); a.pack_start(top, True, True, 0); a.pack_start(btn(self.row, self.turn, 'bare', tip='Hours or days'), False, False, 0); self.stack.add_named(a, 'now')
        self.entry = Gtk.Entry(placeholder_text='Search a city'); self.entry.connect('activate', lambda *_: self.find(self.entry.get_text().strip())); self.entry.connect('changed', lambda *_: self.listed([])); self.entry.connect('key-press-event', lambda _, e: e.keyval == Gdk.KEY_Escape and bool(cfg['weather']) and (self.stack.set_visible_child_name('now') or True))
        f = cls(box(False, 8, sym('edit-find', 15)), 'field', 'slim'); f.pack_start(self.entry, True, True, 0); self.msg = label('', 'dim', 'small'); zone = GLib.TimeZone.new_local().get_identifier() or ''; self.zone = zone if '/' in zone else ''; near = self.zone.split('/')[-1].replace('_', ' ')
        head = box(False, 12, self.pic(40, 'some')); head.pack_start(box(True, 0, label('Weather', 'wday'), self.msg), True, True, 0)
        if near and not zone.startswith('Etc/'): b = btn(label('Use ' + near, 'small', ell=False), lambda: self.find(near, True), 'pill', tip='The city of your time zone'); b.set_valign(Gtk.Align.CENTER); head.pack_start(b, False, False, 0)
        self.head = head; self.found = box(True, 2); q = box(True, 10, head, f, self.found); q.set_valign(Gtk.Align.CENTER); self.stack.add_named(q, 'ask'); self.say(); return self.stack
    def say(self, t='Which city?'): self.msg.set_text(t)
    def ask(self): self.entry.set_text(''); self.say(); self.stack.set_visible_child_name('ask'); self.present_with_time(Gtk.get_current_event_time()); self.entry.grab_focus()
    def get(self, url, **q):
        with urllib.request.urlopen(url + '?' + urllib.parse.urlencode(q), timeout=10) as r: return json.load(r)
    def find(self, name, here=False):
        if not name: return
        self.say('Looking…')
        def work():
            try: return self.get('https://geocoding-api.open-meteo.com/v1/search', name=name, count=6).get('results') or []
            except (OSError, ValueError): return None
        def done(l):
            if not l: self.listed([]); return self.say('City not found' if l == [] else 'No connection, try again')
            if here: l = [c for c in l if c.get('timezone') == self.zone][:1] or l[:1]
            seen = {}; [seen.setdefault((c['name'], c.get('admin1'), c.get('country')), c) for c in l]; l = list(seen.values())[:3]
            self.pick(l[0]) if len(l) == 1 else self.listed(l)
        bg(work, done)
    def listed(self, l):
        """Several places share a name: let them choose."""
        for c in self.found.get_children(): c.destroy()
        for c in l:
            w = box(False, 8); w.pack_start(label(c['name'], ell=False), False, False, 0); w.pack_start(label(', '.join(dict.fromkeys(x for x in (c.get('admin1'), c.get('country')) if x)), 'dim', 'small', chars=1), True, True, 0); self.found.pack_start(btn(w, lambda c=c: self.pick(c), 'place'), False, False, 0)
        self.found.show_all(); self.head.set_visible(not l)
    def pick(self, c): cfg['weather'] = dict(city=c['name'], lat=c['latitude'], lon=c['longitude']); save_cfg(); self.r = None; self.listed([]); self.load()
    def start(self):
        self.found.hide(); self.stack.set_visible_child_name('now' if cfg['weather'] else 'ask'); self.load(); GLib.timeout_add_seconds(1800, lambda: self.load() or True)
    def turn(self): self.by_day = not self.by_day; self.fill()
    def load(self):
        w = cfg['weather']
        if not w: return
        def work():
            try: return self.get('https://api.open-meteo.com/v1/forecast', latitude=round(w['lat'], 2), longitude=round(w['lon'], 2), current='temperature_2m,weather_code,is_day', hourly='temperature_2m,weather_code,is_day', forecast_hours=8, daily='weather_code,temperature_2m_max,temperature_2m_min', timezone='auto', forecast_days=7)
            except (OSError, ValueError): return None
        def done(r):
            if w is not cfg['weather']: return   # they chose another city meanwhile
            self.city.set_text(w['city'])
            if r: self.r = r; self.fill()
            else:
                if not self.r: self.temp.set_text('–'); self.desc.set_text('Offline, trying again soon')
                GLib.timeout_add_seconds(60, lambda: self.load() and False)
            self.stack.set_visible_child_name('now')
        bg(work, done)
    def fill(self):
        r = self.r
        if not r: return
        c, h, d = r['current'], r['hourly'], r['daily']; g = lambda v: '–' if v is None else f'{round(v)}°'; t, k = self.code(c['weather_code']); self.temp.set_text(g(c['temperature_2m'])); self.ic.what = (k, not c['is_day']); self.ic.queue_draw()
        self.desc.set_text(f"{t}  ·  {g(d['temperature_2m_max'][0])} / {g(d['temperature_2m_min'][0])}"); self.desc.set_tooltip_text('Highest and lowest today')
        for x in self.row.get_children(): x.destroy()
        n = 6 if W > 340 else 4
        if self.by_day: cells = [(datetime.date.fromisoformat(d['time'][i]).strftime('%a'), d['weather_code'][i], False, f"{g(d['temperature_2m_max'][i])}") for i in range(1, n + 1)]
        else: cells = [((lambda n: f"{n % 12 or 12} {'pm' if n > 11 else 'am'}")(int(h['time'][i][11:13])), h['weather_code'][i], not h['is_day'][i], g(h['temperature_2m'][i])) for i in range(1, n + 1)]
        for a, k, dark, v in cells: self.row.pack_start(box(True, 3, label(a, 'dim', 'small', x=.5, ell=False), self.pic(24, self.code(k or 0)[1], dark), label(v, 'h', x=.5, ell=False)), True, True, 0)
        self.row.show_all()

class System(Widget):
    key, name = 'system', 'System'; H = 132
    def make(self):
        self.v = {}; r = box(False, 0); r.set_homogeneous(True); self.last = None
        for k in ('CPU', 'Memory', 'Disk', 'Heat'):
            a = Gtk.DrawingArea(); d = self.D = min(62, (W - 36)//4 - 10); a.set_size_request(d, d); self.v[k] = [0, '', a]; a.connect('draw', self.ring, k); a.set_halign(Gtk.Align.CENTER); r.pack_start(box(True, 8, a, label(k, 'dim', 'small', x=.5)), True, True, 0)
        r.set_valign(Gtk.Align.CENTER); self.zone = None
        for h in sorted(os.listdir('/sys/class/hwmon')) if os.path.isdir('/sys/class/hwmon') else []:
            p = '/sys/class/hwmon/' + h
            try:
                if open(p + '/name').read().strip() in ('coretemp', 'k10temp') and os.path.exists(p + '/temp1_input'): self.zone = p + '/temp1_input'
            except OSError: pass
        def show(b): s = self.desk.shell; s.toggle_from(s.heat if 'heat' in b.at else s.mem)
        b = btn(r, None, 'bare', tip='What uses the memory, and what makes it hot'); b.at = ''; b.connect('button-press-event', lambda b, e: setattr(b, 'at', ('heat', 'mem', 'mem', 'heat')[min(3, max(0, int(4*e.x/max(1, b.get_allocated_width()))))])); b.connect('clicked', show); return b
    def ring(self, a, cr, k):
        f, t, _ = self.v[k]; cr.scale(self.D/62, self.D/62); cr.set_line_width(5); cr.set_line_cap(cairo.LINE_CAP_ROUND); cr.arc(31, 31, 27, 0, 2*math.pi); cr.set_source_rgba(1, 1, 1, .20); cr.stroke()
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
    """Now playing: a big cover with everything under it, on smaller screens beside it. Title, time bar, plain controls in the middle. The colours of the cover wash over the card."""
    key, name = 'music', 'Music'; TALL = W >= 400 and screen_size()[3] >= 940; BIG = W > 340; H = 484 if TALL else 168; TILE = 332 if TALL else 136 if BIG else 62; ROUND = 14 if BIG else 10; GREEN = (.118, .843, .376)
    def make(self):
        self.spot = next((a for a in map(self.app, ('spotify', 'com.spotify.Client', 'spotify_spotify')) if a), None); self.waking = False
        self.m = self.front = self.wash = None; self.url = 0; self.acc = (1, 1, 1); self.over = False
        def mark(us): s = int(us/1e6); return f'{s//3600}:{s//60 % 60:02d}:{s % 60:02d}' if s >= 3600 else f'{s//60}:{s % 60:02d}'
        self.mark = mark; self.art = Gtk.DrawingArea(); self.art.set_size_request(self.TILE, self.TILE); self.art.connect('draw', self.cover); self.t, self.b = label('', 'wday', chars=1), label('', 'dim', chars=1); self.a = label('', 'dim', 'small', ell=False); self.a.set_valign(Gtk.Align.START)
        who = box(True, 2, self.t, self.b); who.set_valign(Gtk.Align.CENTER); top = box(False, 8 if self.BIG else 13); hit = Gtk.EventBox(visible_window=False); hit.add(self.art); hit.set_tooltip_text('Open the player'); hit.connect('button-press-event', lambda _, e: e.button == 1 and (self.open(), True)[1]); self.BIG or top.pack_start(hit, False, False, 0); top.pack_start(who, True, True, 0); top.pack_start(self.a, False, False, 0)
        self.badge = app_img(self.spot.get_icon(), 20) if self.spot else Gtk.Image(); self.badge.set_valign(Gtk.Align.START); self.badge.set_no_show_all(True); self.lbtn = btn(sym('format-justify-center', 15), self.sing, 'gone'); self.lbtn.set_valign(Gtk.Align.START); self.lbtn.set_no_show_all(True); self.lbtn.get_child().show(); top.pack_start(self.lbtn, False, False, 0); top.pack_start(self.badge, False, False, 0)
        self.now, self.end = label('0:00', 'small', 'dim', ell=False), label('', 'small', 'dim', x=1, ell=False); self.bar = Gtk.DrawingArea(); self.bar.set_size_request(-1, 16); self.bar.connect('draw', self.line); self.bar.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK); self.bar.connect('button-press-event', self.seek)
        for g in ('enter-notify-event', 'leave-notify-event'): self.bar.connect(g, lambda _, e: (setattr(self, 'over', e.type == Gdk.EventType.ENTER_NOTIFY), self.bar.queue_draw()) and False)
        self.len = box(False, 9, self.now); self.len.pack_start(self.bar, True, True, 0); self.len.pack_start(self.end, False, False, 0)
        self.sh, self.lp = self.mode('media-playlist-shuffle', 'Shuffle', self.shuffle), self.mode('media-playlist-repeat', 'Repeat', self.repeat)
        self.p = sym('media-playback-start', 26); self.ctl = box(False, 8 if self.BIG else 4, self.sh, btn(sym('media-seek-backward', 20), lambda: self.do('Previous'), 'mplay', tip='Previous'), btn(self.p, lambda: self.do('PlayPause'), 'mplay', tip='Play or pause'), btn(sym('media-seek-forward', 20), lambda: self.do('Next'), 'mplay', tip='Next'), self.lp); [c.set_valign(Gtk.Align.CENTER) for c in self.ctl.get_children()]; self.ctl.set_halign(Gtk.Align.CENTER)
        self.text = Gtk.DrawingArea(); self.text.connect('draw', self.sung); self.face = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=180); self.face.add_named(box(True, 0, pad(self.len, 9), pad(self.ctl, 2)), 'ctl'); self.face.add_named(self.text, 'text')
        self.lines = None; self.song = None; self.at_line = -1; self.slid = 1; self.clockwork = 0; self.under = False; self.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        for g in ('enter-notify-event', 'leave-notify-event'): self.connect(g, lambda _, e: e.detail != Gdk.NotifyType.INFERIOR and (setattr(self, 'under', e.type == Gdk.EventType.ENTER_NOTIFY), self.turn()) and False)
        s = box(True, 0, top, self.face); s.set_valign(Gtk.Align.CENTER)
        if self.TALL:
            at = Pango.AttrList(); at.insert(Pango.attr_scale_new(1.2)); at.insert(Pango.attr_weight_new(Pango.Weight.BOLD)); self.t.set_attributes(at); s.set_size_request(self.TILE, -1); s.set_halign(Gtk.Align.CENTER); hit.set_halign(Gtk.Align.CENTER); hit.set_size_request(-1, self.TILE); self.art.set_valign(Gtk.Align.CENTER)
            r = box(True, 0, hit); r.pack_start(s, True, True, 0); return r
        if not self.BIG: return s
        r = box(False, 15, hit); r.pack_start(s, True, True, 0); return r
    # ---- lyrics: three lines in place of the controls, which come back under the mouse
    def sing(self): cfg['lyrics'] = not cfg['lyrics']; save_cfg(); self.under = False; self.look_up()
    def look_up(self):
        m = self.m; ok = lyrics.fits(m); self.lbtn.set_visible(ok); c = self.lbtn.get_style_context(); (c.add_class if cfg['lyrics'] else c.remove_class)('good'); self.lbtn.get_child().set_opacity(1 if cfg['lyrics'] else .7); key = (m['title'], m['by'], round(m['len']/1e6)) if ok and cfg['lyrics'] else None
        if key != self.song:
            self.song = key; self.lines = None; self.at_line = -1
            if key:
                def got(l):
                    if key != self.song: return
                    if l is None: GLib.timeout_add_seconds(30, lambda: key == self.song and (setattr(self, 'song', None), self.look_up()) and False)
                    self.lines = l; self.turn()
                bg(lambda: lyrics.find(*key), got)
        self.turn()
    def turn(self):
        on = bool(cfg['lyrics'] and self.lines and self.m and not self.under); self.face.set_visible_child_name('text' if on else 'ctl'); self.lbtn.set_tooltip_text('Lyrics' if not cfg['lyrics'] else 'No lyrics for this song' if self.lines == [] else 'Lyrics are on')
        if on and self.m['on'] and not self.clockwork: self.clockwork = GLib.timeout_add(60, self.beat)
        if on: self.follow(True)
    def beat(self):
        if not (self.lines and self.m and self.m['on'] and self.face.get_visible_child_name() == 'text'): self.clockwork = 0; return False
        self.follow(); wait = 60
        if self.slid == 1:   # nothing moves until the next line
            n = self.lines[self.at_line + 1][0] - .25 - self.played()/1e6 if self.at_line + 1 < len(self.lines) else 1; wait = int(min(1, max(.04, n))*1000)
        self.clockwork = GLib.timeout_add(wait, self.beat); return False
    def follow(self, now=False):
        t = self.played()/1e6 + .25; i = sum(x[0] <= t for x in self.lines) - 1
        if i != self.at_line: self.slid = 1 if now or abs(i - self.at_line) > 1 else 0; self.at_line = i; self.text.queue_draw()
        elif self.slid < 1: self.slid = min(1, self.slid + .22); self.text.queue_draw()
    def sung(self, a, cr):
        if not self.lines: return False
        w, h = a.get_allocated_width(), a.get_allocated_height(); e = 1 - (1 - self.slid)**2; g = cairo.LinearGradient(0, 0, 0, h); [g.add_color_stop_rgba(p, 0, 0, 0, v) for p, v in ((0, 0), (.2, 1), (.8, 1), (1, 0))]; cr.push_group()
        f = Pango.FontDescription('Open Sans SemiBold'); f.set_absolute_size(13.5*Pango.SCALE); rows = []; y = 0; mid = {}   # long lines take two rows
        for n in range(self.at_line - 2, self.at_line + 4):
            if not 0 <= n < len(self.lines) and n != -1: continue
            l = a.create_pango_layout((self.lines[n][1] if n >= 0 else '') or '♪'); l.set_font_description(f); l.set_width(w*Pango.SCALE); l.set_height(-2); l.set_wrap(Pango.WrapMode.WORD_CHAR); l.set_ellipsize(Pango.EllipsizeMode.END); l.set_alignment(Pango.Alignment.CENTER); l.set_spacing(-2*Pango.SCALE); t = l.get_pixel_size()[1]; mid[n] = y + t/2; rows.append((n, l, y)); y += t + 6
        to = mid.get(self.at_line, 0); was = mid.get(self.at_line - 1, to - 25); off = h/2 - (was + (to - was)*e)
        for n, l, y in rows:
            near = max(0, 1 - abs(n - self.at_line + 1 - e))
            for d, c in ((1, (0, 0, 0, .4)), (0, (1, 1, 1, .45 + .55*near))): cr.move_to(0, y + off + d); cr.set_source_rgba(*c); PangoCairo.show_layout(cr, l)
        cr.pop_group_to_source(); cr.mask(g); return False
    def paint(self, w, cr):
        super().paint(w, cr); X, Y = self.get_allocated_width(), self.get_allocated_height()
        if not self.front: return False
        def pane(d): cr.new_path(); cr.save(); cr.translate(d, d); rounded(cr, X - 2*d, Y - 2*d, self.radius - d); cr.restore()
        cr.save(); pane(1); cr.clip(); cr.scale(X/self.wash.get_width(), Y/self.wash.get_height()); Gdk.cairo_set_source_pixbuf(cr, self.wash, 0, 0); cr.get_source().set_extend(cairo.EXTEND_PAD); cr.paint_with_alpha(.62); cr.restore()
        g = cairo.LinearGradient(0, 0, 0, Y); g.add_color_stop_rgba(0, 1, 1, 1, .09); g.add_color_stop_rgba(.5, 1, 1, 1, 0); pane(1); cr.set_source(g); cr.fill(); g = cairo.LinearGradient(0, 0, X, Y)
        for at, v in ((0, .6), (.3, .22), (.7, .14), (1, .45)): g.add_color_stop_rgba(at, 1, 1, 1, v)
        pane(.5); cr.set_source(g); cr.set_line_width(1); cr.stroke(); return False
    def logo(self): return bool(self.spot and not self.front and (not self.m or self.spotify()))
    def cover(self, a, cr):
        w, h = a.get_allocated_width(), self.front.get_height()//2 if self.front else self.TILE; y = (a.get_allocated_height() - h)//2; cr.translate(0, max(0, y)); rounded(cr, w, h, self.ROUND); cr.clip()
        if self.front: cr.scale(.5, .5); Gdk.cairo_set_source_pixbuf(cr, self.front, 0, 0); cr.paint(); cr.scale(2, 2)
        else:
            g = cairo.LinearGradient(0, 0, 0, h); g.add_color_stop_rgba(0, 1, 1, 1, .20); g.add_color_stop_rgba(1, 1, 1, 1, .08); cr.set_source(g); cr.paint()
            i = self.logo() and Gtk.IconTheme.get_default().lookup_by_gicon(self.spot.get_icon(), round(h*1.2), Gtk.IconLookupFlags.FORCE_SIZE)   # no cover, like the talk of Spotify's DJ
            try: i = i and i.load_icon()
            except GLib.Error: i = None
            if i: z = .4 if self.TALL else .6; k = h*z/i.get_height(); cr.save(); cr.translate((w - i.get_width()*k)/2, h*(1 - z)/2); cr.scale(k, k); Gdk.cairo_set_source_pixbuf(cr, i, 0, 0); cr.paint(); cr.restore()
            else:   # a note
                cr.save(); cr.scale(h/62, h/62); self.TALL and (cr.translate(12.4, 12.4), cr.scale(.6, .6)); cr.set_source_rgba(1, 1, 1, .62)
                for x, y in ((23.5, 42), (38.5, 38.5)): cr.save(); cr.translate(x, y); cr.rotate(-.35); cr.scale(5, 3.9); cr.arc(0, 0, 1, 0, 7); cr.restore(); cr.fill()
                cr.move_to(26, 42); cr.line_to(26, 21.5); cr.line_to(43, 17.5); cr.line_to(43, 38.5); cr.line_to(40.6, 38.5); cr.line_to(40.6, 25); cr.line_to(28.4, 27.9); cr.line_to(28.4, 42); cr.close_path(); cr.fill(); cr.restore()
        rounded(cr, w, h, self.ROUND); cr.set_source_rgba(1, 1, 1, .22); cr.set_line_width(1.5); cr.stroke(); return False
    def app(self, n):
        try: return Gio.DesktopAppInfo.new(n + '.desktop')
        except TypeError: return None
    def mode(self, icon, tip, cb):
        b = btn(sym(icon, 17), cb, 'mplay', tip=tip); b.on = False; b.set_no_show_all(True); b.get_child().show(); b.connect_after('draw', self.lit); return b
    def lit(self, b, cr):   # a dot under it, as in Spotify
        if b.on: cr.set_source_rgb(*self.GREEN); cr.arc(b.get_allocated_width()/2, b.get_allocated_height() - 2.5, 1.8, 0, 7); cr.fill()
        return False
    def modes(self, m):
        for b, v in ((self.sh, m and m['shuffle']), (self.lp, m and m['loop'] and m['loop'] != 'None')):
            b.on = bool(v); c = b.get_style_context(); c.add_class('lit') if v else c.remove_class('lit'); b.queue_draw()
        self.sh.set_visible(bool(m and m['shuffle'] is not None)); self.lp.set_visible(bool(m and m['loop'])); one = bool(m and m['loop'] == 'Track'); self.lp.get_child().set_from_icon_name(f"media-playlist-repeat{'-song' if one else ''}-symbolic", Gtk.IconSize.MENU); self.lp.set_tooltip_text('Repeat: ' + {'Track': 'this song', 'Playlist': 'all'}.get(m and m['loop'], 'off'))
    def put(self, name, v): q = self.desk.shell.quick; q.mp = self.m; self.modes(self.m); bg(lambda: q.set_mp(name, v), lambda _: self.soon())
    def shuffle(self): self.m['shuffle'] = not self.m['shuffle']; self.put('Shuffle', GLib.Variant('b', self.m['shuffle']))
    def repeat(self): self.m['loop'] = {'None': 'Playlist', 'Playlist': 'Track'}.get(self.m['loop'], 'None'); self.put('LoopStatus', GLib.Variant('s', self.m['loop']))
    def open(self):
        if not self.m: return self.spot and launch(self.spot)
        n = self.m['bus'].split('.')[3].lower()
        for w in Wnck.Screen.get_default().get_windows():
            if n in (w.get_class_group_name() or '').lower(): return w.activate(Gtk.get_current_event_time())
        q = self.desk.shell.quick; b = self.m['bus']
        def up():
            try: q.call(b, '/org/mpris/MediaPlayer2', 'org.mpris.MediaPlayer2', 'Raise')
            except GLib.Error as e: print(e.message)
        bg(up)
    def wake(self):
        """Play with nothing open: start Spotify and go on with the last song."""
        if self.waking or not self.spot: return
        self.waking = True; self.b.set_text('Opening…'); launch(self.spot); q = self.desk.shell.quick
        def work():
            for _ in range(40):
                time.sleep(.5); m = q.read_media()
                if m and 'spotify' in m['bus'].lower():
                    if not m['on']: time.sleep(1); q.mp = m; q.try_call('Play')
                    return
        def done(_): self.waking = False; self.soon()
        bg(work, done)
    def line(self, _, cr):
        m = self.m; W, y = self.bar.get_allocated_width(), 8; f = min(1, self.played()/m['len']) if m and m['len'] else 0; h = 6 if self.over else 4
        cr.set_line_cap(cairo.LINE_CAP_ROUND); cr.set_line_width(h); cr.set_source_rgba(1, 1, 1, .24); cr.move_to(3, y); cr.line_to(W - 3, y); cr.stroke()
        if not f: return False
        cr.set_source_rgb(*(self.GREEN if self.over and self.spotify() else self.acc)); cr.move_to(3, y); cr.line_to(3 + (W - 6)*f, y); cr.stroke()
        if self.over: cr.set_source_rgb(1, 1, 1); cr.arc(3 + (W - 6)*f, y, 5, 0, 7); cr.fill()
        return False
    def spotify(self): return bool(self.m and 'spotify' in self.m['bus'].lower())
    def played(self): m = self.m; return max(0, m['pos'] + (time.monotonic() - self.at)*1e6*m['on'])
    def seek(self, _, e):
        m = self.m
        if e.button != 1 or not m or not m['len']: return False
        to = min(1, max(0, (e.x - 3)/max(1, self.bar.get_allocated_width() - 6)))*m['len']; by = int(to - self.played()); q = self.desk.shell.quick; q.mp = m; bg(lambda: q.try_call('Seek', GLib.Variant('(x)', (by,))), lambda _: self.soon()); m['pos'] = to; self.at = time.monotonic(); self.tick(); return True
    def start(self):
        c = Gio.bus_get_sync(Gio.BusType.SESSION); again = lambda *_: self.soon()   # players announce changes, nothing polls
        c.signal_subscribe(None, 'org.freedesktop.DBus.Properties', 'PropertiesChanged', '/org/mpris/MediaPlayer2', None, 0, again); c.signal_subscribe(None, 'org.mpris.MediaPlayer2.Player', 'Seeked', '/org/mpris/MediaPlayer2', None, 0, again); c.signal_subscribe('org.freedesktop.DBus', 'org.freedesktop.DBus', 'NameOwnerChanged', None, 'org.mpris.MediaPlayer2', Gio.DBusSignalFlags.MATCH_ARG0_NAMESPACE, again); self.soon()
    def soon(self):
        if not getattr(self, 'due', 0): self.due = GLib.timeout_add(150, self.read)
    def read(self): self.due = 0; bg(self.desk.shell.quick.read_media, self.show_it); return False
    def show_it(self, m):
        self.m = m; self.at = time.monotonic(); idle = not m and self.spot; self.modes(m); self.ctl.set_sensitive(bool(m or idle)); self.ctl.set_opacity(1 if m else .85 if idle else .5); self.len.set_opacity(1 if m and m['len'] else .6 if not m else 0); m or (self.now.set_text('0:00'), self.end.set_text('0:00'))
        badge = bool(self.spot and (idle or self.spotify())); self.badge.set_visible(badge and not self.logo()); self.art.queue_draw(); self.a.set_visible(not badge); self.a.set_text(m['app'] if m else ''); self.t.set_text(m['title'] if m else 'Not playing'); self.t.set_tooltip_text(m['title'] if m else None); self.b.set_text(m['by'] if m else 'Opening…' if self.waking else 'Press play to start Spotify' if idle else 'Music and video show here'); self.bar.queue_draw(); self.p.set_from_icon_name(f"media-playback-{'pause' if m and m['on'] else 'start'}-symbolic", Gtk.IconSize.MENU)
        two = bool(m and not m['by']); self.b.set_visible(not two); self.t.set_line_wrap(two); self.t.set_lines(2 if two else 1)   # a film has no artist, its title gets that line
        u = m and m['art']
        if u != self.url or (u and not self.front and m['title'] != getattr(self, 'tried', None)):
            self.url = u; self.tried = m and m['title']
            def got(p):
                if u != self.url: return
                self.front, self.wash, self.hue = p or (None, None, None); self.art.set_size_request(self.front.get_width()//2 if self.front else self.TILE, self.front.get_height()//2 if self.front else self.TILE); self.badge.set_visible(bool(self.spotify() and self.spot and self.front)); self.queue_draw()
            bg(lambda: self.load(u), got)
        self.look_up(); self.tick()
    def load(self, u):
        """The cover for the tile, and a soft dark wash of its colours for the card."""
        try:
            if not u or not u.startswith(('file://', 'https://')): return None
            with urllib.request.urlopen(u, timeout=6) as r: im = Image.open(io.BytesIO(r.read(8 << 20))).convert('RGB')
            H = self.TILE*2; f = im.width/im.height; w = round(min(max(f, 1), 1.25 if self.BIG else 1.6)*H/2)*2
            if self.TALL: w, H = (H, H) if f < 1.15 else (768, round(384/min(f, 1.8))*2)   # a film frame stays whole
            k = max(w/im.width, H/im.height); q = im.resize((max(w, round(im.width*k)), max(H, round(im.height*k))), Image.LANCZOS); l, t = (q.width - w)//2, (q.height - H)//3; q = q.crop((l, t, l + w, t + H))   # twice the size, for a sharp edge
            s = im.resize((56, 21), Image.BOX); s = np.asarray(Image.fromarray(np.pad(np.asarray(s), ((12, 12), (12, 12), (0, 0)), 'edge')).filter(ImageFilter.GaussianBlur(6)), np.float32)[12:-12, 12:-12]/255
            l = (s @ np.array([.3, .59, .11], np.float32))[..., None]; s = np.clip(l + (s - l)*1.5, 0, 1)*(.23/(.24 + l)); s = Image.fromarray((np.clip(s, 0, 1)*255).astype(np.uint8)).resize((224, 84), Image.BICUBIC)
            pix = lambda i: GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(i.tobytes()), GdkPixbuf.Colorspace.RGB, i.mode == 'RGBA', 8, i.width, i.height, i.width*len(i.mode)); return pix(q), pix(s), hue_of(im)
        except Exception as e: print('no cover:', e); return None
    def tick(self):
        m = self.m
        if m and m['len']: p = min(m['len'], self.played()); self.now.set_text(self.mark(p)); self.end.set_text('-' + self.mark(m['len'] - p)); self.bar.queue_draw()
    def do(self, what):
        if not self.m: return self.wake() if what == 'PlayPause' else None
        q = self.desk.shell.quick; q.mp = self.m; bg(lambda: q.try_call(what), lambda _: self.soon())

class Month(Widget):
    key, name = 'calendar', 'Calendar'; H = 300
    def make(self): self.day = None; self.title = label('', 'wday', ell=False); self.soon = label('', 'dim', 'small', x=1, chars=1); self.g = Gtk.Grid(column_homogeneous=True, row_homogeneous=True); top = box(False, 10); top.pack_start(self.title, False, False, 0); top.pack_start(self.soon, True, True, 0); b = box(True, 10); b.pack_start(top, False, False, 0); b.pack_start(self.g, True, True, 0); return b
    def start(self): self.heard = lambda: (setattr(self, 'day', None), self.tick()); self.desk.shell.agenda.hear.append(self.heard); self.connect('destroy', lambda *_: self.desk.shell.agenda.hear.remove(self.heard))
    def tick(self):
        t = datetime.date.today(); A = self.desk.shell.agenda; e = A.next(); s = '' if not e else e['text'] + ('  ' + agenda.clock(A.begin(e, t)) if e.get('time') else '')
        if s != self.soon.get_text(): self.soon.set_text(s); self.soon.set_tooltip_text(s or None)
        if t == self.day: return
        self.day = t; self.title.set_text(t.strftime('%B %Y'))
        for c in self.g.get_children(): c.destroy()
        for i in range(7): self.g.attach(label(calendar.day_abbr[i][:2], 'dim', 'small', x=.5), i, 0, 1, 1)
        for r, wk in enumerate(calendar.Calendar().monthdatescalendar(t.year, t.month)):
            for i, d in enumerate(wk):
                b = btn(label(str(d.day), x=.5, ell=False), lambda d=d: self.open_day(d), 'day'); b.set_size_request(30, 30); b.set_halign(Gtk.Align.CENTER); b.set_valign(Gtk.Align.CENTER); A.on(d) and b.connect_after('draw', day_dot, d == t); d.month != t.month and cls(b, 'off'); d == t and cls(b, 'today'); self.g.attach(b, i, r + 1, 1, 1)
        self.g.show_all()
    def open_day(self, d):
        c = self.desk.shell.cal; c.get_visible() or c.toggle(); GLib.timeout_add(80, lambda: c.get_visible() and c.pick(d) and False)

class Tasks(Widget):
    key, name = 'tasks', 'To-do'; H = 300; focus = True; FILE = CONF + '/tasks.json'
    def make(self):
        try: self.items = json.load(open(self.FILE))
        except (OSError, ValueError): self.items = []
        self.count = label('', 'dim', 'small', x=1, ell=False); self.clear = btn(label('Clear done', 'small', ell=False), self.sweep, 'pill', 'wipe'); self.clear.set_no_show_all(True); self.clear.get_child().show(); self.pie = Gtk.DrawingArea(); self.pie.set_size_request(20, 20); self.pie.set_valign(Gtk.Align.CENTER); self.pie.connect('draw', self.part)
        top = box(False, 9); top.pack_start(label('To-do', 'wday'), True, True, 0); [top.pack_start(x, False, False, 0) for x in (self.clear, self.count, self.pie)]; top.set_size_request(-1, 26)
        self.list = box(True, 2); self.sc = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER); self.sc.add(self.list); big = Gtk.DrawingArea(); big.set_size_request(52, 52); big.set_halign(Gtk.Align.CENTER); big.connect('draw', self.calm)
        none = box(True, 4, big, pad(label('All clear', 'h', x=.5), 6), label('Write down what comes next', 'dim', 'small', x=.5)); none.set_valign(Gtk.Align.CENTER); self.stack = Gtk.Stack(); self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE); self.stack.add_named(self.sc, 'list'); self.stack.add_named(none, 'none')
        self.entry = Gtk.Entry(placeholder_text='Add a task, like Call home 18:00'); self.entry.connect('activate', self.new); f = cls(box(False, 6), 'field', 'slim'); f.pack_start(self.entry, True, True, 0); self.plus = btn(sym('list-add', 14), lambda: self.new(None), 'plus', tip='Add'); self.plus.set_valign(Gtk.Align.CENTER); f.pack_start(self.plus, False, False, 0)
        self.edit = self.hint = None; self.entry.connect('changed', self.typed); self.plus.set_opacity(.45)
        b = box(True, 9); b.pack_start(top, False, False, 0); b.pack_start(self.stack, True, True, 0); b.pack_start(f, False, False, 0); return b
    def start(self): self.fill()
    def save(self):
        os.makedirs(CONF, exist_ok=True)
        with open(self.FILE + '.tmp', 'w') as f: json.dump(self.items, f, indent=1, ensure_ascii=False)
        os.replace(self.FILE + '.tmp', self.FILE); self.fill()
    def new(self, _):
        t, day, at, _ = agenda.read(self.entry.get_text()); at = agenda.moment(day, at); e, self.edit = self.edit, None
        if e and t: e.update(text=t, at=at and at.isoformat(timespec='minutes'), told=False); self.entry.set_text(''); self.save()
        elif t: self.items.append(dict(text=t, done=False, **(dict(at=at.isoformat(timespec='minutes')) if at else {}))); self.entry.set_text(''); self.save(); a = self.sc.get_vadjustment(); n = sum(not i['done'] for i in self.items); GLib.timeout_add(80, lambda: a.set_value(n*31 - 2 - a.get_page_size()) and False)   # the new one in view
        self.entry.grab_focus()
    def typed(self, e):
        """Shows the time it understood while they type."""
        t, day, at, _ = agenda.read(e.get_text()); at = agenda.moment(day, at); self.plus.set_opacity(1 if t else .45); self.hint = agenda.say(at) if at and t else None; self.counted()
    def counted(self): n = sum(i['done'] for i in self.items); a = len(self.items); self.count.set_text(self.hint or (f'{n} of {a}' if a else '')); c = self.count.get_style_context(); (c.add_class if self.hint else c.remove_class)('good')
    def options(self, i, e):
        now = datetime.datetime.now().replace(second=0, microsecond=0); at = lambda d, h: datetime.datetime.combine(now.date() + datetime.timedelta(d), datetime.time(h)); m = Gtk.Menu()
        def add(name, f): x = Gtk.MenuItem(label=name); x.connect('activate', lambda _: GLib.idle_add(lambda: f() and False)); m.append(x)
        def when(t): i.update(at=t and t.isoformat(timespec='minutes'), told=False); self.save()
        if not i['done']:
            add('Focus on this', lambda: self.desk.shell.agenda.focus.start(i['text'])); m.append(Gtk.SeparatorMenuItem())
            for n, t in (('Remind me in 10 minutes', now + datetime.timedelta(minutes=10)), ('In 1 hour', now + datetime.timedelta(hours=1)), *((('This evening', at(0, 18)),) if now.hour < 17 else ()), ('Tomorrow morning', at(1, 9))): add(n, lambda t=t: when(t))
            add('Another time…', lambda: self.change(i, ' tomorrow 9:00')); i.get('at') and add('No reminder', lambda: when(None)); m.append(Gtk.SeparatorMenuItem())
        add('Change', lambda: self.change(i)); add('Remove', lambda: self.drop(i)); s = self.desk.shell; s.menu = True; self.open = m
        def done(*_): s.menu = False; s.later_update(400)
        m.connect('deactivate', done); m.attach_to_widget(self); m.show_all(); m.popup_at_pointer(e)
    def change(self, i, hint=''):
        t = i.get('at') and datetime.datetime.fromisoformat(i['at']); t = t if t and t > datetime.datetime.now() else None; self.edit = i; self.entry.set_text(i['text'] + (f" {t.day} {t.strftime('%b')} {t.strftime('%H:%M')}" if t else hint)); self.present(); self.entry.grab_focus(); self.entry.set_position(-1)
        if not t and hint: self.entry.select_region(len(i['text']) + 1, -1)
    def flip(self, i): i['done'] = not i['done']; self.save()
    def sweep(self): self.items = [i for i in self.items if not i['done']]; self.save()
    def drop(self, i): self.items = [x for x in self.items if x is not i]; self.save()
    def fill(self):
        for c in self.list.get_children(): c.destroy()
        for i in sorted(self.items, key=lambda i: i['done']):
            dot = Gtk.DrawingArea(); dot.set_size_request(18, 18); dot.set_valign(Gtk.Align.CENTER); dot.connect('draw', self.dot, i['done']); l = label(i['text'], *(('dim',) if i['done'] else ()), chars=1); l.set_has_tooltip(True); l.connect('query-tooltip', lambda l, x, y, k, tip, s=i['text']: l.get_layout().is_ellipsized() and (tip.set_text(s) or True))   # only when it is cut off
            if i['done']: l.set_markup(f"<s>{GLib.markup_escape_text(i['text'])}</s>"); l.set_opacity(.75)
            c = box(False, 11); c.pack_start(dot, False, False, 0); c.pack_start(l, True, True, 0); x = btn(sym('window-close', 13), lambda i=i: self.drop(i), 'gone', tip='Remove'); x.set_valign(Gtk.Align.CENTER); x.set_opacity(0)
            t = i.get('at') and not i['done'] and datetime.datetime.fromisoformat(i['at'])
            if t: tl = label(agenda.say(t), 'small', 'late' if t < datetime.datetime.now() else 'good', ell=False); c.pack_start(tl, False, False, 0)
            r = box(False, 0); r.pack_start(btn(c, lambda i=i: self.flip(i), 'bare'), True, True, 0); r.pack_start(x, False, False, 0); e = cls(Gtk.EventBox(), 'task'); e.add(r); e.set_size_request(-1, 29); e.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
            def over(e, v, x=x):   # the cross shows only on the row under the mouse
                if v.detail != Gdk.NotifyType.INFERIOR: on = v.type == Gdk.EventType.ENTER_NOTIFY; x.set_opacity(.8 if on else 0); (e.get_style_context().add_class if on else e.get_style_context().remove_class)('on')
                return False
            e.connect('button-press-event', lambda _, v, i=i: v.button == 3 and (self.options(i, v) or True)); e.connect('enter-notify-event', over); e.connect('leave-notify-event', over); self.list.pack_start(e, False, False, 0)
        self.list.show_all(); n = sum(i['done'] for i in self.items); a = len(self.items); self.counted(); self.pie.set_visible(bool(a)); self.pie.set_no_show_all(True); self.pie.queue_draw(); self.clear.set_visible(n > 0); self.stack.set_visible_child_name('list' if a else 'none')
    def part(self, _, cr):
        a = len(self.items); f = sum(i['done'] for i in self.items)/a if a else 0; cr.set_line_width(3); cr.set_line_cap(cairo.LINE_CAP_ROUND); cr.arc(10, 10, 7.5, 0, 7); cr.set_source_rgba(1, 1, 1, .22); cr.stroke()
        if f: cr.arc(10, 10, 7.5, -math.pi/2, -math.pi/2 + 2*math.pi*f); cr.set_source_rgb(*ACC); cr.stroke()
        return False
    def calm(self, _, cr):
        cr.set_line_cap(cairo.LINE_CAP_ROUND); cr.set_line_join(cairo.LINE_JOIN_ROUND); cr.arc(26, 26, 24, 0, 7); cr.set_source_rgba(*ACC, .20); cr.fill_preserve(); cr.set_source_rgba(*ACC, .9); cr.set_line_width(2); cr.stroke(); cr.move_to(16.5, 26.8); cr.line_to(23.2, 33.5); cr.line_to(36, 19.5); cr.set_line_width(3.2); cr.set_source_rgb(1, 1, 1); cr.stroke(); return False
    def dot(self, _, cr, done):
        cr.arc(9, 9, 7.5, 0, 2*math.pi); cr.set_line_width(1.5)
        if done: cr.set_source_rgb(*ACC); cr.fill(); cr.move_to(5.6, 9.2); cr.line_to(8, 11.6); cr.line_to(12.4, 6.8); cr.set_source_rgb(.1, .07, .11); cr.stroke()
        else: cr.set_source_rgba(1, 1, 1, .45); cr.stroke()
        return False

def hue_of(im):
    """The strongest colour of a picture, made light enough to read dark text on. None when it is close to grey."""
    a = np.asarray(im.resize((96, 54), Image.BOX), np.float32)/255; mx, mn = a.max(2), a.min(2); w = (mx - mn)*np.clip(mx*1.5, 0, 1)   # how colourful, dark corners count less
    if (w > .10).mean() < .04: return None
    h = np.array([colorsys.rgb_to_hsv(*p)[0] for p in a.reshape(-1, 3)]); w = np.where(w > .10, w, 0).ravel(); b = np.bincount((h*24).astype(int) % 24, w, 24); b = b + .6*(np.roll(b, 1) + np.roll(b, -1)); top = (b.argmax() + .5)/24
    d = (h - top + .5) % 1 - .5; k = w*(abs(d) < 1/16); f = (top + (d*k).sum()/max(k.sum(), 1e-6)) % 1; s = float(((mx - mn)/np.maximum(mx, .01)).ravel()[k > 0].mean()) if k.any() else .5
    return '#%02x%02x%02x' % tuple(round(v*255) for v in colorsys.hls_to_rgb(f, .74, min(.85, max(.35, s))))

class Desk:
    ALL = (Clock, Weather, System, Music, Month, Tasks)
    def __init__(self, shell):
        import exams; Desk.ALL = (*[w for w in Desk.ALL if w.key != 'exams'], exams.Exams)
        self.shell = shell; c = cfg['widgets'] = {'on': [w.key for w in self.ALL if w.key != 'exams'], 'at': {}, **cfg.get('widgets', {})}; self.live = {}; self.wall = self.soft = self.path = self.hue = None; self.paper()
        for w in self.ALL:
            if w.key in c['on']: self.add(w)
        GLib.timeout_add(2000, self.tick)
    def paper(self):
        p = desk.wallpaper() or HERE + '/wallpaper.png'
        try: im = Image.open(p).convert('RGB')
        except OSError: return
        X, Y, SW, SH = screen_size()
        if im.size != (SW, SH):   # xfdesktop "zoomed"
            k = max(SW/im.width, SH/im.height); im = im.resize((round(im.width*k), round(im.height*k))); l, t = (im.width - SW)//2, (im.height - SH)//2; im = im.crop((l, t, l + SW, t + SH))
        self.wall = Scene(im, X, Y); self.soft = Scene(im, X, Y, True); self.path = p; self.hue = hue_of(im)
    def home(self, w):
        """Even on both sides: weather over calendar on the left, music over to-do on the right, clock and system in the middle. Edges line up: a tall music card ends where the calendar does."""
        X, Y, SW, SH = screen_size(); left, mid, right = X + SIDE, X + (SW - w.wide)//2, X + SW - SIDE - W; low = Y + SIDE + 168 + GAP
        return {'weather': (left, Y + SIDE), 'calendar': (left, low), 'music': (right, Y + SIDE), 'tasks': (right, Y + SIDE + Music.H + GAP), 'clock': (mid, Y + SIDE), 'system': (mid, low + 300 - w.H), 'exams': (X + (SW - w.wide)//2, low + 300 + GAP)}[w.key]
    def add(self, c):
        w = self.live[c.key] = c(self); self.shell.add_window(w); x, y = cfg['widgets']['at'].get(c.key) or self.home(w); X, Y, SW, SH = screen_size(); x, y = max(X, min(x, X + SW - w.wide)), max(Y, min(y, Y + SH - w.H))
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
        m.append(Gtk.SeparatorMenuItem()); 
        for t, a in (('Backgrounds…', 'backgrounds'), ('Next background', 'nextbackground')): i = Gtk.MenuItem(label=t); i.connect('activate', lambda _, a=a: GLib.timeout_add(150, lambda: self.shell.activate_action(a) and False)); m.append(i)
        m.append(Gtk.SeparatorMenuItem()); i = Gtk.MenuItem(label='Reset layout'); i.connect('activate', lambda *_: self.reset()); m.append(i); i = Gtk.MenuItem(label='Settings'); i.connect('activate', lambda *_: self.shell.open_settings()); m.append(i)
        self.shell.menu = True; self.open = m
        def done(*_): self.shell.menu = False; self.shell.later_update(400)
        m.connect('deactivate', done); m.attach_to_widget(self.shell.left); m.show_all(); m.popup_at_pointer(e)
