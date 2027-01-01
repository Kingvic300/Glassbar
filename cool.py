"""Heat (Super+Shift+M): which apps keep the CPU busy, a button that slows one down, and a cool mode for the whole PC. Loaded by glassbar.py."""
import json, os, time
from gi.repository import Gtk, GLib
from __main__ import Card, cfg, save_cfg, cls, label, box, sym, btn, pad, app_img, bg, spawn, profile
import agenda, care

CORES = os.cpu_count() or 1; HZ = os.sysconf('SC_CLK_TCK'); KEEP = os.path.join(GLib.get_user_runtime_dir(), 'glassbar-slow.json')
def sensor():
    d = '/sys/class/hwmon'
    for h in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        try:
            if open(f'{d}/{h}/name').read().strip() in ('coretemp', 'k10temp') and os.path.exists(f'{d}/{h}/temp1_input'): return f'{d}/{h}/temp1_input'
        except OSError: pass
ZONE = sensor()
def heat():
    try: return int(open(ZONE).read())/1000
    except (OSError, TypeError, ValueError): return None
def ticks(pids):
    n = {}
    for p in pids:
        try: s = open(f'/proc/{p}/stat').read(); f = s[s.rindex(')') + 2:].split(); n[p] = int(f[11]) + int(f[12])
        except (OSError, ValueError): pass
    return n
def total():
    with open('/proc/stat') as f: n = [int(x) for x in f.readline().split()[1:9]]
    return sum(n) - n[3] - n[4], sum(n)
def busy(wins, secs=1):
    """(share of all, [(share, key of the app or None, name, pids)]), the busiest first. 1.0 is the whole CPU. Takes a second."""
    l = care.heavy(wins); every = [p for x in l for p in x[3]]; a, ta = ticks(every), total(); time.sleep(secs); b, tb = ticks(every), total(); span = max(1, tb[1] - ta[1])
    out = [(sum(max(0, b[p] - a[p]) for p in pids if p in a and p in b)/span, key, name or care.named(pids[0], '?'), pids) for _, key, name, pids in l]
    return (tb[0] - ta[0])/span, sorted(out, key=lambda x: -x[0])
def hold(pids, few):
    """Give these programs one core only, or all of them again. Works on what is running, needs no password, and leaves nothing behind."""
    want = {CORES - 1} if few else set(range(CORES))
    for p in pids:
        try:
            for t in os.listdir(f'/proc/{p}/task'):
                try: os.sched_getaffinity(int(t)) == want or os.sched_setaffinity(int(t), want)
                except (OSError, ValueError): pass
        except OSError: pass

class Cooler:
    """Keeps the slowed apps slow, also their new processes, and says a word when the PC gets hot."""
    def __init__(self, shell):
        self.shell = shell; self.hot = 0; self.last = 0
        try: self.slow = set(json.load(open(KEEP)))     # glassbar was restarted, the apps were not
        except (OSError, ValueError, TypeError): self.slow = set()
        GLib.timeout_add_seconds(5, self.look)
    def id(self, x): return x[1] or 'bg:' + x[2]
    def keep(self):
        try:
            if self.slow: open(KEEP, 'w').write(json.dumps(sorted(self.slow)))
            elif os.path.exists(KEEP): os.remove(KEEP)
        except OSError: pass
    def set(self, x, on):
        i = self.id(x); (self.slow.add if on else self.slow.discard)(i); self.keep(); hold(x[3], on)
        if on and CORES < 2: agenda.notify('This PC has one core', 'It cannot slow one app alone.', 'dialog-information', low=True)
    def free(self):
        """All at full speed again, before glassbar ends."""
        if self.slow: w = self.shell.mem.wins(); [hold(p, False) for _, k, n, p in care.heavy(w) if (k or 'bg:' + (n or care.named(p[0], '?'))) in self.slow]; self.slow = set(); self.keep()
    def look(self):
        if self.slow:
            w = self.shell.mem.wins(); was = set(self.slow)
            def again():
                l = [(k or 'bg:' + (n or care.named(p[0], '?')), p) for _, k, n, p in care.heavy(w)]; [hold(p, True) for i, p in l if i in was and i in self.slow]; return {i for i, _ in l}
            def gone(here):     # closed: opens at full speed next time
                if was - here: self.slow -= was - here; self.keep()
            bg(again, gone)
        t = heat(); self.hot = self.hot + 1 if t and t >= cfg['hot_at'] else 0
        if self.hot >= 8 and cfg['heat_warn'] and time.time() - self.last > 1200: self.last = time.time(); w = self.shell.mem.wins(); bg(lambda: busy(w), lambda r: self.tell(t, r))     # 40 seconds long, not one short jump
        return True
    def called(self, x): a = self.shell.apps.by_id.get(x[1]) if x[1] else None; return a.get_display_name() if a else x[2]
    def tell(self, t, r):
        x = next((x for x in r[1] if self.id(x) not in self.slow), None); x = x if x and x[0] > .1 else None
        def act(a):
            if a == 'slow': self.set(x, True)
            else: self.shell.heat.get_visible() or self.shell.heat.toggle()
        agenda.notify(f'The PC is hot, {round(t)}°', f'{self.called(x)} uses {round(x[0]*100)}% of the CPU.' if x else 'Many things run at once.', 'dialog-warning', ((('slow', 'Slow it down'),) if x else ()) + (('show', 'Show apps'),), act, low=True)
    # ---- the whole PC
    def mode(self, on, done=None):
        def go():
            was = profile()
            if on: return was if was != 'power-saver' and self.shell.care.mode('power-saver') else None
            self.shell.care.mode(cfg['cool_from'] or 'balanced')
        def then(was):
            cfg['cool_from'] = was if on else None; save_cfg(); done and done()
        bg(go, then)

class Cool(Card):
    """Temperature, cool mode, and the busiest apps with a button each."""
    def __init__(self, shell):
        super().__init__(shell); self.seen = None; self.big, self.of, self.sub = label('', 'clock'), label('', 'dim', 'small', x=1, ell=False), label('', 'dim', 'small', x=1, ell=False); self.bar = cls(Gtk.ProgressBar(), 'fat')
        side = box(True, 1, self.of, self.sub); side.set_valign(Gtk.Align.CENTER); top = box(False, 8); top.pack_start(self.big, True, True, 0); top.pack_start(side, False, False, 0)
        self.sw = care.switch(False, lambda on: shell.cooler.mode(on)); m = cls(box(False, 8), 'card'); m.pack_start(box(True, 1, label('Cool mode', 'h'), label('Less heat and noise, a bit slower', 'dim', 'small', chars=1)), True, True, 0); m.pack_start(self.sw, False, False, 0)
        self.list = box(True, 9); b = pad(box(True, 8, cls(box(True, 8, top, self.bar), 'card'), m, cls(self.list, 'card')), 10, 10, 10, 10); b.pack_start(btn(label('Memory', x=.5), lambda: shell.toggle_from(shell.mem), 'pill'), False, False, 0); self.add(b)
    def refresh(self):
        self.of.set_text('Measuring…'); t = heat(); self.big.set_text(f'{round(t)}°' if t else '–'); bg(profile, lambda p: self.sw.put(p == 'power-saver')); self.read(); GLib.timeout_add(2500, lambda: self.get_visible() and (self.read() or True))
    def read(self): w = self.shell.mem.wins(); bg(lambda: busy(w), self.show_it)
    def show_it(self, r):
        if not self.get_visible(): return
        all_, l = r; t = heat(); hot = bool(t and t >= cfg['hot_at']); self.big.set_text(f'{round(t)}°' if t else '–'); self.of.set_text(f'CPU {round(all_*100)}%'); self.sub.set_text('Hot' if hot else 'Warm' if t and t > 70 else 'Cool' if t else 'No sensor'); self.bar.set_fraction(min(1, (t or 0)/100)); c = self.bar.get_style_context(); (c.add_class if hot else c.remove_class)('low')
        for c in self.list.get_children(): c.destroy()
        C = self.shell.cooler; l = [x for x in l if x[0] > .01 or C.id(x) in C.slow][:6]; most = max([x[0] for x in l] or [1]) or 1; rest = all_ - sum(x[0] for x in r[1])
        for x in l:
            share, key, name, pids = x; A = self.shell.apps; a = A.by_id.get(key or name.lower()) or A.by_id.get(A.by_class.get(name.lower())); slow = C.id(x) in C.slow; row = box(False, 10, app_img(a.get_icon(), 24) if a else sym('system-run', 18)); m = box(True, 3, label(a.get_display_name() if a else name, chars=1), label('Held to one core', 'dim', 'small') if slow else cls(Gtk.ProgressBar(fraction=share/most), 'thin')); m.set_valign(Gtk.Align.CENTER)
            row.pack_start(m, True, True, 0); s = label(f'{round(share*100)}%', 'dim', 'small', x=1, ell=False); s.set_size_request(34, -1); row.pack_start(s, False, False, 0); k = btn(label('Full speed' if slow else 'Slow down', 'small', ell=False), lambda x=x, slow=slow: (C.set(x, not slow), self.show_it(r)), 'pill', 'wipe', *(['chosen'] if slow else [])); k.set_valign(Gtk.Align.CENTER); row.pack_start(k, False, False, 0); self.list.pack_start(row, False, False, 0)
        if rest > .03: row = box(False, 10, sym('emblem-system', 18)); row.pack_start(label('The system itself', 'dim', chars=1), True, True, 0); row.pack_start(label(f'{round(rest*100)}%', 'dim', 'small', x=1, ell=False), False, False, 0); self.list.pack_start(row, False, False, 0)
        if not self.list.get_children(): self.list.pack_start(label('Nothing keeps the CPU busy', 'dim'), False, False, 0)
        self.list.show_all(); self.resize(360, 1)
