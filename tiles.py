"""Window tiles: a card of layouts (Super+Z), the same card when a window is dragged to the top, and the choice of what fills the empty places. Loaded by glassbar.py."""
import math, re, shutil, time
import cairo
from gi.repository import Gtk, Gdk, GdkX11, GLib, Wnck
from __main__ import Glass, Popup, Scene, cfg, cls, label, box, btn, pad, app_img, rounded, sh, screen_size

GAP = 8; T = 1/3
LAYOUTS = (   # places as parts of the screen: x, y, width, height
    ((0, 0, .5, 1), (.5, 0, .5, 1)),
    ((0, 0, .64, 1), (.64, 0, .36, 1)),
    ((0, 0, .5, 1), (.5, 0, .5, .5), (.5, .5, .5, .5)),
    ((0, 0, .5, .5), (.5, 0, .5, .5), (0, .5, .5, .5), (.5, .5, .5, .5)),
    ((0, 0, T, 1), (T, 0, T, 1), (2*T, 0, T, 1)),
    ((0, 0, .25, 1), (.25, 0, .5, 1), (.75, 0, .25, 1)))
FULL = (0, 0, 1, 1)

def grid(n):
    """Even places for n windows. A last row that is not full stretches."""
    if n < 2: return [FULL]
    if n <= 4: return list(LAYOUTS[{2: 0, 3: 2, 4: 3}[n]])
    rows = 2 if n <= 8 else 3; out = []; left = n
    for r in range(rows):
        c = math.ceil(left/(rows - r)); left -= c; out += [(i/c, r/rows, 1/c, 1/rows) for i in range(c)]
    return out

class Board(Gtk.DrawingArea):
    """One layout as a small picture. on: the place that is lit."""
    W, H = 118, 72
    def __init__(self, zones): super().__init__(); self.zones = zones; self.on = None; self.set_size_request(self.W, self.H); self.connect('draw', self.paint)
    def cell(self, z): g = 2; return z[0]*self.W + g, z[1]*self.H + g, z[2]*self.W - 2*g, z[3]*self.H - 2*g
    def paint(self, _, cr):
        from widgets import ACC
        for i, z in enumerate(self.zones):
            x, y, w, h = self.cell(z); cr.save(); cr.translate(x + .5, y + .5); rounded(cr, w - 1, h - 1, 7); cr.restore(); lit = i == self.on
            cr.set_source_rgba(*(ACC if lit else (1, 1, 1)), .95 if lit else .17); cr.fill_preserve(); cr.set_source_rgba(1, 1, 1, .6 if lit else .30); cr.set_line_width(1); cr.stroke()
        return False
    def hit(self, px, py):
        for i, z in enumerate(self.zones):
            if z[0]*self.W <= px < (z[0] + z[2])*self.W and z[1]*self.H <= py < (z[1] + z[3])*self.H: return i
        return None

class Row(Gtk.Box):
    """All layouts beside each other, with one lit place among them."""
    def __init__(self, said=lambda z: None, go=None):
        super().__init__(spacing=16); self.said = said; self.at = None; self.boards = [Board(l) for l in LAYOUTS]; self.flat = [(b, i) for b in self.boards for i in range(len(b.zones))]
        for b in self.boards:
            self.pack_start(b, False, False, 0); b.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
            if go: b.connect('leave-notify-event', lambda *_: self.light()); b.connect('motion-notify-event', lambda _, v, b=b: self.light(b, b.hit(v.x, v.y))); b.connect('button-release-event', lambda _, v, b=b: v.button == 1 and b.hit(v.x, v.y) is not None and go(b.zones, b.hit(v.x, v.y)))
    def light(self, b=None, i=None):
        at = (b, i) if b and i is not None else None
        if at == self.at: return False
        self.at = at
        for x in self.boards: x.on = i if at and x is b else None; x.queue_draw()
        self.said(at and b.zones[i]); return False
    def step(self, n): i = self.flat.index(self.at) if self.at else (-1 if n > 0 else 0); self.light(*self.flat[(i + n) % len(self.flat)])
    def under(self, px, py):
        """Light the place below this point of the screen."""
        for b in self.boards:
            _, ox, oy = b.get_window().get_origin(); i = b.hit(px - ox, py - oy)   # a drawing area has a window of its own
            if i is not None: return self.light(b, i)
        self.light()

class Ghost(Gtk.Window):
    """Shows on the screen where the window will go. The mouse goes through it."""
    def __init__(self):
        super().__init__(type=Gtk.WindowType.POPUP); self.set_app_paintable(True); v = self.get_screen().get_rgba_visual(); v and self.set_visual(v); self.hole = self.to = None; self.timer = 0; self.connect('draw', self.paint); self.realize(); self.input_shape_combine_region(cairo.Region())
    def paint(self, _, cr):
        from widgets import ACC
        w, h = self.get_allocated_width(), self.get_allocated_height(); cr.set_operator(cairo.OPERATOR_SOURCE); cr.set_source_rgba(0, 0, 0, 0); cr.paint(); cr.set_operator(cairo.OPERATOR_OVER)
        cr.translate(1.5, 1.5); rounded(cr, w - 3, h - 3, 14); cr.set_source_rgba(*ACC, .26); cr.fill_preserve(); cr.set_source_rgba(1, 1, 1, .75); cr.set_line_width(2); cr.stroke()
        if self.hole: x, y = self.at; cr.identity_matrix(); cr.translate(self.hole[0] - x, self.hole[1] - y); rounded(cr, self.hole[2], self.hole[3], 20); cr.set_operator(cairo.OPERATOR_CLEAR); cr.fill()   # it lies above everything, so leave the card free
        return False
    def over(self, r, hole=None):
        """Glide to this place. None takes it away."""
        if not r: self.to = None; return self.hide()
        new = not self.get_visible(); self.hole, self.to = hole, r; self.start, self.t0 = (tuple(v + d for v, d in zip(r, (24, 24, -48, -48))) if new else self.now), time.monotonic(); self.step()
        if new: self.show()
        if not self.timer: self.timer = GLib.timeout_add(16, self.step)
    def step(self):
        if not self.to: self.timer = 0; return False
        k = min(1, (time.monotonic() - self.t0)/.16); e = 1 - (1 - k)**3; self.now = tuple(round(a + (b - a)*e) for a, b in zip(self.start, self.to)); self.at = self.now[:2]
        self.move(*self.now[:2]); self.resize(*self.now[2:]); self.queue_draw()
        if k == 1: self.timer = 0
        return k < 1

class Tiles(Popup):
    """Super+Z: pick a place for the window in front."""
    def __init__(self, shell):
        super().__init__(shell); self.win = None; self.row = Row(self.show_at, self.go); self.who = box(False, 9); self.back_b = btn(label('Put back', ell=False), lambda: (self.close_(), shell.tiler.undo()), 'pill', tip='Windows go where they were before'); self.all_b = btn(label('Tile all', ell=False), lambda: (self.close_(), shell.tiler.all()), 'pill', tip='Every open window gets a place')
        top = box(False, 9); top.pack_start(self.who, True, True, 0); top.pack_start(self.back_b, False, False, 0); top.pack_start(self.all_b, False, False, 0); self.add(pad(box(True, 16, top, self.row), 16, 20, 20, 20))
    def refresh(self):
        t = self.shell.tiler; self.win = t.front(); self.row.light()
        for c in self.who.get_children(): c.destroy()
        if self.win: a = self.shell.apps.by_id.get(self.shell.apps.for_window(self.win)); self.who.pack_start(app_img(a.get_icon(), 22) if a else Gtk.Image.new_from_pixbuf(self.win.get_mini_icon()), False, False, 0)
        self.who.pack_start(label(self.win.get_name() if self.win else 'Open a window first', 'h', chars=1), True, True, 0); self.back_b.set_sensitive(bool(t.old)); self.all_b.set_sensitive(bool(t.windows())); self.row.set_sensitive(bool(self.win))
    def place(self, X, Y, W, H, w, h): return X + (W - w)//2, Y + 14
    def show_at(self, z):
        a = self.get_allocation(); self.shell.tiler.ghost.over(z and self.win and self.get_visible() and self.shell.tiler.rect(z), (*self.get_position(), a.width, a.height))
    def go(self, zones, i): w = self.win; self.close_(); w and self.shell.tiler.start(w, zones, i); return True
    def close_(self): self.row.light(); self.shell.tiler.ghost.over(None); super().close_()
    def key(self, w, e):
        k = Gdk.keyval_to_lower(e.keyval)
        if k in (Gdk.KEY_Right, Gdk.KEY_Tab, Gdk.KEY_Down): self.row.step(1)
        elif k in (Gdk.KEY_Left, Gdk.KEY_ISO_Left_Tab, Gdk.KEY_Up): self.row.step(-1)
        elif k in (Gdk.KEY_Return, Gdk.KEY_KP_Enter): self.row.at and self.go(self.row.at[0].zones, self.row.at[1])
        else: return super().key(w, e)
        return True

class Drop(Glass):
    """The layouts at the top edge while a window is being dragged."""
    radius = 20
    def __init__(self): super().__init__(Gdk.WindowTypeHint.NOTIFICATION); self.set_accept_focus(False); self.row = Row(); self.add(pad(self.row, 14, 18, 14, 18)); self.get_child().show_all()
    def open(self):
        _, n = self.get_preferred_size(); X, Y, W, H = screen_size(); x, y = X + (W - n.width)//2, Y + 14; self.spot_at = (x, y); self.back = Scene.grab(x, y, n.width, n.height); self.row.light(); self.move(x, y); self.show(); self.box = (x, y, n.width, n.height)

class Fill(Popup):
    """An empty place with pictures of the other windows. Click one and it goes there, click elsewhere and the place stays empty."""
    def __init__(self, shell): super().__init__(shell); self.zone = None; self.todo = []; self.wins = []; self.holder = box(True); self.add(self.holder)
    def ask(self, todo, wins):
        self.todo, self.wins = todo, wins
        if not todo or not wins: return False
        self.zone = todo[0]; self.r = self.shell.tiler.rect(self.zone); self.set_size_request(self.r[2], self.r[3]); [p.close_() for p in self.shell.popups if p is not self]; self.reveal(); return False
    def refresh(self):
        for c in self.holder.get_children(): c.destroy()
        w, h = self.r[2] - 48, self.r[3] - 90; n = len(self.wins); best = (0, 1)   # the biggest pictures that fit
        for cols in range(1, n + 1): rows = -(-n//cols); tw = min((w - 14*(cols - 1))/cols - 20, ((h - 14*(rows - 1))/rows - 50)*1.6, 380); best = max(best, (tw, cols))
        if best[0] < 120: cols = max(1, int((w + 14)//(154))); rows = max(1, int((h + 14)//(147))); self.wins = self.wins[:cols*rows]; best = (min(120, w - 20), cols)   # no room for all: the last used ones
        tw, cols = int(best[0]), best[1]; th = int(tw/1.6); g = Gtk.Grid(column_spacing=14, row_spacing=14); g.set_halign(Gtk.Align.CENTER); peek = self.shell.peek
        for i, v in enumerate(self.wins):
            a = self.shell.apps.by_id.get(self.shell.apps.for_window(v)); pic = Gtk.DrawingArea(); pic.set_size_request(tw, th); pic.connect('draw', peek.paint_pic, None, v, tw, th); t = box(False, 7, app_img(a.get_icon(), 18) if a else Gtk.Image.new_from_pixbuf(v.get_mini_icon())); t.pack_start(label(v.get_name(), 'small', chars=1), True, True, 0); t.set_size_request(tw, -1)
            b = btn(box(True, 8, pic, t), lambda v=v: self.take(v), 'choice'); g.attach(b, i % cols, i//cols, 1, 1)
        q = box(True, 16, label('What goes here?', 'h', x=.5), g); q.set_valign(Gtk.Align.CENTER); self.holder.pack_start(q, True, True, 0)
    def place(self, X, Y, W, H, w, h): return self.r[0], self.r[1]
    def take(self, v): self.close_(); t = self.shell.tiler; todo, wins = self.todo[1:], [w for w in self.wins if w is not v]; t.put(v, self.zone); GLib.timeout_add(260, self.ask, todo, [w for w in wins if w in t.windows(True)])

class Tiler:
    def __init__(self, shell): self.shell = shell; self.old = {}; self.edges = {}; self.turn = {}; self.last = {}; self.drag = None; self.ghost = Ghost(); self.drop = Drop(); shell.scr.connect('window-closed', lambda _, w: (self.old.pop(w.get_xid(), None), self.last.pop(w.get_xid(), None)))
    def windows(self, hidden=False):
        """Windows of this workspace, last used first."""
        s = self.shell.scr; ws = s.get_active_workspace(); rank = {x: i for i, x in enumerate(self.shell.switch.recent)}
        return sorted((w for w in s.get_windows() if not w.is_skip_tasklist() and w.get_window_type() == Wnck.WindowType.NORMAL and (hidden or not w.is_minimized()) and (not ws or w.is_on_workspace(ws))), key=lambda w: rank.get(w.get_xid(), 999))
    def front(self): w = self.shell.scr.get_active_window(); l = self.windows(); return w if w in l else (l or [None])[0]
    def rect(self, z):
        """A place in pixels, with a gap around it, inside what panels leave free."""
        d = Gdk.Display.get_default(); a = (d.get_primary_monitor() or d.get_monitor(0)).get_workarea(); X, Y, W, H = a.x + GAP/2, a.y + GAP/2, a.width - GAP, a.height - GAP; x0, y0, x1, y1 = (round(v) for v in (X + z[0]*W + GAP/2, Y + z[1]*H + GAP/2, X + (z[0] + z[2])*W - GAP/2, Y + (z[1] + z[3])*H - GAP/2)); return x0, y0, x1 - x0, y1 - y0
    def shadow(self, w):
        """Apps that draw their own title bar count their shadow as window: left, right, top, bottom."""
        k = (w.get_xid(), w.is_maximized(), w.is_fullscreen())
        if k not in self.edges:
            m = re.search(r'= (\d+), (\d+), (\d+), (\d+)', sh('xprop', '-id', str(k[0]), '_GTK_FRAME_EXTENTS')) if shutil.which('xprop') else None; self.edges[k] = tuple(map(int, m.groups())) if m else (0, 0, 0, 0); GLib.timeout_add_seconds(20, lambda: self.edges.pop(k, None) and False)   # tiling can change it
        return self.edges[k]
    def set(self, w, r):
        """Move and size, then look where it landed: window managers do not agree on whether the title bar counts."""
        f = Wnck.WindowMoveResizeMask; go = lambda x, y, wd, h: w.set_geometry(Wnck.WindowGravity.NORTHWEST, f.X | f.Y | f.WIDTH | f.HEIGHT, *(round(v) for v in (x, y, wd, h))); go(*r)
        off = [0, 0]; seen = [None]; left = [8]
        def look():
            left[0] -= 1
            if w not in self.shell.scr.get_windows() or not left[0] or self.mouse()[2] or self.turn.get(w.get_xid()) != me: return False
            g = w.get_geometry()[:2]; dx, dy = g[0] - r[0], g[1] - r[1]
            if g != seen[0]: seen[0] = g; return True   # still on its way
            if not (dx or dy) or abs(dx) > 80 or abs(dy) > 80: return left[0] > 5
            off[0] -= dx; off[1] -= dy; go(r[0] + off[0], r[1] + off[1], r[2], r[3]); return True
        me = self.turn[w.get_xid()] = self.turn.get(w.get_xid(), 0) + 1; GLib.timeout_add(70, look)
    def put(self, w, z, front=True, r=None):
        """z: a part of the screen. r: pixels instead."""
        x = w.get_xid(); wait = 0; t = GdkX11.x11_get_server_time(self.shell.dock.get_window())
        if x not in self.old: self.old[x] = (w.get_geometry(), w.is_maximized())
        if w.is_minimized(): w.unminimize(t); wait = 160
        if w.is_fullscreen(): w.set_fullscreen(False); wait = 160
        if w.is_maximized() or w.is_maximized_horizontally() or w.is_maximized_vertically(): w.unmaximize(); wait = 160
        def go():
            if w not in self.shell.scr.get_windows(): return False   # closed meanwhile
            self.edges.clear(); l, m, a, b = self.shadow(w); X, Y, W, H = r or self.rect(z); self.set(w, (X - l, Y - a, W + l + m, H + a + b)); front and w.activate(t); return False
        GLib.timeout_add(max(wait, 10), go)
    def start(self, w, zones, i):
        """Put w in one place, then ask for the empty ones."""
        self.put(w, zones[i]); rest = [z for n, z in enumerate(zones) if n != i]; others = [v for v in self.windows(True) if v is not w]
        for v in others: v.is_minimized() or self.shell.switch.shoot(v)
        GLib.timeout_add(380, self.shell.fill.ask, rest, others)
    def side(self, i): w = self.front(); w and self.start(w, LAYOUTS[0], i)
    def all(self):
        l = self.windows()[:12]; [self.put(w, z, False) for w, z in zip(l, grid(len(l)))]
    def undo(self):
        for w in self.shell.scr.get_windows():
            o = self.old.pop(w.get_xid(), None)
            if o:
                if w.is_maximized(): w.unmaximize()
                self.set(w, o[0]); o[1] and GLib.timeout_add(300, lambda w=w: w.maximize())
        self.old = {}
    # ---- dragging
    def moved(self, w):
        x = w.get_xid(); g = w.get_geometry(); o = self.last.get(x); self.last[x] = g
        if self.drag or not cfg['tiles'] or not o or o[2:] != g[2:] or o[:2] == g[:2] or w is not self.shell.scr.get_active_window() or w.is_skip_tasklist() or not self.mouse()[2]: return   # only a real move by hand
        self.drag = w; GLib.timeout_add(30, self.follow)
    def mouse(self): _, x, y, m = Gdk.get_default_root_window().get_device_position(Gdk.Display.get_default().get_default_seat().get_pointer()); return x, y, bool(m & Gdk.ModifierType.BUTTON1_MASK)
    def follow(self):
        x, y, down = self.mouse(); d = self.drop; X, Y, W, H = screen_size(); on = d.get_visible()
        if not down:
            at = d.row.at if on else None; w, self.drag = self.drag, None; d.hide(); self.ghost.over(None)
            if at: GLib.timeout_add(120, lambda: self.start(w, at[0].zones, at[1]) and False)   # the window manager ends its move first
            return False
        if not on and X <= x < X + W and Y <= y < Y + 36: d.open(); on = True
        if on:
            if y > d.box[1] + d.box[3] + 70: d.hide(); self.ghost.over(None); return True
            was = d.row.at; d.row.under(x, y)
            if d.row.at != was: self.ghost.over(d.row.at and self.rect(d.row.at[0].zones[d.row.at[1]]), d.box)
        return True
