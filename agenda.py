"""Events, reminders and the focus timer. Loaded by glassbar.py."""
import calendar, datetime as dt, json, math, os, re, subprocess, time
import cairo
from gi.repository import Gtk, Gdk, GLib
from __main__ import cfg, bg, sh, spawn, btn, sym, label, box, pad, cls

CONF = os.path.join(GLib.get_user_config_dir(), 'glassbar'); DAYS = [d.lower() for d in ('Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday')]
SOUND = '/usr/share/sounds/freedesktop/stereo/'
def load(name, empty):
    try:
        with open(f'{CONF}/{name}') as f: v = json.load(f); return v if isinstance(v, type(empty)) else empty
    except (OSError, ValueError): return empty
def store(name, v):
    os.makedirs(CONF, exist_ok=True); p = f'{CONF}/{name}'
    with open(p + '.tmp', 'w') as f: json.dump(v, f, indent=1, ensure_ascii=False)
    os.replace(p + '.tmp', p)

# ---- times written in plain words
TIME = r'(?:(?P<h>\d{1,2})(?::(?P<m>[0-5]\d))?\s*(?P<ap>[ap]m)|(?P<h2>\d{1,2}):(?P<m2>[0-5]\d)|at\s+(?P<h3>\d{1,2}))(?![\w:/])'
WORD = r'(?:(?:on|next|this)\s+)?(?P<d>today|tonight|tomorrow|tmrw|tmw|' + '|'.join(f'{d}|{d[:3]}' for d in DAYS) + r')'
MONTHS = [m.lower() for m in calendar.month_abbr[1:]]
DATE = r'(?:on\s+)?(?P<dd>\d{1,2})(?:st|nd|rd|th)?\s+(?P<mm>' + '|'.join(MONTHS) + r')[a-z]*'
def read(text, now=None):
    """'Call mum tomorrow 17:30' -> ('Call mum', date, time, None). Only clear times count, so 'Monday report' stays a text."""
    now = now or dt.datetime.now(); s = ' ' + text.strip() + ' '; day = at = every = None
    def cut(m): nonlocal s; s = s[:m.start()].rstrip() + ' ' + s[m.end():].lstrip()
    m = re.search(r'(?i)(?<=\s)in\s+(\d{1,3}|an?|half an)\s*(m|min|mins|minutes?|h|hrs?|hours?|days?|weeks?)(?=\s)', s)
    if m:
        n = m[1].lower(); n = .5 if n.startswith('half') else 1 if n in ('a', 'an') else int(n); u = m[2].lower()[0]; t = now + dt.timedelta(minutes=n*{'m': 1, 'h': 60, 'd': 1440, 'w': 10080}[u]); cut(m); day = t.date()
        if u in 'mh': return s.strip(), day, t.time().replace(second=0, microsecond=0), None
    m = re.search(r'(?i)(?<=\s)(?:every\s+(day|week|month|year)|(daily|weekly|monthly|yearly))(?=\s)', s)
    if m: every = {'daily': 'day', 'weekly': 'week', 'monthly': 'month', 'yearly': 'year'}.get((m[2] or '').lower()) or m[1].lower(); cut(m)
    elif re.search(r'(?i)\bbirthday\b', s): every = 'year'
    m = re.search(r'(?i)(?<=\s)(?:at\s+)?' + TIME.replace(r'at\s+(?P<h3>', r'(?<=at\s)(?P<h3>'), s) or re.search(r'(?i)(?<=\s)' + TIME, s)
    if m:
        h = int(m['h'] or m['h2'] or m['h3']); mi = int(m['m'] or m['m2'] or 0)
        if m['ap']: h = h % 12 + (12 if m['ap'].lower() == 'pm' else 0) if 1 <= h <= 12 else 99
        elif m['h3'] and 1 <= h < 7: h += 12   # 'at 5' is the afternoon
        if h < 24: at = dt.time(h, mi); cut(m)
    for rx in (DATE, WORD):
        for m in re.finditer(r'(?i)(?<=\s)' + rx + r'(?=\s)', s):
            if day or not (at or not s[m.end():].strip()): continue   # a day word counts next to a time or at the very end
            g = m.groupdict()
            if (g.get('d') or '').lower() in ('sun', 'sat') and not at and not m[0].lower().startswith('on'): continue   # 'walk in the sun'
            if g.get('dd'):
                try: day = dt.date(now.year, MONTHS.index(g['mm'].lower()) + 1, int(g['dd'])); day = day if day >= now.date() else day.replace(year=now.year + 1)
                except ValueError: continue
            else:
                w = g['d'].lower(); day = now.date()
                if w in ('tomorrow', 'tmrw', 'tmw'): day += dt.timedelta(1)
                elif w == 'tonight': at = at or dt.time(20)
                elif w != 'today': n = next(i for i, d in enumerate(DAYS) if d.startswith(w[:3])); day += dt.timedelta((n - day.weekday()) % 7 or 7)
            cut(m); break
    return re.sub(r'(?i)\s+(at|on)$', '', s.strip()), day, at, every
def moment(day, at, now=None):
    """One point in time for a task. A time without a day is the next time the clock shows it."""
    now = now or dt.datetime.now()
    if not day and not at: return None
    if not day: t = dt.datetime.combine(now.date(), at); return t if t > now else t + dt.timedelta(1)
    return dt.datetime.combine(day, at or dt.time(9))
def clock(t): return t.strftime('%-I:%M ' if t.minute else '%-I ') + ('am' if t.hour < 12 else 'pm')
def say(t, now=None):
    now = now or dt.datetime.now(); n = (t.date() - now.date()).days
    return clock(t) if n == 0 else ('Tomorrow ' if n == 1 else 'Yesterday ' if n == -1 else t.strftime('%a ') if 1 < n < 7 else t.strftime('%-d %b ')) + clock(t)

def ring(name):
    for f in (SOUND + name + '.oga',):
        if os.path.exists(f): spawn('paplay', f)
def notify(title, text, icon, actions=(), done=None, low=False):
    """A note that stays until it is seen, and gets through do not disturb. actions: (id, name)."""
    def run():
        a = ['notify-send', '-a', 'Glassbar', '-i', icon, '-u', 'normal' if low else 'critical']
        for k, n in actions if '--action' in sh('notify-send', '--help') else (): a += ['-A', f'{k}={n}']
        try: return subprocess.run([*a, title, text], capture_output=True, text=True).stdout.strip()
        except OSError: return ''
    bg(run, done and (lambda r: r and done(r)))

EARLY = ((0, 'At the time'), (10, '10 minutes before'), (30, '30 minutes before'), (60, '1 hour before'), (1440, '1 day before')); EVERY = ((None, 'Never'), ('day', 'Every day'), ('week', 'Every week'), ('month', 'Every month'), ('year', 'Every year'))
class Agenda:
    """Keeps events, looks at the clock, tells what is due."""
    def __init__(self, shell):
        self.shell = shell; self.events = [e for e in load('events.json', []) if isinstance(e, dict) and 'text' in e and 'day' in e]; self.told = load('told.json', {}); self.hear = []; self.focus = Focus(self); GLib.timeout_add_seconds(5, self.tick)
    def changed(self): store('events.json', self.events); [f() for f in self.hear]; t = self.shell.table; t.get_visible() and t.chips.fill()
    def on(self, d):
        """Events of one day, whole-day ones first."""
        def hit(e):
            try: a = dt.date.fromisoformat(e['day'])
            except ValueError: return False
            k = e.get('every')
            return d == a or d > a and (k == 'day' or k == 'week' and (d - a).days % 7 == 0 or k == 'month' and d.day == min(a.day, calendar.monthrange(d.year, d.month)[1]) or k == 'year' and d.month == a.month and d.day == min(a.day, calendar.monthrange(d.year, d.month)[1]))
        return sorted((e for e in self.events if hit(e)), key=lambda e: e.get('time') or '')
    def add(self, text, day):
        t, d, at, every = read(text)
        if not t: return None
        d = d or day; self.events.append(dict(text=t, day=d.isoformat(), time=at and at.strftime('%H:%M'), every=every, early=10)); self.changed(); return d
    def drop(self, e): self.events = [x for x in self.events if x is not e]; self.changed()
    def begin(self, e, d): h, m = map(int, (e.get('time') or '09:00').split(':')); return dt.datetime.combine(d, dt.time(h, m))
    def next(self):
        """What comes next today."""
        now = dt.datetime.now(); return next((e for e in self.on(now.date()) if not e.get('time') or self.begin(e, now.date()) > now), None)
    def once(self, key, now):
        """True the first time only, also after a restart."""
        if key in self.told: return False
        self.told = {k: v for k, v in self.told.items() if v > now.timestamp() - 40*86400}; self.told[key] = now.timestamp(); store('told.json', self.told); return True
    def tick(self):
        now = dt.datetime.now(); self.focus.tick()
        for off in (0, 1):
            d = now.date() + dt.timedelta(off)
            for e in self.on(d):
                t = self.begin(e, d); early = dt.timedelta(minutes=e.get('early', 10) if e.get('time') else 1440 if e.get('early') == 1440 else 0)
                if t - early <= now < t + dt.timedelta(hours=10) and self.once(f"{e['text']}|{t.isoformat()}|{e.get('early')}", now):   # also what came due while the computer slept
                    left = round((t - now).total_seconds()/60); when = 'Today' if not e.get('time') and off == 0 else 'Tomorrow' if not e.get('time') else clock(t) + (f', in {left} minutes' if 1 < left < 60 else '' if left <= 1 and left >= -1 else f', it was {-left} minutes ago' if -60 < left < 0 else ''); ring('message-new-instant'); notify(e['text'], when, 'x-office-calendar')
        import exams; exams.tick(self, now); self.shell.table.tick(now); w = self.shell.desk and self.shell.desk.live.get('tasks')
        for i in (w.items if w else ()):
            if i.get('at') and not i['done'] and not i.get('told'):
                try: t = dt.datetime.fromisoformat(i['at'])
                except ValueError: i.pop('at'); continue
                if t <= now: i['told'] = True; w.save(); self.due(w, i, t)
        return True
    def due(self, w, i, t):
        def act(r):
            if i not in w.items: return
            if r == 'done': i['done'] = True
            else: i['at'] = (dt.datetime.now().replace(second=0, microsecond=0) + dt.timedelta(minutes=10)).isoformat(timespec='minutes'); i['told'] = False
            w.save()
        ring('message-new-instant'); notify(i['text'], 'To-do, ' + say(t), 'appointment-soon', (('done', 'Done'), ('later', 'In 10 minutes')), act)
    def options(self, e, popup, ev):
        """Right click or click on an event."""
        m = Gtk.Menu()
        def group(title, key, opts, now):
            it = Gtk.MenuItem(label=title); s = Gtk.Menu(); it.set_submenu(s); m.append(it); first = None
            for v, n in opts: c = Gtk.RadioMenuItem(label=n, group=first); first = first or c; c.set_active(v == now); c.connect('activate', lambda c, v=v: c.get_active() and (e.update({key: v}), GLib.idle_add(lambda: self.changed() and False))); s.append(c)
        group('Remind me', 'early', EARLY if e.get('time') else ((0, 'On the day'), (1440, '1 day before')), e.get('early', 10) if e.get('time') else 1440 if e.get('early') == 1440 else 0); group('Repeat', 'every', EVERY, e.get('every'))
        i = Gtk.MenuItem(label='Remove'); i.connect('activate', lambda _: GLib.idle_add(lambda: self.drop(e) and False)); m.append(i); popup.pop_menu(m, ev)

class Focus:
    """Work, then a break, with do not disturb on while working. Survives a restart."""
    def __init__(self, own):
        self.own = own; self.phase = None; self.end = 0; self.left = 0; self.task = None; self.n = 0; self.was = False; s = load('focus.json', {})
        if s.get('phase'):
            self.phase, self.end, self.left, self.task, self.n, self.was = s['phase'], s.get('end', 0), s.get('left', 0), s.get('task'), s.get('n', 0), s.get('was', False)
            if not self.left and self.end < time.time(): p, self.phase = self.phase, None; self.keep(); p == 'work' and GLib.timeout_add(1500, lambda: self.quiet(self.was) and False)   # it ran out while we were away
        self.beat = 0; self.phase and self.run()
    def keep(self): store('focus.json', dict(phase=self.phase, end=self.end, left=self.left, task=self.task, n=self.n, was=self.was) if self.phase else {})
    def quiet(self, on):
        self.own.shell.notes.set_quiet(on)
    def run(self):
        if not self.beat: self.beat = GLib.timeout_add(1000, self.each)
    def each(self):
        self.tick(); s = self.own.shell; getattr(s, 'status', None) and s.status.tick(); s.cal.get_visible() and s.cal.show_focus()
        if not self.phase: self.beat = 0; return False
        return True
    def length(self): return 60*(cfg['focus'] if self.phase == 'work' else cfg['pause'] if self.n % 4 else cfg['pause']*3)
    def rest(self): return max(0, self.left or self.end - time.time())
    def text(self): s = math.ceil(self.rest()); return f'{s//60}:{s % 60:02}'
    def line(self): return None if not self.phase else ('◔ ' if self.phase == 'work' else '☕ ') + self.text() + (' ❙❙' if self.left else '')
    def show(self): s = self.own.shell; s.status.tick(); s.cal.get_visible() and s.cal.show_focus()
    def start(self, task=None):
        if self.phase != 'work': self.was = self.own.shell.status.muted; self.quiet(True)
        self.phase = 'work'; self.task = task; self.left = 0; self.end = time.time() + 60*cfg['focus']; self.keep(); self.run(); self.show()
    def toggle(self):
        if not self.phase: return self.start(self.task)
        if self.left: self.end = time.time() + self.left; self.left = 0
        else: self.left = max(1, self.rest())
        self.keep(); self.show()
    def stop(self):
        if self.phase == 'work': self.quiet(self.was)
        self.phase = None; self.task = None; self.left = 0; self.keep(); self.show()
    def skip(self): self.left = 0; self.end = time.time(); self.tick(); self.show()
    def tick(self):
        if not self.phase or self.left or time.time() < self.end: return
        if self.phase == 'work':
            self.n += 1; self.phase = 'break'; self.end = time.time() + self.length(); self.quiet(self.was); self.keep(); m = round(self.length()/60)
            ring('complete'); w = self.own.shell.desk.live.get('tasks'); i = next((i for i in w.items if i['text'] == self.task and not i['done']), None) if w and self.task else None
            notify('Time for a break', f'{m} minutes.' + (f' You worked on: {self.task}' if self.task else ''), 'appointment-soon', (('done', 'Task is done'),) if i else (), lambda r: i and (i.update(done=True), w.save()))
        else:
            t = self.task; self.phase = None; self.keep(); ring('complete'); notify('Break is over', 'Ready for the next round?', 'appointment-soon', (('go', 'Start'),), lambda r: self.phase or self.start(t))

class FocusRow(Gtk.Box):
    """The timer in the calendar card."""
    def __init__(self, f):
        super().__init__(spacing=11); self.f = f; cls(self, 'bar'); self.pie = Gtk.DrawingArea(); self.pie.set_size_request(34, 34); self.pie.connect('draw', self.draw_pie); self.a, self.b = label('', 'h'), label('', 'dim', 'small'); self.pack_start(self.pie, False, False, 0); t = box(True, 1, self.a, self.b); t.set_valign(Gtk.Align.CENTER); self.pack_start(t, True, True, 0)
        self.go = btn(sym('media-playback-start', 14), f.toggle, 'round', 'mini'); self.next = btn(sym('media-skip-forward', 14), f.skip, 'round', 'mini'); self.off = btn(sym('window-close', 14), f.stop, 'round', 'mini', tip='Stop')
        for w in (self.next, self.off, self.go): w.set_valign(Gtk.Align.CENTER); self.pack_start(w, False, False, 0); w.show_all(); w.set_no_show_all(True)
        self.show_now()
    def show_now(self):
        f = self.f; on = bool(f.phase); self.a.set_text('Focus' if not on else ('Focus  ' if f.phase == 'work' else 'Break  ') + f.text()); self.b.set_text(f"{cfg['focus']} minutes, then a {cfg['pause']} minute break" if not on else 'Paused' if f.left else f.task or ('Do not disturb is on' if f.phase == 'work' else 'Stand up, look away'))
        self.go.get_child().set_from_icon_name('media-playback-pause-symbolic' if on and not f.left else 'media-playback-start-symbolic', Gtk.IconSize.MENU); self.go.get_child().set_pixel_size(14); self.go.set_tooltip_text('Pause' if on and not f.left else 'Go on' if on else 'Start'); self.next.set_tooltip_text('To the break' if f.phase == 'work' else 'End the break'); self.next.set_visible(on); self.off.set_visible(on); self.pie.queue_draw()
    def draw_pie(self, _, cr):
        from widgets import ACC
        f = self.f; cr.translate(17, 17); cr.set_line_width(3.2); cr.set_line_cap(cairo.LINE_CAP_ROUND); cr.arc(0, 0, 14.5, 0, 7); cr.set_source_rgba(1, 1, 1, .2); cr.stroke(); k = f.rest()/f.length() if f.phase else 0
        if k > .002: cr.arc(0, 0, 14.5, -math.pi/2, -math.pi/2 + 2*math.pi*min(1, k)); cr.set_source_rgb(*(ACC if f.phase == 'work' else (.45, .85, .6))); cr.stroke()
        cr.set_source_rgba(1, 1, 1, .9); cr.set_line_width(1.8); cr.move_to(0, -6); cr.line_to(0, 0); cr.line_to(4.5, 2.5); cr.stroke(); return False
