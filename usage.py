"""Screen time and data (Super+U): how long each app was in front, and how much went over the network. Stays on this PC. Loaded by glassbar.py."""
import ctypes, datetime as dt, os, re, subprocess, time
from gi.repository import Gtk, Gdk, GLib
from __main__ import Card, cfg, cls, label, box, sym, btn, pad, app_img, bg, rounded
import agenda, care

FILE = 'usage.json'; EVERY = 5; IDLE = 180
class _Info(ctypes.Structure): _fields_ = [('window', ctypes.c_ulong), ('state', ctypes.c_int), ('kind', ctypes.c_int), ('since', ctypes.c_ulong), ('idle', ctypes.c_ulong), ('mask', ctypes.c_ulong)]
class Idle:
    """Seconds since the last key or mouse move."""
    def __init__(self):
        try:
            self.x = ctypes.CDLL('libX11.so.6'); self.s = ctypes.CDLL('libXss.so.1'); self.x.XOpenDisplay.restype = ctypes.c_void_p; self.x.XDefaultRootWindow.argtypes = [ctypes.c_void_p]; self.x.XDefaultRootWindow.restype = ctypes.c_ulong; self.s.XScreenSaverAllocInfo.restype = ctypes.POINTER(_Info); self.s.XScreenSaverQueryInfo.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(_Info)]
            self.d = self.x.XOpenDisplay(None); self.i = self.s.XScreenSaverAllocInfo() if self.d else None
        except (OSError, AttributeError): self.d = None
    def __call__(self): return self.i[0].idle/1000 if self.d and self.s.XScreenSaverQueryInfo(self.d, self.x.XDefaultRootWindow(self.d), self.i) else 0
def wires():
    """{network card: [received, sent]}, real ones only: what runs through a VPN or a container passes a real one too."""
    out = {}
    try: lines = open('/proc/net/dev').read().splitlines()[2:]
    except OSError: return out
    for l in lines:
        n, v = l.split(':', 1); n = n.strip(); v = v.split()
        if os.path.exists(f'/sys/class/net/{n}/device'): out[n] = [int(v[0]), int(v[8])]
    return out
def boot():
    try: return open('/proc/sys/kernel/random/boot_id').read().strip()
    except OSError: return ''
def socks():
    """{(own side, other side, pid): [received, sent]} of the open connections of our own programs."""
    try: t = subprocess.run(['ss', '-tinpHO', 'state', 'established'], capture_output=True, text=True, timeout=8).stdout
    except (OSError, subprocess.TimeoutExpired): return {}
    out = {}
    for l in t.splitlines():
        p = re.search(r'pid=(\d+)', l); w = l.split()
        if not p or len(w) < 4 or w[3].startswith(('127.', '[::1]', '[::ffff:127.')): continue
        g = lambda k: int(m[1]) if (m := re.search(k + r':(\d+)', l)) else 0
        out[w[2], w[3], int(p[1])] = [g('bytes_received'), g('bytes_sent')]
    return out
def owner(p, wins):
    """The app a process belongs to: up to the one with a window, or the one the desktop started."""
    own = os.getpid(); name = None
    for _ in range(20):
        if p in wins: return wins[p]
        try: s = open(f'/proc/{p}/stat').read()
        except OSError: return name
        up = int(s[s.rindex(')') + 2:].split()[1]); comm = s[s.index('(') + 1:s.rindex(')')]
        if p in (own, 1, 0) or care.ours(comm): return name or 'bg:' + comm
        name = 'bg:' + care.named(p, comm); p = up
    return name
def long(s): m = int(s//60); return f'{m//60} h {m % 60:02} min' if m >= 60 else f'{m} min' if m else 'Under a minute' if s else '0 min'
def much(b): return f'{b/1e9:.2f} GB' if b >= 1e9 else f'{b/1e6:.0f} MB' if b >= 1e6 else f'{b/1e3:.0f} KB' if b else '0 MB'

class Tracker:
    def __init__(self, shell):
        self.shell = shell; self.all = agenda.load(FILE, {}); self.idle = Idle(); self.at = time.monotonic(); self.n = 0; self.old = None; self.busy = False; self.who = {}; GLib.timeout_add_seconds(EVERY, self.tick)
    def day(self, d=None):
        k = (d or dt.date.today()).isoformat()
        if d and k not in self.all: return {}
        return self.all.setdefault(k, {})
    def tick(self):
        now = time.monotonic(); gone, self.at = now - self.at, now
        if not cfg['track']: self.old = None; return True
        if gone < EVERY*3: self.front(gone)     # else the PC slept
        self.n += 1
        if self.n % 4 == 1 and not self.busy: self.busy = True; w = self.shell.mem.wins(); bg(lambda: (wires(), self.apart(w)), self.wire)
        if self.n % 24 == 0: self.save()
        return True
    def front(self, s):
        w = self.shell.scr.get_active_window()
        if not w or w.is_minimized() or w.is_skip_tasklist() or self.idle() > (IDLE if not w.is_fullscreen() else 3600*3): return     # a film counts, an empty chair does not
        k = self.shell.apps.for_window(w); a = self.day().setdefault('apps', {}); a[k] = round(a.get(k, 0) + s, 1)
    def apart(self, wins):
        """[(app, received, sent)] since the last look. A connection that opened and ended in between is missed, and so is what does not use TCP."""
        now = socks(); old, self.old = self.old, now; out = []
        if old is None: return out
        for k, (r, s) in now.items():
            a, b = old.get(k, (0, 0)); r, s = max(0, r - a), max(0, s - b)
            if r or s: self.who[k[2]] = self.who.get(k[2]) or owner(k[2], wins); out.append((self.who[k[2]] or 'bg:?', r, s))
        self.who = {p: n for p, n in self.who.items() if any(k[2] == p for k in now)}; return out
    def wire(self, r):
        cards, parts = r; self.busy = False; was = self.all.get('_net') or {}; b = boot(); d = self.day().setdefault('net', {}); same = was.get('boot') == b; got = [0, 0]
        for n, v in cards.items():
            o = (was.get('cards') or {}).get(n, [0, 0] if was else v) if same or not was else [0, 0]     # after a start the counters begin at zero, so all of it is new
            for i in (0, 1): got[i] += v[i] - o[i] if v[i] >= o[i] else v[i]
        self.all['_net'] = dict(boot=b, cards=cards); a = d.setdefault('all', [0, 0]); a[0] += got[0]; a[1] += got[1]
        for n, x, y in parts: v = d.setdefault('apps', {}).setdefault(n, [0, 0]); v[0] += x; v[1] += y
    def save(self):
        old = (dt.date.today() - dt.timedelta(62)).isoformat(); self.all = {k: v for k, v in self.all.items() if k == '_net' or k >= old}; agenda.store(FILE, self.all); os.chmod(f'{agenda.CONF}/{FILE}', 0o600)
    def forget(self): self.all = {}; self.old = None; self.save()
    def sum(self, what, days):
        """(total, [(app, value)]) over these days. For data an entry named None is what no app could be found for."""
        t = 0; by = {}
        for d in days:
            v = self.day(d)
            if what == 'time':
                for k, s in v.get('apps', {}).items(): by[k] = by.get(k, 0) + s; t += s
            else:
                n = v.get('net', {}); all_ = sum(n.get('all', (0, 0))); known = {k: sum(x) for k, x in n.get('apps', {}).items()}; t += all_; f = min(1, all_/sum(known.values())) if sum(known.values()) else 1
                for k, s in known.items(): by[k] = by.get(k, 0) + s*f
                by[None] = by.get(None, 0) + max(0, all_ - sum(known.values()))
        return t, sorted(((k, s) for k, s in by.items() if s), key=lambda x: (x[0] is None, -x[1]))

class Usage(Card):
    """Two pages, screen time and data, each with the last seven days and the apps behind them."""
    def __init__(self, shell):
        super().__init__(shell); self.what = 'time'; self.span = 0; self.hits = []; tabs = box(False, 6); tabs.set_homogeneous(True); self.tabs = {}
        for k, n in (('time', 'Screen time'), ('data', 'Data')): self.tabs[k] = btn(label(n, x=.5), lambda k=k: self.turn(k), 'pill'); tabs.pack_start(self.tabs[k], True, True, 0)
        self.big, self.sub = label('', 'clock'), label('', 'dim', 'small'); self.area = Gtk.DrawingArea(); self.area.set_size_request(-1, 104); self.area.connect('draw', self.bars); self.area.add_events(Gdk.EventMask.BUTTON_PRESS_MASK); self.area.connect('button-press-event', self.press)
        spans = box(False, 6); spans.set_homogeneous(True); self.spans = {}
        for k, n in ((0, 'Today'), ('week', '7 days'), ('month', 'This month')): self.spans[k] = btn(label(n, 'small', x=.5), lambda k=k: self.pick(k), 'pill', 'wipe'); spans.pack_start(self.spans[k], True, True, 0)
        self.list = box(True, 9); self.foot = label('', 'dim', 'small', ell=False); self.foot.set_line_wrap(True); self.foot.set_max_width_chars(44); self.add(pad(box(True, 8, tabs, cls(box(True, 6, self.big, self.sub, self.area, spans), 'card'), cls(self.list, 'card'), pad(self.foot, 0, 4, 0, 4)), 10, 10, 10, 10))
    def refresh(self): self.span = 0; self.fill(); GLib.timeout_add_seconds(5, lambda: self.get_visible() and (self.fill() or True))
    def turn(self, k): self.what = k; self.fill()
    def pick(self, k): self.span = k; self.fill()
    def days(self):
        t = dt.date.today(); s = self.span; return [t - dt.timedelta(i) for i in range(7)] if s == 'week' else [t.replace(day=i) for i in range(1, t.day + 1)] if s == 'month' else [t - dt.timedelta(s)]
    def fill(self):
        U = self.shell.usage; say = long if self.what == 'time' else much; days = self.days(); total, l = U.sum(self.what, days); s = self.span
        for d, on in ((self.tabs, self.what), (self.spans, s)):
            for k, w in d.items(): c = w.get_style_context(); (c.add_class if k == on else c.remove_class)('chosen')
        self.big.set_text(say(total)); net = [sum(U.day(d).get('net', {}).get('all', (0, 0))[i] for d in days) for i in (0, 1)]
        when = 'Today' if s == 0 else 'Yesterday' if s == 1 else 'In the last 7 days' if s == 'week' else dt.date.today().strftime('In %B') if s == 'month' else days[0].strftime('%A, %-d %B'); self.sub.set_text(when + (f'  ·  {much(net[0])} down, {much(net[1])} up' if self.what == 'data' else '')); self.week = [U.sum(self.what, [dt.date.today() - dt.timedelta(i)])[0] for i in range(6, -1, -1)]; self.area.queue_draw()
        for c in self.list.get_children(): c.destroy()
        most = max([v for _, v in l] or [1])
        for k, v in l[:6] + ([l[-1]] if len(l) > 6 and l[-1][0] is None else []):
            A = self.shell.apps; n = (k or '').split(':', 1)[-1]; a = A.by_id.get(k) or A.by_id.get(A.by_class.get(n.lower())); name = 'Not traced to an app' if k is None else a.get_display_name() if a else n; row = box(False, 10, app_img(a.get_icon(), 24) if a else sym('system-run' if k else 'network-transmit-receive', 18)); m = box(True, 3, label(name, chars=1), cls(Gtk.ProgressBar(fraction=v/most), 'thin')); m.set_valign(Gtk.Align.CENTER); row.pack_start(m, True, True, 0); row.pack_start(label(say(v), 'dim', 'small', x=1, ell=False), False, False, 0); self.list.pack_start(row, False, False, 0)
        if not l: self.list.pack_start(label('Switched off in the settings' if not cfg['track'] else 'Nothing yet, come back in a while', 'dim'), False, False, 0)
        self.foot.set_text('Counted on this PC only, and never sent anywhere.' if self.what == 'time' else 'The total is exact and includes your home network. The split by app is a good guess: video calls and some browser traffic cannot be traced.'); self.list.show_all(); self.resize(360, 1)
    def bars(self, a, cr):
        from widgets import ACC
        w, h = a.get_allocated_width(), a.get_allocated_height(); k = w/7; top = max(self.week) or 1; self.hits = []; cr.select_font_face('Open Sans', 0, 0); cr.set_font_size(11.5)
        for i, v in enumerate(self.week):
            off = 6 - i; on = self.span == off or self.span == 'week' or self.span == 'month' and off < dt.date.today().day; b = max(4, (h - 26)*v/top); cr.save(); cr.translate(i*k + 7, h - 22 - b); rounded(cr, k - 14, b, 5); cr.restore(); cr.set_source_rgba(*(ACC if on else (1, 1, 1)), 1 if on else .24); cr.fill()
            t = (dt.date.today() - dt.timedelta(off)).strftime('%a'); e = cr.text_extents(t); cr.move_to(i*k + k/2 - e.width/2, h - 5); cr.set_source_rgba(1, 1, 1, .95 if on else .75); cr.show_text(t)
        return False
    def press(self, a, e): self.pick(min(6, max(0, 6 - int(e.x/(a.get_allocated_width()/7))))); return True
