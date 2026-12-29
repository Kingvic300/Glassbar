"""Backgrounds: a collection of wallpapers, a card to switch between them (Super+B) and a timer that does it alone. Loaded by glassbar.py."""
import os, random, subprocess, sys, time
import cairo
from gi.repository import Gtk, Gdk, GdkPixbuf, GLib
from __main__ import Popup, cfg, save_cfg, cls, label, box, sym, btn, pad, bg, rounded, HERE
import pics

EVERY = ((0, 'Off'), (15, '15 min'), (30, '30 min'), (60, '1 hour'), (1440, 'Daily'))

class Walls:
    """The collection and what is shown now. Pictures are copies in ./mine/walls, the originals stay where they are."""
    def __init__(self, shell):
        self.shell = shell; self.busy = False; self.bag = []; self.want = None; self.keep()
        if not cfg['changed']: cfg['changed'] = time.time()
        GLib.timeout_add_seconds(20, self.tick)
    def keep(self):
        """A wallpaper chosen before there was a collection joins it."""
        try: pics.adopt(cfg['wallpaper'])
        except OSError as e: print('wallpaper not kept:', e, file=sys.stderr)
    def all(self): return pics.walls() + [HERE + '/wallpaper.png']
    def now(self):
        p = self.want or self.shell.desk.path; name = os.path.basename(p or '').removeprefix('wallpaper-'); return next((w for w in self.all() if w == p or (os.path.dirname(p or '') == pics.MINE and os.path.basename(w) == name)), None)
    def use(self, p, done=None):
        """Show p on every screen now. The copies for lock and login take longer and follow behind."""
        self.want = p; cfg['wallpaper'] = None if p == HERE + '/wallpaper.png' else p; cfg['changed'] = time.time(); save_cfg()
        if self.busy: return   # the one running now looks at want again when it is through
        self.busy = True
        def work():
            while True:
                p = self.want; self.show(p); GLib.idle_add(self.shell.new_paper); time.sleep(.6)
                if self.want == p:
                    try: pics.for_lock(None if p == HERE + '/wallpaper.png' else p); subprocess.run([sys.executable, HERE + '/lock/build.py'], capture_output=True)
                    except (pics.Oops, OSError) as e: print('lock picture:', e, file=sys.stderr)
                if self.want == p: return
        def end(_):
            self.busy = False; self.want = None; self.shell.settings and self.shell.settings.wall_thumb(); done and done()
        bg(work, end)
    def show(self, p):
        q = ['xfconf-query', '-c', 'xfce4-desktop']; run = lambda *a: subprocess.run(a, capture_output=True, text=True).stdout; old = run(*q, '-l').split(); on = [l.split()[0] for l in run('xrandr', '--current').splitlines() if ' connected ' in l]
        for k in sorted({k for k in old if k.endswith('/last-image')} | {f'/backdrop/screen0/monitor{m}/workspace{n}/last-image' for m in on for n in range(4)}):
            run(*q, '-p', k, '-n', '-t', 'string', '-s', p); run(*q, '-p', k.replace('last-image', 'image-style'), '-n', '-t', 'int', '-s', '5')
    def step(self, n=1):
        l = self.all(); at = self.now()
        if len(l) < 2: return
        if cfg['shuffle'] and n > 0:   # every picture once before one comes again
            self.bag = [p for p in self.bag if p in l and p != at]
            if not self.bag: self.bag = [p for p in l if p != at]; random.shuffle(self.bag)
            p = self.bag.pop()
        else: p = l[(l.index(at) + n) % len(l)] if at in l else l[0]
        self.use(p); self.shell.papers.mark()
    def tick(self):
        m = cfg['slides']
        if m and not self.busy and not 0 <= time.time() - cfg['changed'] < m*60:
            a = self.shell.scr.get_active_window()
            if not (a and a.is_fullscreen()): self.step()   # never in the middle of a film
        return True
    def add(self, files, done):
        """Copy files into the collection. done(new paths, first trouble)"""
        def work():
            new, bad = [], ''
            for f in files:
                try: new.append(pics.add_wall(pics.read(f)))
                except (pics.Oops, OSError) as e: bad = bad or f'{os.path.basename(str(f))}: {e}'
            return new, bad
        bg(work, lambda r: done(*r))
    def drop(self, p):
        if p == self.now(): l = self.all(); self.use(l[(l.index(p) + 1) % len(l)])
        pics.drop_wall(p)

class Papers(Popup):
    """Super+B: every background as a picture. Click one and it is on the desktop."""
    TW, TH = 216, 122
    def __init__(self, shell):
        super().__init__(shell); self.thumbs = {}; self.cells = {}; self.sel = None; self.msg = label('', 'dim', 'small', chars=1)
        top = box(False, 8); top.pack_start(box(True, 0, label('Backgrounds', 'wday'), self.msg), True, True, 0)
        for ic, n, tip in (('go-previous', -1, 'Previous'), ('go-next', 1, 'Next')): top.pack_start(btn(sym(ic, 15), lambda n=n: shell.walls.step(n), 'pill', tip=tip), False, False, 0)
        top.pack_start(btn(box(False, 7, sym('list-add', 14), label('Add pictures', ell=False)), self.choose, 'pill', tip='Or drop them on this card'), False, False, 0)
        shut = btn(sym('window-close', 14), self.close_, 'round', 'mini', tip='Close'); shut.set_valign(Gtk.Align.CENTER); top.pack_start(shut, False, False, 0)
        self.grid = Gtk.Grid(column_spacing=12, row_spacing=12); self.sc = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, propagate_natural_height=True, propagate_natural_width=True); self.sc.add(self.grid)
        foot = box(False, 6, pad(label('Change by itself', 'dim', ell=False), 0, 6)); self.ev = {}
        for m, t in EVERY: self.ev[m] = btn(label(t, 'small', ell=False), lambda m=m: self.every(m), 'pill'); foot.pack_start(self.ev[m], False, False, 0)
        self.mix = btn(box(False, 7, sym('media-playlist-shuffle', 14), label('Shuffle', 'small', ell=False)), self.shuffle, 'pill'); foot.pack_end(self.mix, False, False, 0)
        self.add(pad(box(True, 14, top, self.sc, foot), 18, 20, 18, 20)); self.drag_dest_set(Gtk.DestDefaults.ALL, [], Gdk.DragAction.COPY); self.drag_dest_add_uri_targets(); self.connect('drag-data-received', lambda _, c, x, y, d, i, t: self.take([Gdk_path(u) for u in d.get_uris() if u.startswith('file://')]))
    def place(self, X, Y, W, H, w, h): return X + (W - w)//2, Y + (H - h)//2
    def refresh(self, say=''):
        for c in self.grid.get_children(): c.destroy()
        _, _, W, H = (g := Gdk.Display.get_default().get_primary_monitor() or Gdk.Display.get_default().get_monitor(0)).get_geometry().x, 0, g.get_geometry().width, g.get_geometry().height
        l = self.shell.walls.all(); self.cols = min(4, max(2, (W - 120)//(self.TW + 12))); self.cells = {}; self.order = l; self.sel = self.shell.walls.now()
        for i, p in enumerate(l): self.grid.attach(self.cell(p), i % self.cols, i//self.cols, 1, 1)
        rows = -(-len(l)//self.cols); self.sc.set_max_content_height(max(self.TH, min(3, (H - 260)//(self.TH + 12))*(self.TH + 12) - 12)); self.sc.set_min_content_width(self.cols*(self.TW + 12) - 12); self.sc.set_min_content_height(min(rows, max(1, min(3, (H - 260)//(self.TH + 12))))*(self.TH + 12) - 12)
        n = len(l); self.msg.set_text(say or (f'{n} pictures' if n > 1 else 'Add some pictures, then switch or let them change by themselves')); self.state(); self.grid.show_all()
    def state(self):
        for m, b in self.ev.items(): (b.get_style_context().add_class if m == cfg['slides'] else b.get_style_context().remove_class)('chosen')
        (self.mix.get_style_context().add_class if cfg['shuffle'] else self.mix.get_style_context().remove_class)('chosen')
    def every(self, m): cfg['slides'] = m; cfg['changed'] = time.time(); save_cfg(); self.state()
    def shuffle(self): cfg['shuffle'] = not cfg['shuffle']; save_cfg(); self.state()
    def thumb(self, p):
        if p not in self.thumbs:
            def got(t):
                self.thumbs[p] = t; p in self.cells and self.cells[p].queue_draw()
            self.thumbs[p] = None; bg(lambda: self.load(p), got)
        return self.thumbs[p]
    def load(self, p):
        try: return GdkPixbuf.Pixbuf.new_from_file(pics.thumb(p, self.TW*2, self.TH*2))
        except (GLib.Error, OSError, pics.Oops): return None
    def cell(self, p):
        a = Gtk.DrawingArea(); a.set_size_request(self.TW, self.TH); a.connect('draw', self.paint_one, p); a.over = False; o = Gtk.Overlay(); o.add(a); self.cells[p] = a
        x = btn(sym('window-close', 12), lambda: self.remove(p), 'cross', tip='Take it off this list'); x.set_halign(Gtk.Align.END); x.set_valign(Gtk.Align.START); x.set_margin_top(7); x.set_margin_end(7); x.set_opacity(.8)
        if p != HERE + '/wallpaper.png': o.add_overlay(x)
        e = Gtk.EventBox(); e.set_visible_window(False); e.add(o); e.add_events(Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        def cross(_, v):
            if v.detail != Gdk.NotifyType.INFERIOR: a.over = v.type == Gdk.EventType.ENTER_NOTIFY; x.set_opacity(1 if a.over else .8); a.queue_draw()
            return False
        e.connect('enter-notify-event', cross); e.connect('leave-notify-event', cross); e.connect('button-release-event', lambda _, v: v.button == 1 and not x.get_state_flags() & Gtk.StateFlags.PRELIGHT and (self.shell.walls.use(p), self.mark(p)) and True); return e
    def paint_one(self, a, cr, p):
        from widgets import ACC
        w, h = self.TW, self.TH; t = self.thumb(p); on = p == self.sel
        cr.save(); rounded(cr, w, h, 12); cr.clip(); cr.set_source_rgba(1, 1, 1, .08); cr.paint()
        if t: cr.scale(w/t.get_width(), h/t.get_height()); Gdk.cairo_set_source_pixbuf(cr, t, 0, 0); cr.paint(); cr.scale(t.get_width()/w, t.get_height()/h)
        if a.over and not on: cr.set_source_rgba(1, 1, 1, .12); cr.paint()
        cr.restore(); d = 1.5 if on else .5; cr.save(); cr.translate(d, d); rounded(cr, w - 2*d, h - 2*d, 12 - d); cr.restore(); cr.set_source_rgba(*(ACC if on else (1, 1, 1)), 1 if on else .28); cr.set_line_width(3 if on else 1); cr.stroke()
        if on: cr.arc(20, h - 20, 11, 0, 7); cr.set_source_rgb(*ACC); cr.fill(); cr.set_source_rgb(.08, .08, .1); cr.set_line_width(2.2); cr.set_line_cap(cairo.LINE_CAP_ROUND); cr.move_to(15, h - 19.5); cr.line_to(18.7, h - 16); cr.line_to(25.2, h - 24); cr.stroke()
        return False
    def mark(self, p=None): self.sel = p or self.shell.walls.now(); [c.queue_draw() for c in self.cells.values()]
    def remove(self, p): self.shell.walls.drop(p); self.thumbs.pop(p, None); self.again()
    def again(self, say=''):
        """New content in the open card."""
        if self.get_visible(): self.refresh(say); self.get_child().show_all(); self.resize(1, 1); GLib.idle_add(self.centre)
    def centre(self):
        from __main__ import screen_size
        _, n = self.get_preferred_size(); x, y = self.place(*screen_size(), n.width, n.height); self.move(x, y); self.queue_draw(); return False
    def grab_back(self, x, y, w, h):   # the card can grow while it is open, so take the whole screen behind it
        from __main__ import Scene, screen_size
        self.spot_at = (x, y); self.back = Scene.grab(*screen_size())
    def key(self, w, e):
        k = e.keyval; n = {Gdk.KEY_Right: 1, Gdk.KEY_Left: -1, Gdk.KEY_Down: self.cols, Gdk.KEY_Up: -self.cols}.get(k)
        if n:
            i = self.order.index(self.sel) if self.sel in self.order else 0; i = i + n if 0 <= i + n < len(self.order) else i; p = self.order[i]
            if p != self.sel: self.mark(p); self.shell.walls.use(p); a = self.sc.get_vadjustment(); y = i//self.cols*(self.TH + 12); a.clamp_page(y, y + self.TH)
            return True
        return super().key(w, e)
    def choose(self):
        self.close_(); d = Gtk.FileChooserNative.new('Add pictures', None, Gtk.FileChooserAction.OPEN, 'Add', 'Cancel'); d.set_select_multiple(True); f = Gtk.FileFilter(); f.set_name('Pictures'); [f.add_mime_type(m) for m in ('image/png', 'image/jpeg', 'image/webp', 'image/bmp', 'image/tiff')]; d.add_filter(f); self.dlg = d
        p = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_PICTURES); p and os.path.isdir(p) and d.set_current_folder(p)
        def got(_, r):
            l = d.get_filenames(); d.destroy(); self.dlg = None
            if r == Gtk.ResponseType.ACCEPT and l: self.take(l)
        d.connect('response', got); d.show()
    def take(self, files):
        if not files: return
        if not self.get_visible(): self.reveal()
        self.msg.set_text('Adding 1 picture…' if len(files) == 1 else f'Adding {len(files)} pictures…')
        def done(new, bad):
            if len(files) == 1 and new: self.shell.walls.use(new[0])
            self.again(bad or (f'{len(new)} added' if len(new) > 1 else '')); len(files) == 1 and new and self.mark(new[0])
        self.shell.walls.add(files, done)

def Gdk_path(uri): return GLib.filename_from_uri(uri)[0]
