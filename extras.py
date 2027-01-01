"""More glassbar cards: clipboard history, emoji picker, shortcut list, and the calculator behind search. Loaded by glassbar.py."""
import ast, html, json, math, operator, os, re, subprocess, threading, time
import desk
from gi.repository import Gtk, Gdk, GdkPixbuf, GdkX11, Gio, GLib
from __main__ import Popup, Card, cfg, save_cfg, cls, label, box, sym, btn, pad, app_img, ago, bg, sh, spawn

# ---------- calculator ----------
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod, ast.USub: operator.neg, ast.UAdd: operator.pos}
FUN = {n: getattr(math, n) for n in ('sqrt', 'sin', 'cos', 'tan', 'log2', 'exp', 'floor', 'ceil')} | {'log': math.log10, 'ln': math.log, 'abs': abs, 'round': round}
def power(a, b):
    if abs(b) > 400 or abs(a) > 1e60: raise ValueError
    return a**b
def calc(q):
    """The answer to a sum as text, or None when q is not a sum. Only numbers, the operators above and FUN are understood, nothing is executed."""
    t = q.lower().replace('×', '*').replace('÷', '/').replace('^', '**').rstrip('= ').strip()
    if len(t) > 120 or not re.search(r'\d', t) or not re.search(r'[-+*/%(]', t) or re.fullmatch(r'[\d.]+(-[\d.]+)+-?', t) and t.count('-') > 1: return None   # 2026-12-29 is a date
    t = re.sub(r'(?<=\d),(?=\d{3}\b)', '', t); t = re.sub(r'([\d.]+)\s*%\s*of\s+', r'(\1/100)*', t); t = re.sub(r'([\d.]+)\s*%\s*(?=$|[-+*/)])', r'(\1/100)', t)
    def ev(n):
        if isinstance(n, ast.Constant) and type(n.value) in (int, float): return n.value
        if isinstance(n, ast.Name) and n.id in ('pi', 'e'): return getattr(math, n.id)
        if isinstance(n, ast.UnaryOp): return OPS[type(n.op)](ev(n.operand))
        if isinstance(n, ast.BinOp): return power(ev(n.left), ev(n.right)) if isinstance(n.op, ast.Pow) else OPS[type(n.op)](ev(n.left), ev(n.right))
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and len(n.args) == 1 and not n.keywords: return FUN[n.func.id](ev(n.args[0]))
        raise ValueError
    try: v = ev(ast.parse(t, mode='eval').body)
    except (SyntaxError, ValueError, KeyError, TypeError, ZeroDivisionError, OverflowError, RecursionError, MemoryError): return None
    if isinstance(v, complex) or v != v or v in (math.inf, -math.inf): return None
    if isinstance(v, float): v = int(v) if v.is_integer() and abs(v) < 1e15 else float(f'{v:.12g}')
    return str(v) if len(str(v)) < 60 else f'{float(v):.10g}'

# ---------- money ----------
SIGNS = {'$': 'USD', '€': 'EUR', '£': 'GBP', '₦': 'NGN', '¥': 'JPY', '₹': 'INR', 'dollar': 'USD', 'dollars': 'USD', 'euro': 'EUR', 'euros': 'EUR', 'pound': 'GBP', 'pounds': 'GBP', 'naira': 'NGN', 'yen': 'JPY', 'rupees': 'INR', 'rupee': 'INR', 'cedi': 'GHS', 'cedis': 'GHS', 'rand': 'ZAR', 'yuan': 'CNY'}; RATES = {}; RATES_FILE = os.path.join(GLib.get_user_cache_dir(), 'glassbar', 'rates.json')
def money(q):
    """'50 usd to ngn' -> (50.0, 'USD', 'NGN'), else None."""
    c = r'([$€£₦¥₹]|[a-z]{3,7})'; m = re.fullmatch(r'\s*(?:([$€£₦¥₹])\s*)?(\d[\d,]*(?:\.\d+)?)\s*(k|m)?\s*' + c + r'?\s+(?:to|in|into|=)\s+' + c + r'\s*', q.lower())
    if not m or not (m[1] or m[4]): return None
    a, b = ((SIGNS.get(x) or x.upper()) for x in (m[1] or m[4], m[5])); return (float(m[2].replace(',', ''))*{'k': 1e3, 'm': 1e6}.get(m[3], 1), a, b) if len(a) == len(b) == 3 and a != b else None
def rates():
    """Rates of the day, kept for 12 hours. Old ones are better than none. The service only hears that somebody wants the rates."""
    import urllib.request
    if not RATES:
        try: RATES.update(json.load(open(RATES_FILE)))
        except (OSError, ValueError): pass
    if time.time() - RATES.get('got', 0) > 43200:
        try:
            with urllib.request.urlopen('https://open.er-api.com/v6/latest/USD', timeout=8) as r: d = json.load(r)
            if d.get('result') == 'success': RATES.update(rates=d['rates'], of=d['time_last_update_unix'], got=time.time()); os.makedirs(os.path.dirname(RATES_FILE), exist_ok=True); json.dump(RATES, open(RATES_FILE, 'w'))
        except (OSError, ValueError, KeyError): pass
    return RATES.get('rates')
def change(q):
    """(answer, note, plain number) from the rates at hand. None: not a question about money. False: rates are needed first."""
    m = money(q)
    if not m: return None
    r = RATES.get('rates')
    if not r or time.time() - RATES.get('got', 0) > 43200 and time.time() - RATES.get('asked', 0) > 60: return False
    n, a, b = m
    if a not in r or b not in r: return None
    v = n/r[a]*r[b]; s = f'{v:,.2f}' if v >= .1 else f'{v:.4g}'; return f'{n:,.10g} {a} = {s} {b}', time.strftime('Rate of %-d %b, exchangerate-api.com. Enter copies it.', time.localtime(RATES['of'])), s.replace(',', '')

# ---------- typing into the window that was in front ----------
class Typer(Popup):
    """A centered card with a search field that puts something into the window you came from."""
    HINT = ''; W = 460
    def __init__(self, shell):
        super().__init__(shell); self.prev = None; self.entry = Gtk.Entry(placeholder_text=self.HINT); self.entry.connect('changed', lambda *_: self.fill()); self.top = pad(box(False, 12), 9, 12, 9, 16); self.top.pack_start(self.entry, True, True, 0)
    def place(self, X, Y, W, H, w, h): return X + (W - w)//2, Y + int(H*.21)
    def toggle(self):
        if not self.get_visible(): self.prev = self.shell.scr.get_active_window()
        super().toggle()
    def after_show(self): self.entry.grab_focus_without_selecting()
    def insert(self):
        """Paste into the window that had the focus. It is on the clipboard as well, should the window not take it."""
        w = self.prev; self.close_()
        if not w or w.is_skip_tasklist(): return
        if w is not self.shell.scr.get_active_window(): w.activate(GdkX11.x11_get_server_time(self.shell.dock.get_window()))
        def go():
            if self.shell.scr.get_active_window() is w: spawn('xdotool', 'key', '--clearmodifiers', 'shift+Insert')   # terminals understand this one too
            return False
        GLib.timeout_add(220, go)
    def put(self, text):
        for s in (Gdk.SELECTION_CLIPBOARD, Gdk.SELECTION_PRIMARY): Gtk.Clipboard.get(s).set_text(text, -1)

class Clips(Typer):
    """Clipboard history. Lives in memory only and is gone after logout. Passwords that a password manager marks as such are never taken."""
    HINT = 'Search what you copied'; KEEP, PICS = 40, 6; W = 460
    def __init__(self, shell):
        super().__init__(shell); self.items = []; self.shown = []; self.own = 0
        self.top.pack_start(btn(label('Clear', 'dim', 'small'), self.clear, 'tiny', tip='Forget everything except pinned'), False, False, 0)
        self.list = Gtk.ListBox(); self.list.connect('row-activated', lambda _, r: self.pick(r)); self.scr = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER); self.scr.set_size_request(self.W, 380); self.scr.add(self.list)
        foot = pad(box(False, 18, *(label(t, 'dim', 'small') for t in ('Enter: paste', 'Ctrl+P: pin', 'Delete: forget', 'Esc: close'))), 7, 16, 8, 16)
        self.add(box(True, 0, self.top, cls(Gtk.Box(), 'line'), pad(self.scr, 6, 6, 6, 6), cls(Gtk.Box(), 'line'), foot))
        self.cb = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD); self.cb.connect('owner-change', self.changed)
    def changed(self, cb, e):
        if time.monotonic() - self.own < .5 or e.reason != Gdk.OwnerChange.NEW_OWNER: return   # ours, or the owner just went away
        def kinds(_, d):   # not request_targets(): PyGObject crashes in it when the owner is gone
            ok, atoms = d.get_targets() if d.get_length() > 0 else (False, None); names = {a.name() for a in atoms} if ok and atoms else set()
            if not names or 'x-kde-passwordManagerHint' in names: return
            if names & {'UTF8_STRING', 'text/plain;charset=utf-8', 'STRING', 'text/plain'}: cb.request_text(lambda _, t: self.keep(text=t))
            elif any(n.startswith('image/') for n in names): cb.request_image(lambda _, p: p and self.keep(pic=p))
        cb.request_contents(Gdk.Atom.intern('TARGETS', False), kinds)
    def keep(self, text=None, pic=None):
        if pic is None and (not text or not text.strip() or len(text) > 200000): return
        if text is not None:
            old = next((i for i in self.items if i.get('text') == text), None); old and self.items.remove(old); self.items.insert(0, dict(text=text, at=time.time(), pin=bool(old and old['pin'])))
        else:
            k = min(150/pic.get_width(), 72/pic.get_height(), 1); th = pic.scale_simple(max(1, int(pic.get_width()*k)), max(1, int(pic.get_height()*k)), GdkPixbuf.InterpType.BILINEAR); self.items.insert(0, dict(pic=pic, thumb=th, at=time.time(), pin=False))
        pics = [i for i in self.items if 'pic' in i and not i['pin']]; loose = [i for i in self.items if not i['pin']]; drop = [id(i) for i in pics[self.PICS:] + loose[self.KEEP:]]
        self.items = [i for i in self.items if id(i) not in drop]
        if self.get_visible(): self.fill()
    def refresh(self): self.entry.set_text(''); self.fill()
    def fill(self, at=0):
        for c in self.list.get_children(): c.destroy()
        q = self.entry.get_text().strip().lower(); self.shown = sorted((i for i in self.items if not q or q in i.get('text', 'image picture').lower()), key=lambda i: not i['pin'])
        for i in self.shown:
            if 'pic' in i: w = Gtk.Image.new_from_pixbuf(i['thumb']); w.set_halign(Gtk.Align.START); info = f"Image {i['pic'].get_width()} × {i['pic'].get_height()}"
            else:
                t = i['text'].strip(); n = t.count('\n') + 1; w = label('\n'.join(l[:200] for l in t.split('\n')[:2])); info = f'{n} lines' if n > 2 else ''
            m = box(True, 2, w, label('  ·  '.join(x for x in (info, ago(i['at'])) if x), 'dim', 'small')); b = box(False, 4); b.pack_start(m, True, True, 0)
            pin = btn(sym('view-pin', 13), lambda i=i: self.pin(i), 'tiny', tip='Unpin' if i['pin'] else 'Pin to the top'); pin.set_opacity(1 if i['pin'] else .35); b.pack_start(pin, False, False, 0); x = btn(sym('window-close', 12), lambda i=i: self.forget(i), 'tiny', tip='Forget'); x.set_opacity(.6); b.pack_start(x, False, False, 0)
            for z in (pin, x): z.set_valign(Gtk.Align.CENTER)
            r = Gtk.ListBoxRow(); r.add(b); r.item = i; self.list.add(r)
        if not self.shown: r = Gtk.ListBoxRow(selectable=False, activatable=False); r.add(pad(label('Nothing found' if q else 'Copy something and it shows up here', 'dim', x=.5), 30, 0, 30, 0)); r.item = None; self.list.add(r)
        self.list.show_all(); self.select(at)
    def select(self, n):
        if not self.shown: return
        r = self.list.get_row_at_index(max(0, min(n, len(self.shown) - 1))); self.list.select_row(r)
        def see():
            a = r.get_allocation(); r.get_parent() and self.scr.get_vadjustment().clamp_page(a.y, a.y + a.height); return False
        GLib.idle_add(see)
    def now(self): r = self.list.get_selected_row(); return r.get_index() if r else 0
    def pin(self, i): i['pin'] = not i['pin']; self.fill()
    def forget(self, i): n = self.now(); self.items = [x for x in self.items if x is not i]; self.fill(n)
    def clear(self): self.items = [i for i in self.items if i['pin']]; self.fill()
    def pick(self, r):
        if not r or not r.item: return
        i = r.item; self.own = time.monotonic()
        if 'pic' in i: self.cb.set_image(i['pic'])
        else: self.put(i['text'])
        self.items.remove(i); self.items.insert(0, i); self.insert()
    def key(self, w, e):
        if super().key(w, e): return True
        k = e.keyval; r = self.list.get_selected_row()
        if k in (Gdk.KEY_Down, Gdk.KEY_Up): self.select(self.now() + (1 if k == Gdk.KEY_Down else -1)); return True
        if k in (Gdk.KEY_Return, Gdk.KEY_KP_Enter): self.pick(r); return True
        if k == Gdk.KEY_Delete and r and r.item and self.entry.get_position() == len(self.entry.get_text()): self.forget(r.item); return True
        if k == Gdk.KEY_p and e.state & Gdk.ModifierType.CONTROL_MASK and r and r.item: self.pin(r.item); return True
        return False

class Emoji(Typer):
    """All emoji by group, with search and the ones used last."""
    HINT = 'Search emoji'; COLS = 10; FILE = '/usr/share/unicode/emoji/emoji-test.txt'
    TABS = (('recent', '🕘', 'Recent'), ('Smileys & Emotion', '😀', 'Smileys'), ('People & Body', '👋', 'People'), ('Animals & Nature', '🐻', 'Animals and nature'), ('Food & Drink', '🍔', 'Food'), ('Travel & Places', '🚗', 'Travel'), ('Activities', '⚽', 'Activities'), ('Objects', '💡', 'Objects'), ('Symbols', '❤️', 'Symbols'), ('Flags', '🏁', 'Flags'))
    def __init__(self, shell):
        super().__init__(shell); self.all = []; self.tab = 'recent'; self.cells = []; self.sel = 0; self.mouse = None; self.tabs = {}; row = box(False, 0); row.set_homogeneous(True)
        for k, ic, tip in self.TABS: self.tabs[k] = btn(label(ic, x=.5, ell=False), lambda k=k: self.show_tab(k), 'emotab', tip=tip); row.pack_start(self.tabs[k], True, True, 0)
        self.grid = Gtk.Grid(column_homogeneous=True); self.scr = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER); self.scr.set_size_request(self.W, 300); hold = box(True, 0, self.grid); self.scr.add(hold); self.name = label('', 'dim', 'small')
        self.add(box(True, 0, self.top, pad(row, 0, 8, 4, 8), cls(Gtk.Box(), 'line'), pad(self.scr, 6, 6, 6, 8), cls(Gtk.Box(), 'line'), pad(self.name, 7, 16, 8, 16)))
    def load(self):
        g = s = ''
        try:
            with open(self.FILE, encoding='utf8') as f:
                for l in f:
                    if l.startswith('# group: '): g = l[9:].strip()
                    elif l.startswith('# subgroup: '): s = l[12:].strip().replace('-', ' ')
                    elif '; fully-qualified' in l and 'skin tone' not in l:
                        ch, _, n = l.split('# ', 1)[1].strip().split(' ', 2); self.all.append((ch, n, g, s))
        except OSError: pass
    def refresh(self):
        if not self.all: self.load()
        self.mouse = tuple(map(float, Gdk.Display.get_default().get_default_seat().get_pointer().get_position()[1:])); self.tab = 'recent' if cfg.get('emoji') else 'Smileys & Emotion'; self.entry.set_text(''); self.fill()
    def show_tab(self, k): self.tab = k; self.entry.set_text(''); self.fill(); self.entry.grab_focus_without_selecting()
    def fill(self):
        for c in self.grid.get_children(): c.destroy()
        q = self.entry.get_text().strip().lower().split(); names = {x[0]: x for x in self.all}
        if q: hits = sorted((x for x in self.all if all(w in x[1] or w in x[3] for w in q)), key=lambda x: (x[1] != ' '.join(q), not x[1].startswith(q[0]), not all(w in x[1] for w in q)))[:120]
        elif self.tab == 'recent': hits = [names[c] for c in cfg.get('emoji', []) if c in names]
        else: hits = [x for x in self.all if x[2] == self.tab]
        for k, b in self.tabs.items(): c = b.get_style_context(); (c.add_class if k == self.tab and not q else c.remove_class)('on')
        self.cells = []
        for n, x in enumerate(hits):
            b = btn(label(x[0], x=.5, ell=False), lambda x=x: self.pick(x), 'emo'); b.x = x; b.connect('enter-notify-event', self.hover, n); self.grid.attach(b, n % self.COLS, n//self.COLS, 1, 1); self.cells.append(b)
        for n in range(len(hits), self.COLS): self.grid.attach(Gtk.Box(), n, 0, 1, 1)   # keeps ten columns
        self.grid.show_all(); self.scr.get_vadjustment().set_value(0); self.name.set_text('Nothing found' if q else 'Emoji you use show up here'); self.select(0)
    def hover(self, _, e, n):   # only a mouse that moved counts, not the card opening or scrolling under it
        if self.mouse and self.mouse != (e.x_root, e.y_root): self.select(n, False)
        self.mouse = (e.x_root, e.y_root); return False
    def select(self, n, see=True):
        if not self.cells: return
        self.cells[min(self.sel, len(self.cells) - 1)].get_style_context().remove_class('on'); self.sel = max(0, min(n, len(self.cells) - 1)); b = self.cells[self.sel]; b.get_style_context().add_class('on'); self.name.set_text(b.x[1].capitalize())
        def look(): a = b.get_allocation(); b.get_parent() and self.scr.get_vadjustment().clamp_page(a.y, a.y + a.height); return False
        if see: GLib.idle_add(look)
    def pick(self, x): cfg['emoji'] = ([x[0]] + [c for c in cfg.get('emoji', []) if c != x[0]])[:40]; save_cfg(); self.shell.clips.own = time.monotonic(); self.put(x[0]); self.insert()
    def key(self, w, e):
        if super().key(w, e): return True
        k = e.keyval; d = {Gdk.KEY_Left: -1, Gdk.KEY_Right: 1, Gdk.KEY_Up: -self.COLS, Gdk.KEY_Down: self.COLS}.get(k)
        if d: self.select(self.sel + d); return True
        if k in (Gdk.KEY_Return, Gdk.KEY_KP_Enter): self.cells and self.pick(self.cells[self.sel].x); return True
        if k in (Gdk.KEY_Tab, Gdk.KEY_ISO_Left_Tab): ks = [t[0] for t in self.TABS]; self.show_tab(ks[(ks.index(self.tab) + (1 if k == Gdk.KEY_Tab else -1)) % len(ks)]); return True
        return False

# ---------- shortcuts ----------
class Keys(Popup):
    """Every shortcut on one card."""
    SETS = (('Glassbar', (('Super', 'Start menu'), ('Super Space', 'Search, also inside files'), ('Super V', 'Clipboard history'), ('Super .', 'Emoji'), ('Super N', 'Notifications'), ('Super A', 'Quick settings'), ('Super M', 'Memory, close heavy apps'), ('Super Shift M', 'Heat, slow an app down'), ('Super U', 'Screen time and data'), ('Super C', 'Timetable and exams'), ('Super 1 … 9', 'Open or switch to a dock app'), ('Super B', 'Backgrounds'), ('Super Shift B', 'Next background'), ('Super /', 'This list'))),
            ('Windows', (('Super Tab', 'All windows'), ('Alt Tab', 'Switch app'), ('Alt `', 'Next window of the same app'), ('Super Z', 'Tiles for the window in front'), ('Super Shift Z', 'Tile all windows'), ('Super S', 'Saved layouts'), ('Super ←  →', 'Half of the screen'), ('Super ↑', 'Full size'), ('Super ↓', 'Minimize'), ('Super D', 'Show the desktop'), ('Wheel on a dock icon', 'Go through its windows'), ('Middle-click a dock icon', 'New window'))),
            ('Apps and system', (('Super E', 'Files'), ('Super T', 'Terminal'), ('Super W', 'Browser'), ('Super R', 'Run a command'), ('Super P', 'Displays'), ('Super L', 'Lock'), ('Print', 'Picture, text or colour from the screen'), ('Super Shift R', 'Record the screen'), ('Super Shift F', 'Focus timer'), ('Super Shift S', 'Study mode'), ('Super H', 'Hold and speak instead of typing'), ('Super Shift V', 'Text shortcuts like ;mail'), ('Space', 'Look at a file in Thunar'))))
    # the desktops' own keys, where they are others. None: it has none
    OWN = {'CINNAMON': {'Super ↑': ('Super ↑', 'Upper half'), 'Super ↓': ('Super ↓', 'Lower half'), 'Super T': ('Ctrl Alt T', 'Terminal'), 'Super W': None, 'Super R': ('Alt F2', 'Run a command'), 'Super L': ('Ctrl Alt L', 'Lock'), 'Space': None},
        'GNOME': {'Super E': None, 'Super T': ('Ctrl Alt T', 'Terminal'), 'Super W': None, 'Super R': ('Alt F2', 'Run a command'), 'Super P': None, 'Super ↓': ('Super ↓', 'Normal size'), 'Space': None},
        'KDE': {'Super T': ('Ctrl Alt T', 'Terminal'), 'Super W': None, 'Super R': ('Alt F2', 'Run a command'), 'Super ↑': ('Super ↑', 'Upper half'), 'Super ↓': ('Super ↓', 'Lower half'), 'Space': None},
        'MATE': {'Super E': None, 'Super T': ('Ctrl Alt T', 'Terminal'), 'Super W': None, 'Super R': ('Alt F2', 'Run a command'), 'Super P': None, 'Super L': ('Ctrl Alt L', 'Lock'), 'Super ↑': None, 'Super ↓': None, 'Super D': ('Ctrl Alt D', 'Show the desktop'), 'Space': None},
        'LXQT': {'Super T': ('Ctrl Alt T', 'Terminal'), 'Super W': None, 'Super R': ('Alt F2', 'Run a command'), 'Super P': None, 'Super ↑': None, 'Super ↓': None, 'Super L': ('Ctrl Alt L', 'Lock'), 'Space': None}}
    OWN['BUDGIE'] = OWN['GNOME']
    def __init__(self, shell):
        super().__init__(shell); cols = box(False, 34)
        for t, ks in self.SETS:
            if desk.KIND in self.OWN: ks = [x for k in ks if (x := self.OWN[desk.KIND].get(k[0], k))]
            g = Gtk.Grid(row_spacing=9, column_spacing=14)
            for n, (k, d) in enumerate(ks):
                caps = box(False, 4, *(cls(label(c, 'small', x=.5, ell=False), 'cap') for c in (k.split() if k.split()[0] in ('Super', 'Alt', 'Ctrl', 'Print') and '…' not in k else [k] if '…' not in k else ['Super', '1 … 9']))); g.attach(caps, 0, n, 1, 1); g.attach(label(d, 'dim', ell=False), 1, n, 1, 1)
            cols.pack_start(box(True, 12, label(t, 'h'), g), False, False, 0)
        self.add(pad(box(True, 18, label('Shortcuts', 'wday'), cols), 22, 28, 26, 28))
    def refresh(self): pass
    def place(self, X, Y, W, H, w, h): return X + (W - w)//2, Y + (H - h)//2
