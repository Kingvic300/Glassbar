"""Saved layouts (Super+S): the apps that are open now, each with its place. One click brings them all back. Loaded by glassbar.py."""
import time
import cairo
from gi.repository import Gtk, Gdk, GdkX11, GLib, Wnck
from __main__ import Popup, Scene, box, btn, sym, label, pad, cls, launch, rounded, screen_size
from agenda import load, store

class Layouts(Popup):
    W, H = 212, 122
    def __init__(self, shell):
        super().__init__(shell); self.all = [l for l in load('layouts.json', []) if isinstance(l, dict) and l.get('name') and isinstance(l.get('wins'), list)]; self.want = []; self.sel = None; self.cells = []; self.msg = label('', 'dim', 'small', chars=1); self.grid = Gtk.Grid(column_spacing=12, row_spacing=12)
        self.sc = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, propagate_natural_height=True, propagate_natural_width=True); self.sc.add(self.grid); self.sc.set_min_content_width(3*(self.W + 12) - 12)
        self.entry = Gtk.Entry(placeholder_text='Name for the windows as they are now, like Work'); self.entry.connect('activate', self.save); f = cls(box(False, 6), 'field', 'slim'); f.pack_start(self.entry, True, True, 0); f.pack_start(btn(label('Save', 'small', ell=False), lambda: self.save(None), 'pill', 'wipe'), False, False, 0)
        f.set_size_request(3*(self.W + 12) - 12, -1); self.add(pad(box(True, 13, box(True, 0, label('Saved layouts', 'wday'), self.msg), self.sc, f), 18, 20, 18, 20)); shell.scr.connect('window-opened', self.arrived)
    def place(self, X, Y, W, H, w, h): return X + (W - w)//2, Y + (H - h)//2
    def grab_back(self, x, y, w, h): self.spot_at = (x, y); self.back = Scene.grab(*screen_size())
    def refresh(self, say=''):
        for c in self.grid.get_children(): c.destroy()
        self.cells = [self.cell(l, i) for i, l in enumerate(self.all)]; self.sel = 0 if self.all else None; [self.grid.attach(c, i % 3, i//3, 1, 1) for i, c in enumerate(self.cells)]; rows = -(-len(self.all)//3); self.sc.set_max_content_height(max(40, screen_size()[3] - 320)); self.sc.set_no_show_all(not rows); self.sc.set_visible(bool(rows)); n = len(self.here()); self.now = n
        self.msg.set_text(say or ('Press a number or click one' if self.all else f"{n} window{'s'*(n != 1)} open here. Give them a name to keep this arrangement." if n else 'Open your apps, place them, then save them here')); self.grid.show_all()
    def after_show(self): self.all or self.entry.grab_focus()
    def app(self, i): return self.shell.apps.by_id.get(i)
    def here(self): return [w for w in self.shell.tiler.windows() if self.app(self.shell.apps.for_window(w))]
    def cell(self, l, i):
        a = Gtk.DrawingArea(); a.set_size_request(self.W, self.H); a.over = False; a.connect('draw', self.draw, l, i); o = Gtk.Overlay(); o.add(a); x = btn(sym('window-close', 12), lambda: self.drop(l), 'cross', tip='Remove'); x.set_halign(Gtk.Align.END); x.set_valign(Gtk.Align.START); x.set_margin_top(7); x.set_margin_end(7); x.set_opacity(0); o.add_overlay(x)
        e = Gtk.EventBox(); e.set_visible_window(False); e.add(o); e.add_events(Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        def cross(_, v):
            if v.detail != Gdk.NotifyType.INFERIOR: a.over = v.type == Gdk.EventType.ENTER_NOTIFY; x.set_opacity(a.over); a.queue_draw()
            return False
        e.connect('enter-notify-event', cross); e.connect('leave-notify-event', cross); e.connect('button-release-event', lambda _, v: v.button == 1 and not x.get_state_flags() & Gtk.StateFlags.PRELIGHT and (self.open(l) or True)); r = box(False, 8, cls(label(str(i + 1), 'small', x=.5, ell=False), 'cap') if i < 9 else label('')); r.pack_start(label(l['name'], 'h', chars=1), True, True, 0); return box(True, 6, e, r)
    def draw(self, a, cr, l, i):
        from widgets import ACC
        w, h = self.W, self.H; on = a.over or i == self.sel; cr.save(); rounded(cr, w, h, 12); cr.clip(); cr.set_source_rgba(1, 1, 1, .13 if a.over else .07); cr.paint()
        for v in reversed(l['wins']):
            x, y, ww, hh = (0, 0, 1, 1) if v.get('max') else v['at']; x, y, ww, hh = 6 + x*(w - 12) + 1.5, 6 + y*(h - 12) + 1.5, ww*(w - 12) - 3, hh*(h - 12) - 3; cr.save(); cr.translate(x, y); rounded(cr, ww, hh, 6); cr.restore(); cr.set_source_rgba(.13, .13, .15, .92); cr.fill_preserve(); cr.set_source_rgba(1, 1, 1, .34); cr.set_line_width(1); cr.stroke(); p = self.app(v['app'])
            info = p and p.get_icon() and Gtk.IconTheme.get_default().lookup_by_gicon(p.get_icon(), 32, Gtk.IconLookupFlags.FORCE_SIZE)
            if info:
                try: q = info.load_icon(); s = min(32, ww - 6, hh - 6)/32; cr.save(); cr.translate(x + ww/2 - 16*s, y + hh/2 - 16*s); cr.scale(s, s); Gdk.cairo_set_source_pixbuf(cr, q, 0, 0); cr.paint(); cr.restore()
                except GLib.Error: pass
        cr.restore(); d = 1 if on else .5; cr.save(); cr.translate(d, d); rounded(cr, w - 2*d, h - 2*d, 12); cr.restore(); cr.set_source_rgba(*(ACC if on else (1, 1, 1)), 1 if on else .25); cr.set_line_width(2 if on else 1); cr.stroke(); return False
    # ---- keeping
    def save(self, _):
        n = self.entry.get_text().strip()
        if not n: self.entry.grab_focus(); return
        X, Y, W, H = screen_size(); wins = []; T = self.shell.tiler
        for w in self.here(): x, y, a, b = w.get_geometry(); l, r, t, d = T.shadow(w); wins.append(dict(app=self.shell.apps.for_window(w), at=[round(v, 4) for v in ((x + l - X)/W, (y + t - Y)/H, (a - l - r)/W, (b - t - d)/H)], max=w.is_maximized()))
        if not wins: self.msg.set_text('No windows open on this workspace'); return
        old = next((l for l in self.all if l['name'].lower() == n.lower()), None)
        if old: old['wins'] = wins
        else: self.all.append(dict(name=n, wins=wins))
        store('layouts.json', self.all); self.entry.set_text(''); self.again(f"{n} {'updated' if old else 'saved'}: {len(wins)} window{'s'*(len(wins) != 1)}")
    def drop(self, l): self.all = [x for x in self.all if x is not l]; store('layouts.json', self.all); GLib.idle_add(lambda: self.again() and False)
    def again(self, say=''):
        self.refresh(say); self.get_child().show_all(); self.set_focus(None); self.resize(1, 1)
        def centre(): s = self.get_preferred_size()[1]; self.move(*self.place(*screen_size(), s.width, s.height)); self.queue_draw(); return False
        GLib.idle_add(centre)
    # ---- opening
    def open(self, l):
        """Windows that are open already move to their place, the other apps are started and placed as they come."""
        self.close_(); pool = self.shell.tiler.windows(True); self.want = []; first = None
        for v in l['wins']:
            w = next((w for w in pool if self.shell.apps.for_window(w) == v['app']), None)
            if w: pool.remove(w); self.put(w, v); first = first or w
            elif self.app(v['app']): self.want.append(dict(v, until=time.monotonic() + 45))
        for i, v in enumerate(self.want): GLib.timeout_add(80 + 350*i, lambda v=v: launch(self.app(v['app'])) and False)
    def arrived(self, _, w):
        if not self.want: return
        def look(n=0):
            now = time.monotonic(); self.want = [v for v in self.want if v['until'] > now]
            if w not in self.shell.scr.get_windows() or w.get_window_type() != Wnck.WindowType.NORMAL or w.is_skip_tasklist() or w.get_transient(): return False   # splash screens and dialogs
            v = next((v for v in self.want if v['app'] == self.shell.apps.for_window(w)), None)
            if v: self.want.remove(v); self.put(w, v)
            elif n < 6: GLib.timeout_add(250, look, n + 1)   # some apps tell their name late
            return False
        GLib.timeout_add(350, look)
    def put(self, w, v): X, Y, W, H = screen_size(); a = v['at']; self.shell.tiler.put(w, None, r=(X + a[0]*W, Y + a[1]*H, a[2]*W, a[3]*H)); v.get('max') and GLib.timeout_add(420, lambda: w in self.shell.scr.get_windows() and w.maximize() and False)
    def key(self, w, e):
        k = e.keyval
        if k == Gdk.KEY_Escape: self.close_()
        elif self.entry.is_focus(): return False
        elif Gdk.KEY_1 <= k <= Gdk.KEY_9 and k - Gdk.KEY_1 < len(self.all): self.open(self.all[k - Gdk.KEY_1])
        elif self.all and k in (Gdk.KEY_Left, Gdk.KEY_Right, Gdk.KEY_Up, Gdk.KEY_Down): self.sel = min(len(self.all) - 1, max(0, self.sel + {Gdk.KEY_Left: -1, Gdk.KEY_Right: 1, Gdk.KEY_Up: -3, Gdk.KEY_Down: 3}[k])); self.grid.queue_draw()
        elif self.all and k in (Gdk.KEY_Return, Gdk.KEY_KP_Enter): self.open(self.all[self.sel])
        else: return False
        return True
