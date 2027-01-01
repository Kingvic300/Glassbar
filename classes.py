"""The week of classes: a card with the timetable, a word 20 minutes before, the next one on the desktop clock. Loaded by glassbar.py."""
import colorsys, datetime as dt, math, re
import cairo
from gi.repository import Gtk, Gdk, GLib, Pango, PangoCairo
from __main__ import Popup, cls, label, box, sym, btn, pad, screen_size, rounded
import agenda

NAMES = ('Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'); FORMS = {f: i for i, d in enumerate(NAMES) for f in (d.lower(), d[:3].lower(), d.lower() + 's')}; FORMS.update(tues=1, thur=3, thurs=3, weds=2)
SPAN = r'(?<![\w:])(\d{1,2})(?::?([0-5]\d))?\s*([ap]m)?\s*(?:-|–|—|to|until)\s*(\d{1,2})(?::?([0-5]\d))?\s*([ap]m)?(?![\w:])'; ONE = r'(?<![\w:])(?:at\s+)?(?:(\d{1,2})(?::([0-5]\d))?\s*([ap]m)|(\d{1,2}):([0-5]\d))(?![\w:])'
def hour(h, m, ap): h = h % 12 + 12*(ap.lower() == 'pm') if ap and h <= 12 else h; return h*60 + m
def read(s):
    """'MTH 201 Mon Wed 10-12 LT1' -> [dict per day], or a sentence that says what is missing."""
    s = ' '.join(s.split()); at = None; parts = []
    for m in re.finditer(SPAN, s, re.I):
        h, mi, a, h2, mi2, b = int(m[1]), int(m[2] or 0), m[3], int(m[4]), int(m[5] or 0), m[6]; x, y = hour(h, mi, a), hour(h2, mi2, b)
        if not a and b and b.lower() == 'pm' and h < 12 and x + 720 < y: x += 720   # 7-9pm
        if not a and not b and h < 7 and not m[1].startswith('0'): x += 720   # classes at 2 are in the afternoon
        if not b and y <= x and h2 <= 12: y += 720
        if 0 <= x < y <= 1440 and y - x >= 15: at = (x, y); parts.append(m.span())
    if not at:
        for m in re.finditer(ONE, s, re.I):
            x = hour(int(m[1]), int(m[2] or 0), m[3]) if m[1] else int(m[4])*60 + int(m[5])
            if x < 1440: at = (x, min(1440, x + 60)); parts.append(m.span())
    days = []
    for m in re.finditer(r"[A-Za-z]+", s):
        w = m[0]; f = FORMS.get(w.lower()); many = [('M', 0), ('T', 1), ('W', 2), ('Th', 3), ('F', 4)]
        if f is not None: days.append(f); parts.append(m.span())
        elif w in ('MWF', 'MW', 'TTh', 'WF', 'MF', 'MTWThF'): days += [i for l, i in many if l in re.findall('Th|[A-Z]', w)]; parts.append(m.span())
    if not days: return 'Which day? Like: MTH 201 Mon Wed 10-12 LT1'
    if not at: return 'What time? Like: MTH 201 Mon Wed 10-12 LT1'
    clean = lambda t: re.sub(r'(?i)^(and|on|at|in|,|&|\s)+\b|[\s,&]+$|\s+(on|at|and|in)$', '', t.strip()).strip(' ,&'); bits = []; end = 0
    for a, b in sorted(parts) + [(len(s), len(s))]: bits.append(clean(s[end:a])); end = max(end, b)
    bits = [b for b in bits if b]
    if len(bits) == 1 and (m := re.match(r'([A-Za-z]{2,5}\s?\d{2,4}[A-Za-z]?)\b\s*(.+)', bits[0])): bits = [m[1], clean(m[2])]
    if not bits: return 'Which class? Like: MTH 201 Mon Wed 10-12 LT1'
    before, after = bits[0], ' '.join(bits[1:])
    return [dict(name=before, day=d, start=at[0], end=at[1], room=after) for d in sorted(set(days))]
def words(m): return agenda.clock(dt.time(m//60 % 24, m % 60))
def code(e): return f"{e['name']} {NAMES[e['day']][:3]} {e['start']//60}:{e['start'] % 60:02}-{e['end']//60}:{e['end'] % 60:02} {e['room']}".strip()
def good(e): return isinstance(e, dict) and isinstance(e.get('name'), str) and isinstance(e.get('room'), str) and all(isinstance(e.get(k), int) for k in ('day', 'start', 'end')) and 0 <= e['day'] < 7 and 0 <= e['start'] < e['end'] <= 1440
HUES = (.58, .93, .38, .10, .76, .48, .02, .66)

class Table(Popup):
    """The week, hour by hour."""
    def __init__(self, shell):
        super().__init__(shell); d = agenda.load('classes.json', {}); self.all = [e for e in d.get('list', []) if good(e)]; self.off = bool(d.get('off')); self.over = None; self.spots = []
        self.area = Gtk.DrawingArea(); self.area.connect('draw', self.draw_week); self.area.add_events(Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK); self.area.connect('motion-notify-event', self.move_on); self.area.connect('leave-notify-event', lambda *_: self.light(None)); self.area.connect('button-press-event', self.press)
        self.sub = label('', 'dim', 'small'); self.free = Gtk.Switch(active=self.off); self.free.set_valign(Gtk.Align.CENTER); self.free.connect('notify::active', lambda *_: self.pause(self.free.get_active())); top = box(False, 10); top.pack_start(box(True, 1, label('Timetable', 'title'), self.sub), True, True, 0); top.pack_start(label('Holidays', 'dim', ell=False), False, False, 0); top.pack_start(self.free, False, False, 0)
        self.entry = Gtk.Entry(placeholder_text='MTH 201 Mon Wed 10-12 LT1, or Exam MTH 201 14 Jan 9:00 LT1'); self.entry.connect('activate', lambda _: self.write()); self.entry.connect('changed', lambda _: self.say('')); f = cls(box(False, 6), 'field', 'slim'); f.pack_start(self.entry, True, True, 0); p = btn(sym('list-add', 14), self.write, 'plus', tip='Add'); p.set_valign(Gtk.Align.CENTER); f.pack_start(p, False, False, 0)
        import exams; self.exams = exams; self.chips = exams.Chips(self); self.add(pad(box(True, 12, top, self.area, self.chips, f), 18, 20, 18, 20)); self.said = ''
    def place(self, X, Y, W, H, w, h): return X + (W - w)//2, Y + max(8, (H - 56 - h)//2)
    def refresh(self):
        _, _, W, H = screen_size(); self.span(); self.area.set_size_request(min(900, W - 80), min(36*(self.b - self.a) + 34, H - 260)); self.over = None; self.say(''); self.chips.fill()
    def after_show(self): self.entry.grab_focus()
    def span(self):
        l = self.all; self.a = min([8, *(e['start']//60 for e in l)]); self.b = max([17, *(math.ceil(e['end']/60) for e in l)]); self.n = 7 if any(e['day'] == 6 for e in l) else 6 if any(e['day'] == 5 for e in l) else 5
    def say(self, t):
        n = sum(e['end'] - e['start'] for e in self.all)/60; self.said = t; c = self.sub.get_style_context(); (c.add_class if t else c.remove_class)('late'); self.sub.set_text(t or ('No reminders until you switch this off' if self.off else f"{len(self.all)} classes, {n:g} hours a week" if self.all else 'You get a word 20 minutes before each class'))
    def keep(self): agenda.store('classes.json', dict(list=self.all, off=self.off)); self.span(); self.area.set_size_request(-1, -1); self.refresh(); self.area.queue_draw(); [f() for f in self.shell.agenda.hear]; w = self.shell.desk.live.get('clock'); w and setattr(w, 'now', None)
    def pause(self, on):
        if on != self.off: self.off = on; self.keep()
    def write(self):
        t = self.entry.get_text().strip()
        if not t: return
        if self.exams.is_one(t):
            e = self.exams.read(t)
            if isinstance(e, str): return self.say(e)
            self.exams.add(self.shell, e); self.entry.set_text(''); self.chips.fill(); self.resize(1, 1); n = self.exams.left(e); return self.sub.set_text(f"{e['text']} saved, {self.exams.count(n).lower()}{' left' if n > 1 else ''}. You get a word a week and a day before.")
        r = read(t)
        if isinstance(r, str): return self.say(r)
        self.all = sorted([e for e in self.all if e not in r] + r, key=lambda e: (e['day'], e['start'])); self.entry.set_text(''); self.keep(); self.entry.grab_focus()
    def on(self, d): return [] if self.off else [e for e in self.all if e['day'] == d.weekday()]
    # ---- the picture
    def lay(self, w, h):
        """[(class, x, y, w, h)]. Two at the same time share the width."""
        L, T = 52, 28; dw = (w - L)/self.n; hh = (h - T - 4)/(self.b - self.a); out = []
        for d in range(self.n):
            run = []; end = -1
            def flush():
                lanes = []
                for e in run: i = next((i for i, x in enumerate(lanes) if x <= e['start']), len(lanes)); lanes[i:i + 1] = [e['end']]; e_ = (e, i); spots.append(e_)
                for e, i in spots: k = (dw - 6)/len(lanes); out.append((e, L + d*dw + 3 + i*k, T + (e['start']/60 - self.a)*hh + 1.5, k - 2, (e['end'] - e['start'])/60*hh - 3))
            spots = []
            for e in sorted((x for x in self.all if x['day'] == d), key=lambda x: (x['start'], x['end'])):
                if e['start'] >= end and run: flush(); run = []; spots = []; end = -1
                run.append(e); end = max(end, e['end'])
            if run: flush()
        return L, T, dw, hh, out
    def draw_week(self, a, cr):
        from widgets import ACC
        w, h = a.get_allocated_width(), a.get_allocated_height(); L, T, dw, hh, self.spots = self.lay(w, h); now = dt.datetime.now(); today = now.weekday(); names = list(dict.fromkeys(e['name'] for e in sorted(self.all, key=lambda e: e['name'])))
        def put(t, x, y, font, px, v=1, width=0, mid=False):
            l = a.create_pango_layout(t); f = Pango.FontDescription(font); f.set_absolute_size(px*Pango.SCALE); l.set_font_description(f)
            if width: l.set_width(int(max(4, width)*Pango.SCALE)); l.set_ellipsize(Pango.EllipsizeMode.END)
            mid and l.set_alignment(Pango.Alignment.CENTER); cr.move_to(x, y); cr.set_source_rgba(1, 1, 1, v); PangoCairo.show_layout(cr, l)
        if today < self.n: cr.save(); cr.translate(L + today*dw, 0); rounded(cr, dw, h, 12); cr.set_source_rgba(1, 1, 1, .06); cr.fill(); cr.restore()
        for i in range(self.n): put(NAMES[i] if dw > 90 else NAMES[i][:3], L + i*dw, 4, 'Open Sans ' + ('Bold' if i == today else 'SemiBold'), 13, 1 if i == today else .8, dw, True)
        cr.set_line_width(1)
        for k in range(self.a, self.b + 1): y = round(T + (k - self.a)*hh) + .5; cr.move_to(L, y); cr.line_to(w, y); cr.set_source_rgba(1, 1, 1, .09); cr.stroke(); k < self.b and put(words(k*60), 0, y - 1, 'Open Sans', 11, .75)
        for e, x, y, bw, bh in self.spots:
            r, g, b = colorsys.hls_to_rgb(HUES[names.index(e['name']) % len(HUES)], .62, .62); on = e is self.over; cr.save(); cr.translate(x, y); rounded(cr, bw, bh, 9); cr.set_source_rgba(r*.55, g*.55, b*.55, .92 if on else .74); cr.fill_preserve(); cr.clip(); cr.rectangle(0, 0, 4, bh); cr.set_source_rgb(r, g, b); cr.fill(); cr.restore()
            cr.save(); cr.rectangle(x, y, bw - 4, bh); cr.clip(); one = bh < 38; put(e['name'] + (f"  {e['room']}" if one and e['room'] else ''), x + 11, y + (max(2, (bh - 17)/2) if one else 5), 'Open Sans Bold', 12.5, 1, bw - 16); not one and put(e['room'] or f"{words(e['start'])} to {words(e['end'])}", x + 11, y + 23, 'Open Sans', 11.5, .92, bw - 16); bh > 62 and e['room'] and put(f"{words(e['start'])} to {words(e['end'])}", x + 11, y + 40, 'Open Sans', 11, .8, bw - 16); cr.restore()
        m = now.hour + now.minute/60
        if today < self.n and self.a <= m <= self.b: y = T + (m - self.a)*hh; cr.new_path(); cr.set_source_rgb(*ACC); cr.arc(L + today*dw, y, 4, 0, 7); cr.fill(); cr.set_line_width(2); cr.move_to(L + today*dw, y); cr.line_to(L + (today + 1)*dw, y); cr.stroke()
        if not self.all: put('No classes yet. Type the first one below.', L, h/2 - 12, 'Open Sans SemiBold', 15, .95, w - L, True)
        return False
    def hit(self, e): return next((s[0] for s in self.spots if s[1] <= e.x < s[1] + s[3] and s[2] <= e.y < s[2] + s[4]), None)
    def light(self, e):
        if e is not self.over: self.over = e; self.area.queue_draw()
    def move_on(self, _, ev): self.light(self.hit(ev))
    def press(self, _, ev):
        e = self.hit(ev)
        if not e: return False
        m = Gtk.Menu(); same = [x for x in self.all if (x['name'], x['start'], x['end'], x['room']) == (e['name'], e['start'], e['end'], e['room'])]
        def change(_): t = code(e); self.drop([e]); self.entry.set_text(t); self.entry.grab_focus(); self.entry.set_position(-1)
        for n, f in (('Change', change), ('Remove', lambda _: self.drop([e])), *((('Remove on all days', lambda _: self.drop(same)),) if len(same) > 1 else ())): i = Gtk.MenuItem(label=n); i.connect('activate', f); m.append(i)
        self.pop_menu(m, ev); return True
    def drop(self, l): self.all = [x for x in self.all if not any(x is y for y in l)]; self.keep()
    # ---- telling
    def line(self, now=None):
        """For the clock on the desktop: what runs or starts within the hour."""
        now = now or dt.datetime.now(); m = now.hour*60 + now.minute; l = self.on(now); room = lambda e: '  ·  ' + e['room'] if e['room'] else ''
        e = next((e for e in l if m < e['start'] <= m + 60), None)
        if e: return f"{e['name']} in {e['start'] - m} min{room(e)}"
        e = next((e for e in l if e['start'] <= m < e['end']), None); return f"{e['name']} until {words(e['end'])}{room(e)}" if e else None
    def tick(self, now):
        m = now.hour*60 + now.minute
        for e in self.on(now):
            left = e['start'] - m
            if -5 < left <= 20 and self.shell.agenda.once(f"class|{e['name']}|{now.date()}|{e['start']}", now): agenda.ring('message-new-instant'); agenda.notify(e['name'] + (f' in {left} minutes' if left > 1 else ' starts now'), ' · '.join(x for x in (e['room'], f"{words(e['start'])} to {words(e['end'])}") if x), 'x-office-calendar')
