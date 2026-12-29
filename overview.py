"""Window overview (Super+Tab): every window of this workspace spread out, the workspaces on top. Loaded by glassbar.py."""
import math, time
import cairo
from gi.repository import Gtk, Gdk, GdkX11, GdkPixbuf, GLib, Pango, PangoCairo, Wnck
from __main__ import Popup, cls, rounded, screen_size

def spread(sizes, w, h, gap=34, foot=38, most=.92):
    """Rows of pictures, all at one scale, as big as fits. sizes: [(w, h)]. Gives [(x, y, w, h)]."""
    n = len(sizes); best = None
    for rows in range(1, n + 1):
        cut = [round(i*n/rows) for i in range(rows + 1)]; ls = [sizes[a:b] for a, b in zip(cut, cut[1:])]
        if any(not l for l in ls): continue
        k = min(most, min((w - gap*(len(l) - 1))/sum(s[0] for s in l) for l in ls), (h - (gap + foot)*(rows - 1) - foot)/sum(max(s[1] for s in l) for l in ls))
        if k > 0 and (best is None or k > best[0]): best = (k, ls)
    if not best: return []
    k, ls = best; out = []; y = (h - sum(max(s[1] for s in l)*k + foot for l in ls) - gap*(len(ls) - 1))/2
    for l in ls:
        x = (w - sum(s[0] for s in l)*k - gap*(len(l) - 1))/2; top = max(s[1] for s in l)*k
        for sw, sh in l: out.append((x, y + (top - sh*k)/2, sw*k, sh*k)); x += sw*k + gap
        y += top + foot + gap
    return out

class Overview(Popup):
    radius = 0; BIG = (1100, 700); TW = 190
    def __init__(self, shell):
        super().__init__(shell); self.items = []; self.spaces = []; self.sel = None; self.at = None; self.pull = None; self.big = {}; self.k = 1; self.wallpic = None
        self.area = Gtk.DrawingArea(); self.add(self.area); self.area.connect('draw', self.show_all_of_it); self.area.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.SCROLL_MASK)
        self.area.connect('motion-notify-event', self.motion); self.area.connect('button-press-event', self.down); self.area.connect('button-release-event', self.up); self.area.connect('scroll-event', self.wheel)
        shell.scr.connect('window-closed', lambda _, w: (self.big.pop(w.get_xid(), None), self.get_visible() and self.arrange()))
    def paint(self, w, cr):   # the whole screen: blurred wallpaper, a bit darker, no rim
        b = self.back; cr.set_operator(cairo.OPERATOR_SOURCE); cr.set_source_rgb(.05, .05, .06); cr.paint(); cr.set_operator(cairo.OPERATOR_OVER)
        if b: x, y = self.spot_at or (0, 0); cr.save(); cr.translate(b.x - x, b.y - y); cr.scale(b.kx, b.ky); Gdk.cairo_set_source_pixbuf(cr, b.pix, 0, 0); cr.get_source().set_extend(cairo.EXTEND_PAD); cr.paint(); cr.restore()
        cr.set_source_rgba(0, 0, 0, .08); cr.paint(); return False
    def place(self, X, Y, W, H, w, h): return X, Y
    def grab_back(self, x, y, w, h): self.spot_at = (x, y); self.back = self.shell.desk.soft
    def windows(self, ws): return [w for w in self.shell.scr.get_windows_stacked() if not w.is_skip_tasklist() and w.get_window_type() not in (Wnck.WindowType.DOCK, Wnck.WindowType.DESKTOP) and (not ws or w.is_on_workspace(ws))]
    def refresh(self):
        X, Y, W, H = screen_size(); self.set_size_request(W, H); self.area.set_size_request(W, H); s = self.shell.scr; s.force_update(); act = s.get_active_window()
        for w in self.windows(s.get_active_workspace()): self.shell.switch.shoot(w, self.BIG, self.big); self.big.get(w.get_xid()) and self.shell.switch.shots.setdefault(w.get_xid(), self.big[w.get_xid()])
        p = self.shell.desk.path
        if self.wallpic is None or self.wallpic[0] != p:
            try: self.wallpic = (p, GdkPixbuf.Pixbuf.new_from_file_at_scale(p, self.TW*2, -1, True))
            except (GLib.Error, TypeError): self.wallpic = (p, None)
        self.at = self.pull = None; self.arrange(); self.sel = next((i for i in self.items if i['w'] is act), None); self.t0 = time.monotonic(); self.k = 0; GLib.timeout_add(16, self.grow); GLib.timeout_add(260, self.live)
    def grow(self):
        """Windows glide from where they are to their picture."""
        k = min(1, (time.monotonic() - self.t0)/.2); self.k = 1 - (1 - k)**3; self.area.queue_draw(); return k < 1 and self.get_visible()
    def live(self):
        """Pictures keep moving, one window per turn."""
        if not self.get_visible(): return False
        l = [i['w'] for i in self.items if not i['w'].is_minimized()]
        if l and not self.pull: self.n = getattr(self, 'n', 0) + 1; self.shell.switch.shoot(l[self.n % len(l)], self.BIG, self.big); self.area.queue_draw()
        return True
    def arrange(self):
        X, Y, W, H = screen_size(); s = self.shell.scr; all_ = s.get_workspaces(); now = s.get_active_workspace(); tw = min(self.TW, (W - 80)//max(1, len(all_)) - 18); th = round(tw*H/W); n = len(all_); x0 = (W - n*tw - (n - 1)*18)/2
        self.spaces = [dict(ws=v, r=(x0 + i*(tw + 18), 26, tw, th), now=v is now, wins=self.windows(v)) for i, v in enumerate(all_)] if n > 1 else []
        top = 26 + th + 52 if n > 1 else 50; l = sorted(self.windows(now), key=lambda w: (lambda g: ((g[1] + g[3]/2)//(H/3), g[0] + g[2]/2))(w.get_client_window_geometry())); size = []
        for w in l: g = w.get_client_window_geometry(); p = self.big.get(w.get_xid()) or self.shell.switch.shots.get(w.get_xid()); r = p.get_height()/p.get_width() if p else g[3]/max(1, g[2]); size.append((max(260, g[2]), max(120, max(260, g[2])*r)))
        self.items = [dict(w=w, r=(x + 60, y + top, a, b), g=(lambda g: (g[0] - X, g[1] - Y, g[2], g[3]))(w.get_client_window_geometry())) for w, (x, y, a, b) in zip(l, spread(size, W - 120, H - top - 84))]
        keep = self.sel and self.sel['w']; self.sel = next((i for i in self.items if i['w'] is keep), None); self.area.queue_draw()
    # ---- drawing
    def text(self, cr, t, x, y, w, px=13, v=.95, bold=False):
        l = self.area.create_pango_layout(t); f = Pango.FontDescription('Open Sans SemiBold' if bold else 'Open Sans'); f.set_absolute_size(px*Pango.SCALE); l.set_font_description(f); l.set_ellipsize(Pango.EllipsizeMode.END); l.set_width(int(w*Pango.SCALE)); _, e = l.get_pixel_extents(); l.set_width(int(min(w, e.width + 2)*Pango.SCALE)); tw = min(w, e.width)
        for d, c in ((1, (0, 0, 0, .5)), (0, (1, 1, 1, v))): cr.move_to(x - tw/2, y + d); cr.set_source_rgba(*c); PangoCairo.show_layout(cr, l)
        return tw
    def pic(self, cr, w, r, alpha=1, rad=10):
        x, y, a, b = r; p = self.big.get(w.get_xid()) or self.shell.switch.shots.get(w.get_xid()); cr.save(); cr.translate(x, y); rounded(cr, a, b, min(rad, a/4, b/4)); cr.clip()
        if p: cr.scale(a/p.get_width(), b/p.get_height()); Gdk.cairo_set_source_pixbuf(cr, p, 0, 0); cr.get_source().set_filter(cairo.FILTER_BILINEAR); cr.paint_with_alpha(alpha*(.6 if w.is_minimized() else 1))
        else:
            cr.set_source_rgba(.16, .16, .18, alpha); cr.paint(); i = w.get_icon(); k = min(1, b/90)
            if i: cr.translate(a/2, b/2); cr.scale(k, k); Gdk.cairo_set_source_pixbuf(cr, i, -i.get_width()/2, -i.get_height()/2); cr.paint_with_alpha(alpha)
        cr.restore()
    def edge(self, cr, r, rad, c, lw): cr.save(); cr.translate(r[0], r[1]); rounded(cr, r[2], r[3], rad); cr.restore(); cr.set_source_rgba(*c); cr.set_line_width(lw); cr.stroke()
    def show_all_of_it(self, _, cr):
        from widgets import ACC
        k = self.k; X, Y, W, H = screen_size(); hot = self.at
        for n, s in enumerate(self.spaces):
            x, y, a, b = s['r']; y -= (1 - k)*60; over = hot == ('space', n); cr.save(); cr.translate(x, y); rounded(cr, a, b, 10); cr.clip(); p = self.wallpic[1]
            if p: q = max(a/p.get_width(), b/p.get_height()); cr.scale(q, q); Gdk.cairo_set_source_pixbuf(cr, p, 0, 0); cr.paint(); cr.scale(1/q, 1/q)
            cr.set_source_rgba(0, 0, 0, .10 if s['now'] or over else .35); cr.paint()
            for w in s['wins']:
                if not w.is_minimized(): g = w.get_client_window_geometry(); f = a/W; self.pic(cr, w, ((g[0] - X)*f, (g[1] - Y)*f, g[2]*f, g[3]*f), rad=3)
            cr.restore(); self.edge(cr, (x, y, a, b), 10, (*ACC, 1) if s['now'] or (over and self.pull) else (1, 1, 1, .7 if over else .3), 2.5 if s['now'] or over else 1); self.text(cr, f'Desktop {n + 1}', x + a/2, y + b + 7, a, 12, 1 if s['now'] or over else .8, s['now'])
        for i in self.items:
            if self.pull and self.pull['i'] is i and self.pull['on']: continue
            r = tuple(g + (t - g)*k for g, t in zip(i['g'], i['r'])); lit = i is self.sel
            cr.save(); cr.translate(r[0], r[1] + 6); rounded(cr, r[2], r[3], 12); cr.restore(); cr.set_source_rgba(0, 0, 0, .28); cr.fill(); self.pic(cr, i['w'], r, k if i['w'].is_minimized() else 1)
            self.edge(cr, r, 10, (*ACC, 1) if lit else (1, 1, 1, .22), 3 if lit else 1)
            if k > .6:
                m = i['w'].get_mini_icon(); tw = self.text(cr, i['w'].get_name() or '', r[0] + r[2]/2 + 11, r[1] + r[3] + 11, max(90, r[2] - 40), 13, 1 if lit else .9, lit)
                if m: Gdk.cairo_set_source_pixbuf(cr, m, int(r[0] + r[2]/2 + 11 - tw/2 - 24), int(r[1] + r[3] + 12)); cr.paint()
            if lit and k == 1: x, y = r[0] + r[2] - 4, r[1] + 4; cr.new_path(); cr.arc(x, y, 13, 0, 7); cr.set_source_rgba(.1, .1, .12, .95); cr.fill_preserve(); cr.set_source_rgba(1, 1, 1, .5); cr.set_line_width(1); cr.stroke(); cr.set_source_rgb(1, 1, 1); cr.set_line_width(1.8); [(cr.move_to(x - d, y - 4), cr.line_to(x + d, y + 4), cr.stroke()) for d in (4, -4)]
        if not self.items: self.text(cr, 'No open windows here', W/2, H/2 - 10, W, 18, .9)
        if self.pull and self.pull['on']: i = self.pull['i']; a = 220; b = a*i['r'][3]/i['r'][2]; x, y = self.pull['xy']; r = (x - a/2, y - b/2, a, b); self.pic(cr, i['w'], r, .92); self.edge(cr, r, 10, (*ACC, 1), 2)
        return False
    # ---- hands
    def under(self, x, y):
        for n, s in enumerate(self.spaces):
            a = s['r']
            if a[0] <= x < a[0] + a[2] and a[1] - 20 <= y < a[1] + a[3] + 24: return 'space', n
        if self.sel and abs(x - self.sel['r'][0] - self.sel['r'][2] + 4) < 15 and abs(y - self.sel['r'][1] - 4) < 15: return 'close', self.items.index(self.sel)
        for n, i in enumerate(self.items):
            r = i['r']
            if r[0] <= x < r[0] + r[2] and r[1] <= y < r[1] + r[3] + 34: return 'win', n
        return None
    def motion(self, _, e):
        if self.pull:
            p = self.pull; p['xy'] = (e.x, e.y); p['on'] = p['on'] or abs(e.x - p['from'][0]) + abs(e.y - p['from'][1]) > 10; self.at = self.under(e.x, e.y); self.area.queue_draw(); return True
        at = self.under(e.x, e.y)
        if at != self.at:
            self.at = at
            if at and at[0] == 'win': self.sel = self.items[at[1]]
            self.area.queue_draw()
        return True
    def down(self, _, e):
        at = self.under(e.x, e.y)
        if e.button == 2 and at and at[0] == 'win': self.items[at[1]]['w'].close(e.time)
        elif e.button == 1 and at and at[0] == 'win': self.pull = dict(i=self.items[at[1]], xy=(e.x, e.y), on=False); self.pull['from'] = (e.x, e.y)
        elif e.button == 1 and at and at[0] == 'close': self.items[at[1]]['w'].close(e.time)
        elif e.button == 1 and at: self.space(at[1])
        elif e.button in (1, 3): self.close_()
        return True
    def up(self, _, e):
        p, self.pull = self.pull, None
        if not p: return True
        at = self.under(e.x, e.y)
        if not p['on']: self.go(p['i']['w'])
        elif at and at[0] == 'space' and not p['i']['w'].is_on_workspace(self.spaces[at[1]]['ws']): p['i']['w'].move_to_workspace(self.spaces[at[1]]['ws']); GLib.timeout_add(120, lambda: self.arrange() and False)
        self.area.queue_draw(); return True
    def wheel(self, _, e):
        d = {Gdk.ScrollDirection.UP: -1, Gdk.ScrollDirection.DOWN: 1}.get(e.direction); n = next((i for i, s in enumerate(self.spaces) if s['now']), None)
        if d and n is not None and 0 <= n + d < len(self.spaces) and time.monotonic() - getattr(self, 'rolled', 0) > .25: self.rolled = time.monotonic(); self.space(n + d, True)
        return True
    def go(self, w): self.close_(); t = GdkX11.x11_get_server_time(self.shell.dock.get_window()); w.is_minimized() and w.unminimize(t); w.activate(t)
    def space(self, n, stay=False):
        s = self.spaces[n]
        if s['now'] or not stay: self.close_()
        s['now'] or s['ws'].activate(GdkX11.x11_get_server_time(self.shell.dock.get_window()))
        if stay and not s['now']: GLib.timeout_add(200, self.after)
    def after(self):
        if self.get_visible():
            for w in self.windows(self.shell.scr.get_active_workspace()): self.shell.switch.shoot(w, self.BIG, self.big)
            self.sel = None; self.arrange()
        return False
    def key(self, w, e):
        k = e.keyval; l = self.items
        if Gdk.KEY_1 <= k <= Gdk.KEY_9 and k - Gdk.KEY_1 < len(self.spaces): self.space(k - Gdk.KEY_1)
        elif k in (Gdk.KEY_Return, Gdk.KEY_KP_Enter): self.sel and self.go(self.sel['w'])
        elif k == Gdk.KEY_Delete: self.sel and self.sel['w'].close(GdkX11.x11_get_server_time(self.get_window()))
        elif l and k in (Gdk.KEY_Tab, Gdk.KEY_Right, Gdk.KEY_Left, Gdk.KEY_ISO_Left_Tab, Gdk.KEY_Up, Gdk.KEY_Down):
            mid = lambda i: (i['r'][0] + i['r'][2]/2, i['r'][1] + i['r'][3]/2); n = l.index(self.sel) if self.sel in l else -1
            if n < 0: self.sel = l[0]
            elif k in (Gdk.KEY_Up, Gdk.KEY_Down): s = 1 if k == Gdk.KEY_Down else -1; x, y = mid(self.sel); c = [i for i in l if (mid(i)[1] - y)*s > i['r'][3]*.4]; self.sel = min(c, key=lambda i: abs(mid(i)[1] - y)*2 + abs(mid(i)[0] - x)) if c else self.sel
            else: self.sel = l[(n + (1 if k in (Gdk.KEY_Tab, Gdk.KEY_Right) else -1)) % len(l)]
            self.area.queue_draw()
        else: return super().key(w, e)
        return True
