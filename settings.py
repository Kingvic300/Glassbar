"""Glassbar Settings: login picture, colour, glass, wallpaper, dock, widgets, login and lock screen. Part of the running program, so changes show at once."""
import filecmp, glob, os, shutil, subprocess, sys, threading, urllib.parse
from gi.repository import Gtk, Gdk, GdkPixbuf, Gio, GLib, Pango
import cairo
from PIL import Image
from __main__ import Glass, cfg, save_cfg, cls, label, box, sym, btn, pad, app_img, rounded, spawn, logo_file, HERE, HOME, screen_size
import pics, conf, desk

SW = ('#dd9ae6', '#a99bf5', '#7db4ff', '#5fd6d0', '#7fd99a', '#f2c661', '#ff9d6b', '#ff8a9a', '#e8e8ea')
THEME = '/usr/share/sddm/themes/glassbar'
AUTO = conf.CONFIG + '/autostart'
def pix(im): d = im.convert('RGBA').tobytes(); return GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(d), GdkPixbuf.Colorspace.RGB, True, 8, im.width, im.height, im.width*4)
def text(t, *c): l = label(t, *c, ell=False); l.set_line_wrap(True); l.set_max_width_chars(1); l.set_hexpand(True); return l
def has(f, word):
    try: return word in open(f).read()
    except OSError: return False
ENGINE = next((d + '/xfce4-screensaver' for d in ('/usr/libexec', '/usr/lib', *glob.glob('/usr/lib/*-linux-gnu')) if os.access(d + '/xfce4-screensaver/floaters', os.X_OK)), None)   # where xfce4-screensaver looks for its programs
def manager():   # which login screen this PC uses
    try: return os.path.basename(os.readlink('/etc/systemd/system/display-manager.service')).removesuffix('.service')
    except OSError: return ''

class Settings(Glass):
    radius = 20
    PAGES = (('you', 'avatar-default', 'Your picture'), ('look', 'preferences-desktop-theme', 'Look'), ('dock', 'view-app-grid', 'Dock and widgets'), ('extra', 'preferences-system', 'Extras'), ('login', 'system-lock-screen', 'Login and lock'), ('about', 'help-about', 'This desktop'))
    def __init__(self, shell):
        super().__init__(Gdk.WindowTypeHint.NORMAL); self.shell = shell; self.set_keep_above(False); self.unstick(); self.set_skip_taskbar_hint(False); self.set_skip_pager_hint(False)
        self.set_title('Glassbar Settings'); self.set_wmclass('glassbar-settings', 'glassbar-settings'); self.set_icon_name('preferences-desktop-theme'); self.set_size_request(820, 580); self.work = False; self.quiet = True; self.src = None; self.x, self.y, self.zoom = .5, .4, 1; self.drag = None
        self.tabs = {}; side = pad(box(True, 4), 10, 10, 16, 14); self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=140)
        for k, ic, t in self.PAGES:
            b = self.tabs[k] = btn(box(False, 11, sym(ic), label(t, ell=False)), lambda k=k: self.go(k), 'tab'); side.pack_start(b, False, False, 0)
            sc = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER); sc.add(pad(getattr(self, 'p_' + k)(), 8, 26, 14, 20)); self.stack.add_named(sc, k)
        side.set_size_request(196, -1); top = Gtk.EventBox(); top.set_visible_window(False); row = pad(box(False, 2, label('Glassbar Settings', 'h', ell=False)), 12, 12, 6, 20); row.pack_start(Gtk.Box(), True, True, 0)
        for ic, tip, f in (('window-minimize', 'Minimize', self.iconify), ('window-close', 'Close', self.hide)): row.pack_start(btn(sym(ic, 14), f, 'mini', tip=tip), False, False, 0)
        top.add(row); top.add_events(Gdk.EventMask.BUTTON_PRESS_MASK); top.connect('button-press-event', lambda _, e: e.button == 1 and (self.begin_move_drag(1, int(e.x_root), int(e.y_root), e.time) or True))
        self.say_ = label('', ell=True); self.say_.set_size_request(-1, 20); right = box(True, 0); right.pack_start(self.stack, True, True, 0); right.pack_start(pad(self.say_, 4, 26, 12, 20), False, False, 0)
        body = box(False, 0, side, pad(cls(Gtk.Box(), 'line'), 6, 0, 16, 0)); body.pack_start(right, True, True, 0); b = box(True, 0, top); b.pack_start(body, True, True, 0); self.add(b); b.show_all()
        self.connect('configure-event', lambda _, e: (setattr(self, 'spot_at', (e.x, e.y)), self.queue_draw(), False)[-1]); self.connect('delete-event', lambda *_: self.hide() or True); self.connect('key-press-event', self.key); self.quiet = False; self.go('you')
    def key(self, _, e):
        if e.keyval == Gdk.KEY_Escape or (e.keyval in (Gdk.KEY_w, Gdk.KEY_q) and e.state & Gdk.ModifierType.CONTROL_MASK): self.hide(); return True
        return False
    def open(self, page=None):
        self.back = self.shell.desk.soft
        if page: self.go(page)
        else: self.go(self.stack.get_visible_child_name())
        if not self.get_visible():
            X, Y, W, H = screen_size(); w, h = self.get_preferred_size()[1].width, self.get_preferred_size()[1].height; x, y = X + (W - w)//2, max(Y, Y + (H - 60 - h)//2); self.show(); self.move(x, y)
        from gi.repository import GdkX11
        self.deiconify(); self.present_with_time(GdkX11.x11_get_server_time(self.get_window()))
    def go(self, k):
        for n, b in self.tabs.items(): (b.get_style_context().add_class if n == k else b.get_style_context().remove_class)('on')
        self.stack.set_visible_child_name(k); self.say('')
        if k == 'you' and not self.src: self.load_now()
        if k == 'login': self.login_state()
        if k == 'dock': self.dock_state()
        if k == 'extra': self.extra_state()
        if k == 'about': self.about_state()
    def say(self, t, kind='dim'):
        c = self.say_.get_style_context(); [c.remove_class(n) for n in ('dim', 'err', 'good')]; c.add_class(kind); self.say_.set_text(t); self.say_.set_tooltip_text(t or None)
    def do(self, busy, work, done):
        """One job at a time, away from the window. pics.Oops carries a sentence for the person."""
        if self.work: return
        self.work = True; self.say(busy); self.stack.set_sensitive(False)
        def end(r, err): self.work = False; self.stack.set_sensitive(True); self.say(err, 'err') if err else done(r); return False
        def run():
            r = err = None
            try: r = work()
            except pics.Oops as e: err = str(e)
            except Exception as e:
                import traceback; traceback.print_exc(); err = f'That did not work: {e}'
            GLib.idle_add(end, r, err)
        threading.Thread(target=run, daemon=True).start()
    def root(self, *args):
        """login/install.sh as administrator. Shows the usual password prompt."""
        if not shutil.which('pkexec'): raise pics.Oops('pkexec is missing. Run this in a terminal: sudo sh ' + HERE + '/login/install.sh ' + ' '.join(args))
        r = subprocess.run(['pkexec', '/bin/sh', HERE + '/login/install.sh', *args], capture_output=True, text=True, stdin=subprocess.DEVNULL)
        if has(AUTO + '/xfce4-screensaver.desktop', 'glassbar'): subprocess.run(['sh', HERE + '/lock/saver.sh', 'on'], capture_output=True)   # its clock may just have arrived
        out = (r.stdout + r.stderr).strip().splitlines()
        if r.returncode in (126, 127): raise pics.Oops('No password given, so the login screen stays as it is.')
        if r.returncode: raise pics.Oops(out[-1] if out else 'That did not work.')
        return out[-1] if out else ''
    def row(self, title, sub, *w):
        t = box(True, 2, label(title, 'h'), text(sub, 'dim', 'small') if isinstance(sub, str) else sub); r = cls(box(False, 12), 'bar'); r.pack_start(t, True, True, 0)
        for x in w: x.set_valign(Gtk.Align.CENTER); r.pack_start(x, False, False, 0)
        return r
    def switch(self, on, f):
        s = Gtk.Switch(active=on); s.connect('notify::active', lambda *_: self.quiet or f(s.get_active())); return s
    def set_switch(self, s, on): q, self.quiet = self.quiet, True; s.set_active(on); self.quiet = q
    def pick(self, title, then):
        d = Gtk.FileChooserNative.new(title, self, Gtk.FileChooserAction.OPEN, 'Open', 'Cancel'); f = Gtk.FileFilter(); f.set_name('Pictures'); [f.add_mime_type(m) for m in ('image/png', 'image/jpeg', 'image/webp', 'image/gif', 'image/svg+xml', 'image/bmp', 'image/tiff')]; d.add_filter(f)
        p = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_PICTURES); p and os.path.isdir(p) and d.set_current_folder(p); self.dlg = d
        def got(_, r): n = d.get_filename(); d.destroy(); self.dlg = None; r == Gtk.ResponseType.ACCEPT and n and then(n)
        d.connect('response', got); d.show()

    # ---- your picture
    def p_you(self):
        self.pic = Gtk.DrawingArea(); self.pic.set_size_request(224, 224); self.pic.connect('draw', self.draw_pic); self.pic.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.BUTTON1_MOTION_MASK | Gdk.EventMask.SCROLL_MASK)
        self.pic.connect('button-press-event', lambda _, e: self.src and setattr(self, 'drag', (e.x, e.y, self.x, self.y)) or True); self.pic.connect('button-release-event', lambda *_: setattr(self, 'drag', None) or True); self.pic.connect('motion-notify-event', self.slide); self.pic.connect('scroll-event', lambda _, e: self.zoomer.set_value(self.zoomer.get_value() + (.15 if e.direction == Gdk.ScrollDirection.UP else -.15 if e.direction == Gdk.ScrollDirection.DOWN else 0)) or True)
        self.zoomer = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 1, 4, .05); self.zoomer.set_draw_value(False); self.zoomer.connect('value-changed', lambda s: (setattr(self, 'zoom', s.get_value()), self.recut())); self.hint = label('', 'dim', 'small', x=.5); self.hint.set_size_request(224, -1)
        self.nm = cls(Gtk.Entry(placeholder_text='Your name', max_length=60, width_chars=8), 'field'); self.nm.connect('activate', lambda *_: self.save_name()); self.nm.connect('changed', lambda *_: self.nb.set_sensitive(self.nm.get_text().strip() not in ('', pics.my_name()))); self.nb = btn(label('Save', ell=False), self.save_name, 'pill'); nl = box(False, 8); nl.pack_start(self.nm, True, True, 0); nl.pack_start(self.nb, False, False, 0)
        left = box(True, 10, self.pic, self.zoomer, self.hint, label('Your name', 'h'), nl); left.set_valign(Gtk.Align.START)
        self.url = Gtk.Entry(placeholder_text='https://…'); cls(self.url, 'field'); self.url.connect('activate', lambda *_: self.get_url()); line = box(False, 8); line.pack_start(self.url, True, True, 0); line.pack_start(btn(label('Get', ell=False), self.get_url, 'pill'), False, False, 0)
        self.also = self.switch(True, lambda on: None); self.save = btn(label('Use this picture', ell=False, x=.5), self.save_pic, 'main'); self.save.set_sensitive(False); wide = lambda t, f: btn(label(t, ell=False, x=.5), f, 'pill')
        self.also_row = self.row('Login screen too', 'Asks for your password, because the login screen belongs to the whole PC.', self.also)
        right = box(True, 10, label('From a web link', 'h'), line, pad(label('From this PC', 'h'), 8), wide('Choose a file', lambda: self.pick('Your picture', self.from_file)), wide('Plain one', self.plain), pad(self.also_row, 8), self.save)
        self.connect('drag-data-received', self.dropped); self.drag_dest_set(Gtk.DestDefaults.ALL, [], Gdk.DragAction.COPY); self.drag_dest_add_uri_targets()
        body = box(False, 28, left); body.pack_start(right, True, True, 0); return box(True, 16, box(True, 3, label('Your picture and name', 'title'), text('Shown on the login screen, the lock screen and in the start menu. Paste a link, choose a file, or drop one here.', 'dim')), body)
    def save_name(self):
        def done(n): self.nm.set_text(n); self.nb.set_sensitive(False); self.shell.start.me.set_text(n); self.say('Done. Login screen, lock screen and start menu show it.', 'good')
        def work():
            try: return pics.set_name(self.nm.get_text())
            except pics.Oops: GLib.timeout_add(150, lambda: self.nm.grab_focus_without_selecting() and False); raise
        if self.nb.get_sensitive(): self.do('Saving…', work, done)
    def load_now(self):
        self.nm.set_text(pics.my_name()); self.nb.set_sensitive(False); GLib.idle_add(lambda: (self.url.grab_focus(), self.nm.select_region(0, 0)) and False)
        try: self.cut = pics.read(HOME + '/.face')
        except (pics.Oops, OSError): self.cut = Image.open(HERE + '/login/theme/avatar.png')
        self.cut = pics.crop(self.cut, .5, .5); self.shown = pix(self.cut); self.hint.set_text('In use now'); self.zoomer.set_sensitive(False); self.save.set_sensitive(False); self.pic.queue_draw()
        ok = self.sddm(); self.also_row.set_visible(ok); self.also_row.set_no_show_all(not ok)
    def take(self, im): self.src = im; self.small = im.copy(); self.small.thumbnail((900, 900), Image.LANCZOS); self.x, self.y, self.zoom = .5, .4, 1; self.zoomer.set_sensitive(True); self.zoomer.set_value(1); self.recut(); self.save.set_sensitive(True); self.hint.set_text('Drag to move, wheel to zoom'); self.say('Looks good? Press "Use this picture".')
    def recut(self):
        if self.src: self.cut = pics.crop(self.small, self.x, self.y, self.zoom); self.shown = pix(self.cut); self.pic.queue_draw()
    def slide(self, _, e):
        if self.drag:
            x0, y0, a, b = self.drag; w, h = self.src.size; s = min(w, h)/self.zoom
            if w > s: self.x = min(1, max(0, a - (e.x - x0)*s/200/(w - s)))
            if h > s: self.y = min(1, max(0, b - (e.y - y0)*s/200/(h - s)))
            self.recut()
        return True
    def draw_pic(self, _, cr):
        cr.save(); cr.translate(12, 12); k = 200/self.shown.get_width(); cr.scale(k, k); Gdk.cairo_set_source_pixbuf(cr, self.shown, 0, 0); cr.paint(); cr.restore()
        cr.arc(112, 112, 107, 0, 6.2832); cr.set_source_rgb(*(int(cfg['accent'][i:i+2], 16)/255 for i in (1, 3, 5))); cr.set_line_width(3); cr.stroke(); return False
    def get_url(self):
        u = self.url.get_text().strip()
        if u: self.do('Getting the picture…', lambda: pics.read(pics.fetch(u)), self.take)
        else: self.url.grab_focus()
    def from_file(self, f): self.do('Reading…', lambda: pics.read(f), self.take)
    def plain(self): self.take(Image.open(HERE + '/login/theme/avatar.png').convert('RGBA'))
    def dropped(self, _, c, x, y, data, info, t):
        u = (data.get_uris() or [None])[0]; k = self.stack.get_visible_child_name()
        if u and u.startswith('file://'): f = urllib.parse.unquote(urllib.parse.urlsplit(u).path); (self.new_wall if k == 'look' else lambda f: (self.go('you'), self.from_file(f)))(f)
        elif u: self.go('you'); self.url.set_text(u); self.get_url()
    def save_pic(self):
        im = pics.crop(self.src, self.x, self.y, self.zoom); login = self.also.get_active() and self.sddm()
        def work():
            pics.set_avatar(im); subprocess.run([sys.executable, HERE + '/lock/build.py'], capture_output=True); GLib.idle_add(lambda: self.shell.start.load_face() and False)
            if login: self.root()
        def done(_): self.src = None; self.load_now(); self.say('Done. Login screen, lock screen and start menu use it.' if login else 'Done. Lock screen and start menu use it.', 'good')
        self.do('Saving. Type your password when asked…' if login else 'Saving…', work, done)

    # ---- look
    def p_look(self):
        self.dots = []; r = box(False, 8)
        for c in SW:
            d = Gtk.DrawingArea(); d.set_size_request(26, 26); d.connect('draw', self.draw_dot, c); r.pack_start(btn(d, lambda c=c: self.colour(c), 'bare', tip=c), False, False, 0); self.dots.append(d)
        r.pack_start(btn(sym('list-add', 14), self.any_colour, 'pill', tip='Any colour'), False, False, 2)
        g = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1); g.set_draw_value(False); g.set_size_request(210, -1); g.set_value(cfg['clear']*100)
        def glass(s):   # 0 is close to black, 100 lets nearly everything through
            cfg['clear'] = round(s.get_value()/100, 2)
            if getattr(self, 'gt', 0): GLib.source_remove(self.gt)
            def now(): self.gt = 0; save_cfg(); self.shell.restyle(True); self.back = self.shell.desk.soft; self.queue_draw(); return False
            self.gt = GLib.timeout_add(180, now)
        g.connect('value-changed', glass); g.add_mark(75, Gtk.PositionType.BOTTOM, None)
        self.wall = Gtk.Image(); self.wall_thumb(); self.logo = Gtk.Image(); self.logo_thumb(); p = lambda t, f: btn(label(t, ell=False), f, 'pill')
        self.icn = label(cfg['icons'] or 'System', ell=False); icons = btn(box(False, 8, self.icn, sym('pan-down', 12)), self.icon_menu, 'pill'); self.icb = icons
        def follow(on):
            cfg['follow'] = on; save_cfg(); self.shell.desk.paper(); self.shell.follow() or self.shell.restyle(); self.back = self.shell.desk.soft; self.queue_draw(); self.say('' if not on else 'Colours follow the wallpaper.' if self.shell.desk.hue else 'This wallpaper is grey, so your own colour stays.', 'good')
        self.fol = self.switch(cfg['follow'], follow); f = box(False, 10); f.pack_start(label('Match wallpaper', 'dim', ell=False), True, True, 0); f.pack_start(self.fol, False, False, 0)
        r.pack_end(f, False, False, 0); c = box(True, 6, label('Colour', 'h'), r); return box(True, 10, label('Look', 'title'), cls(pad(c), 'bar'), self.row('Glass', 'Black on the left, see-through on the right', g), self.row('Wallpaper', 'Collect several, and let them change by themselves', self.wall, p('Add', lambda: self.pick('Wallpaper', self.new_wall)), p('Backgrounds', self.shell.papers.toggle)),
            self.row('Start button', 'Any picture or logo', self.logo, p('Choose', lambda: self.pick('Start button', self.new_logo)), p('Default', lambda: self.new_logo(None))), self.row('Icons', 'For the dock and menus', icons))
    def draw_dot(self, _, cr, c):
        cr.arc(13, 13, 10, 0, 6.2832); cr.set_source_rgb(*(int(c[i:i+2], 16)/255 for i in (1, 3, 5))); cr.fill()
        if c == cfg['accent']: cr.arc(13, 13, 12.2, 0, 6.2832); cr.set_source_rgb(1, 1, 1); cr.set_line_width(1.6); cr.stroke()
        return False
    def colour(self, c):
        self.set_switch(self.fol, False); cfg['follow'] = False; cfg['accent'] = cfg['own'] = c; save_cfg(); self.shell.restyle(True); self.back = self.shell.desk.soft; [d.queue_draw() for d in self.dots]; self.pic.queue_draw(); self.outside('Colour changed')
    def outside(self, what):
        """Window buttons, notifications, lock and login follow the colour."""
        self.do('Colouring windows and lock screen…', lambda: subprocess.run([sys.executable, HERE + '/look.py', '--reload'], capture_output=True), lambda _: self.say(what + '.' + (' The login screen still has the old look, see "Login and lock".' if self.stale() else ''), 'good'))
    def any_colour(self):
        d = Gtk.ColorChooserDialog(title='Colour', transient_for=self, use_alpha=False); c = Gdk.RGBA(); c.parse(cfg['accent']); d.set_rgba(c)
        def got(_, r): q = d.get_rgba(); d.destroy(); r == Gtk.ResponseType.OK and self.colour('#%02x%02x%02x' % tuple(round(v*255) for v in (q.red, q.green, q.blue)))
        d.connect('response', got); d.show()
    def wall_thumb(self):
        try: p = GdkPixbuf.Pixbuf.new_from_file_at_scale(self.shell.desk.path or HERE + '/wallpaper.png', 80, 46, True); self.wall.set_from_pixbuf(p); self.back = self.shell.desk.soft; self.queue_draw()
        except GLib.Error: self.wall.clear()
    def logo_thumb(self):
        try: self.logo.set_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_size(logo_file() or '', 30, 30))
        except GLib.Error: self.logo.clear()
    def new_wall(self, f):
        def done(p): self.shell.walls.use(p, lambda: self.say('New wallpaper.' + (' The login screen still has the old look, see "Login and lock".' if self.stale() else ''), 'good')); self.say('Changing the wallpaper…')
        self.do('Reading…', lambda: pics.add_wall(pics.read(f)), done)
    def new_logo(self, f):
        def done(p): cfg['logo'] = p; save_cfg(); self.logo_thumb(); self.shell.left.load_logo(); self.say('New start button.', 'good')
        self.do('Reading…', lambda: pics.set_logo(pics.read(f) if f else None), done)
    def icon_menu(self):
        m = Gtk.Menu(); names = sorted({n for d in ('/usr/share/icons', HOME + '/.local/share/icons', HOME + '/.icons') if os.path.isdir(d) for n in os.listdir(d) if has(f'{d}/{n}/index.theme', '\nDirectories=') and os.path.isdir(f'{d}/{n}') and n not in ('hicolor', 'default')}, key=str.lower)
        def use(n): cfg['icons'] = n; save_cfg(); self.icn.set_text(n); self.shell.set_icons(); self.shell.dock.rebuild(); self.shell.dock.places(); self.say('New icons.', 'good')
        for n in names: i = Gtk.MenuItem(label=n); i.connect('activate', lambda _, n=n: use(n)); m.append(i)
        m.attach_to_widget(self.icb); m.show_all(); m.popup_at_widget(self.icb, Gdk.Gravity.SOUTH_EAST, Gdk.Gravity.NORTH_EAST, None); self.menu = m

    # ---- dock and widgets
    def p_dock(self):
        import widgets
        def hide(on): cfg['autohide'] = on; save_cfg(); self.shell.bars_update()
        def desk(c, on): (c.key in self.shell.desk.live) != on and self.shell.desk.flip(c)
        self.hide_sw = self.switch(cfg['autohide'], hide); self.tile_sw = self.switch(cfg['tiles'], lambda on: (cfg.update(tiles=on), save_cfg())); self.place_sw = {k: self.switch(k in cfg['places'], lambda on, k=k: self.shell.dock.set_place(k, on)) for k in ('trash', 'downloads')}; self.wid_sw = {c.key: (c, self.switch(False, lambda on, c=c: desk(c, on))) for c in widgets.Desk.ALL}
        g = Gtk.Grid(column_spacing=10, row_spacing=10, column_homogeneous=True)
        for n, (c, s) in enumerate(self.wid_sw.values()): r = cls(box(False, 8), 'bar'); r.pack_start(label(c.name), True, True, 0); s.set_valign(Gtk.Align.CENTER); r.pack_start(s, False, False, 0); g.attach(r, n % 2, n//2, 1, 1)
        two = box(False, 10); two.set_homogeneous(True)
        for k, n in (('trash', 'Trash on the dock'), ('downloads', 'Downloads on the dock')): r = cls(box(False, 8), 'bar'); r.pack_start(label(n), True, True, 0); self.place_sw[k].set_valign(Gtk.Align.CENTER); r.pack_start(self.place_sw[k], False, False, 0); two.pack_start(r, True, True, 0)
        reset = btn(label('Reset places', ell=False), lambda: (self.shell.desk.reset(), self.say('Widgets are back in their places.', 'good')), 'pill'); head = box(False, 0); head.pack_start(label('Widgets', 'h'), True, True, 0); head.pack_start(reset, False, False, 0)
        return box(True, 10, label('Dock and widgets', 'title'), self.row('Hide behind windows', 'Comes back when the mouse touches the bottom edge', self.hide_sw), self.row('Tiles', 'Drag a window to the top edge to pick its place. Super+Z does it too.', self.tile_sw), two, pad(text('Pin an app: right-click it in the start menu or on the dock. Drag dock icons to move them.', 'dim', 'small'), 0, 0, 0, 4), pad(head, 8, 0, 0, 4), g)
    def dock_state(self):
        self.set_switch(self.hide_sw, cfg['autohide']); [self.set_switch(s, k in cfg['places']) for k, s in self.place_sw.items()]; [self.set_switch(s, k in self.shell.desk.live) for k, (c, s) in self.wid_sw.items()]

    # ---- extras
    def choice(self, opts, now, f):
        """A button with a menu. opts: (value, name)."""
        t = label(dict(opts).get(now, str(now)), ell=False); b = btn(box(False, 8, t, sym('pan-down', 12)), None, 'pill')
        def menu(*_):
            m = Gtk.Menu()
            for v, n in opts: i = Gtk.MenuItem(label=n); i.connect('activate', lambda _, v=v, n=n: (t.set_text(n), f(v), save_cfg())); m.append(i)
            m.attach_to_widget(b); m.show_all(); m.popup_at_widget(b, Gdk.Gravity.SOUTH_EAST, Gdk.Gravity.NORTH_EAST, None); self.menu = m
        b.connect('clicked', menu); return b
    def p_extra(self):
        import ambient, notes, quicklook; mins = lambda l: [(n, f'{n} minutes') for n in l]; put = lambda k: lambda v: cfg.update({k: v}); s = self.shell
        def look(on):
            cfg['look'] = on; save_cfg()
            try: quicklook.hook(on); self.say(('In the right-click menu of a file in Nemo.' if on else 'Gone from the menu.') if desk.CINNAMON else 'Works from the next login, when Thunar starts again.' if on else 'Off from the next login.', 'good')
            except OSError as e: self.say(f'That did not work: {e}', 'err')
        def put2(k):
            def f(on): cfg[k] = on; save_cfg()
            return f
        def inside(on):
            cfg['inside'] = on; save_cfg(); s.search.indexed = 0
            if not on: import finder; bg(finder.forget)
        def words(on): m = s.desk.live.get('music'); cfg['lyrics'] = on; save_cfg(); m and m.look_up()
        self.sun_t = text('', 'dim', 'small'); self.sun_sw, self.look_sw, self.lyr_sw = self.switch(cfg['sun'], lambda on: s.sun.auto(on)), self.switch(cfg['look'], look), self.switch(cfg['lyrics'], words)
        g = Gtk.Grid(column_spacing=10, row_spacing=10, column_homogeneous=True)
        def corner(c): return lambda v: (cfg['corners'].update({c: v}), s.corners.lay())
        for i, (c, n) in enumerate(ambient.CORNERS): r = cls(box(False, 8), 'bar'); r.pack_start(label(n), True, True, 0); r.pack_start(self.choice(ambient.DOES, cfg['corners'].get(c), corner(c)), False, False, 0); g.attach(r, i % 2, i//2, 1, 1)
        r = cls(box(False, 8), 'bar'); r.pack_start(label('Top edge, rest the mouse there'), True, True, 0); r.pack_start(self.choice(ambient.DOES, cfg['corners'].get('t'), corner('t')), False, False, 0); g.attach(r, 0, 2, 2, 1)
        self.wipe = btn(label('Forget all', 'small', ell=False), lambda: (s.usage.forget(), self.say('Screen time and data are empty again.', 'good')), 'pill')
        return box(True, 10, label('Extras', 'title'), self.row('Night light by the sun', self.sun_t, self.sun_sw), self.row('Lyrics on the music card', 'Follows the song. Sends song and artist to lrclib.net.', self.lyr_sw), self.row('Quick look', 'Right-click a file in Nemo, "Quick look"' if desk.CINNAMON else 'Press Space on a file in Thunar', self.look_sw),
            self.row('Focus timer', 'Do not disturb is on while you work', self.choice(mins((15, 20, 25, 30, 45, 50, 60, 90)), cfg['focus'], put('focus')), label('break', 'dim', 'small', ell=False), self.choice(mins((3, 5, 10, 15)), cfg['pause'], put('pause'))), self.row('Notifications', 'Cinnamon shows the pop-ups, glassbar keeps them on its card', btn(label('Open', ell=False), lambda: spawn('cinnamon-settings', 'notifications'), 'pill')) if desk.CINNAMON else self.row('Notifications', 'Where they pop up, and for how long. Right-click one to silence its app.', self.choice(notes.PLACES, cfg['note_at'], put('note_at')), self.choice([(n, f'{n} seconds') for n in (3, 6, 10, 15)], cfg['note_for'], put('note_for'))), self.row('Battery care', 'A word at 20% and 10%, and saver mode until you plug in', self.switch(cfg['care'], put2('care'))), self.row('Memory warning', 'Tells you before the PC gets slow. Click the System widget to see all apps.', self.switch(cfg['mem_warn'], put2('mem_warn'))), self.row('Heat warning', 'Tells you when the PC stays hot, and which app does it', self.switch(cfg['heat_warn'], put2('heat_warn'))), self.row('Screen time and data', 'Hours per app and network use, Super+U. Stays on this PC.', self.wipe, self.switch(cfg['track'], put2('track'))), self.row('Music in study mode', 'Super+Shift+S also plays your music', self.switch(cfg['study_music'], put2('study_music'))), self.row('Search inside files', 'Super+Space finds words in PDFs, documents and notes. The list stays on this PC.', self.switch(cfg['inside'], inside)), pad(box(True, 3, label('Hot corners and top edge', 'h'), text('Push the mouse all the way in', 'dim', 'small')), 8), g)
    def extra_state(self):
        a, b = self.shell.sun.times(); f = lambda t: t.strftime('%-I:%M ') + ('am' if t.hour < 12 else 'pm'); self.sun_t.set_text(f'Warm colours from {f(b)} to {f(a)}' + ('' if cfg['weather'] else '. Choose a city on the weather card for the real times.')); [self.set_switch(w, cfg[k]) for w, k in ((self.sun_sw, 'sun'), (self.look_sw, 'look'), (self.lyr_sw, 'lyrics'))]

    # ---- login and lock
    def sddm(self): return manager() == 'sddm' and bool(shutil.which('sddm-greeter-qt6'))
    def on_login(self): return any(has(f, 'Current=glassbar') for f in ('/etc/sddm.conf', '/etc/sddm.conf.d/zz-glassbar.conf'))
    def stale(self):
        """Is the login screen behind on picture, colour, wallpaper or logo?"""
        if not self.on_login() or not self.sddm(): return False
        same = lambda a, b: not os.path.exists(a) or (os.path.exists(b) and filecmp.cmp(a, b, False)); M = pics.MINE
        if not same(M + '/avatar.png', f'{THEME}/faces/{GLib.get_user_name()}.png'): return True
        return any(not same(M + '/login/' + f if os.path.exists(M + '/login/' + f) else HERE + '/login/theme/' + f, THEME + '/' + f) for f in ('wallpaper.png', 'blur.png', 'logo.png', 'theme.conf', 'Main.qml', 'Glass.qml'))
    def p_login(self):
        self.lt, self.lb, self.lu = text('', 'dim', 'small'), label('', ell=False), btn(label('Old one', ell=False), lambda: self.do('Type your password when asked…', lambda: self.root('--undo'), lambda t: (self.login_state(), self.say(t, 'good'))), 'pill')
        self.lgo = btn(self.lb, lambda: self.do('Type your password when asked…', self.root, lambda t: (self.login_state(), self.say(t, 'good'))), 'main')
        def part(w, what):
            def f(on):
                def done(r): self.login_state(); t = (r.stdout + r.stderr).strip().splitlines(); self.say(' '.join(t) if t else 'Done.', 'good')
                self.do('One moment…', lambda: subprocess.run(['sh', HERE + '/lock/install.sh', *([] if on else ['--undo']), what], capture_output=True, text=True), done)
            return self.switch(False, f)
        self.lock_sw, self.ask_sw = part(self, 'lock'), part(self, 'ask'); self.kt = text('', 'dim', 'small'); self.kb = btn(label('Turn on', ell=False), lambda: self.do('Type your password when asked…', lambda: self.root('keyring'), lambda t: (self.login_state(), self.say(t, 'good'))), 'pill'); self.kr = self.row('Open saved passwords at login', self.kt, self.kb)
        self.ck = self.row('Clock on the lock screen', 'The big clock instead of black, as on the login screen', btn(label('Turn on', ell=False), lambda: self.do('Type your password when asked…', lambda: self.root('clock'), lambda t: (self.login_state(), self.say(t, 'good'))), 'pill'))
        return box(True, 10, label('Login and lock', 'title'), self.row('Login screen', self.lt, self.lu, self.lgo), *((self.row('Lock screen and password prompts', 'Cinnamon shows its own'),) if desk.CINNAMON else (self.row('Lock screen', 'After sleep and when the PC sits idle', self.lock_sw), self.ck, self.row('Password prompts', 'When an app needs your password or your saved passwords', self.ask_sw))), self.kr)
    def login_state(self):
        d, on, ok = manager(), self.on_login(), self.sddm(); st = on and self.stale()
        self.lt.set_text('Up to date with your picture, colour and wallpaper.' if on and not st else 'Has an older picture, colour or wallpaper.' if st else 'Black glass, with your picture and wallpaper.' if ok else f'This PC logs in with {d or "something else"}. The look needs SDDM with Qt 6. Your picture still shows there if it supports pictures.')
        self.lb.set_text('Update' if on else 'Turn on'); self.lgo.set_no_show_all(True); self.lgo.set_visible(ok and (st or not on)); self.lu.set_no_show_all(True); self.lu.set_visible(on)
        self.set_switch(self.lock_sw, has(AUTO + '/xfce4-screensaver.desktop', 'glassbar')); self.set_switch(self.ask_sw, any(has(AUTO + '/' + f, 'askpass.py') for f in (os.listdir(AUTO) if os.path.isdir(AUTO) else ())))
        self.ck.set_no_show_all(True); self.ck.set_visible(bool(ENGINE) and self.lock_sw.get_active() and not os.path.exists(ENGINE + '/glassbar-clock'))
        self.lock_sw.set_sensitive(bool(shutil.which('xfce4-screensaver'))); line = lambda f: any(l.lstrip('-').startswith('session') and 'pam_gnome_keyring' in l for l in (open(f).read().splitlines() if os.path.exists(f) else ()))
        k = line('/etc/pam.d/sddm') or line('/etc/pam.d/common-session'); need = d == 'sddm' and has('/etc/pam.d/sddm', '@include common-session') and bool(shutil.which('gnome-keyring-daemon')); self.kr.set_no_show_all(True); self.kr.set_visible(need); self.kb.set_no_show_all(True); self.kb.set_visible(not k)
        self.kt.set_text('On, from the next login.' if k else 'Stops the "Unlock Login Keyring" question. Works when the keyring has the same password as your login.')

    # ---- about
    def p_about(self):
        self.sure = 0; self.ut = text('', 'dim', 'small'); self.ul = label('Look now', ell=False); self.ub = btn(self.ul, self.update, 'pill'); fresh = self.switch(cfg['fresh'], lambda on: (cfg.update(fresh=on), save_cfg())); fresh.set_tooltip_text('Look once a day'); self.bl = label('Put it back', ell=False); self.bb = btn(self.bl, self.undo, 'pill'); k = btn(label('Show', ell=False), lambda: self.shell.keys.toggle(), 'pill')
        return box(True, 10, label('This desktop', 'title'), self.row('Update', self.ut, fresh, self.ub), self.row('Backup', 'Settings, wallpapers, layouts, tasks, events and timetable in one file. It is private, keep it to yourself.', btn(label('Restore', ell=False), self.restore, 'pill'), btn(label('Save', ell=False), self.backup, 'pill')), self.row('Shortcuts', 'All keys on one card. Super + / opens it too.', k), self.row('System settings', 'Screen, sound, mouse, power', btn(label('Open', ell=False), lambda: spawn(*desk.SETTINGS), 'pill')), self.row('My old desktop', 'Takes glassbar off and brings back the panel, shortcuts and look you had before it.', self.bb))
    def about_state(self):
        import update; n = self.shell.newer; self.ut.set_text(f'Version {update.here()}. ' + (f'Version {n} is ready.' if n else 'Looks at GitHub once a day.' if cfg['fresh'] else 'Looks only when you ask.')); self.ul.set_text('Update' if n else 'Look now')
        c = self.ub.get_style_context(); (c.add_class if n else c.remove_class)('main')
    def update(self):
        import update
        def seen(v): self.shell.newer = v if v and v > update.here() else None; self.about_state(); self.say('No internet, or GitHub does not answer.' if v is None else f'Version {v} is ready.' if self.shell.newer else 'You have the newest version.', 'err' if v is None else 'good')
        if not self.shell.newer: return self.do('Looking at GitHub…', update.there, seen)
        def done(v): self.say(f'Version {v} is in. Starting again…', 'good'); GLib.timeout_add(1200, lambda: update.restart() and False)
        self.do('Loading the new version…', self.oops(update.fetch, update.Oops), done)
    def oops(self, f, kind):
        def g():
            try: return f()
            except kind as e: raise pics.Oops(str(e))
        return g
    def file(self, save, then):
        d = self.dlg = Gtk.FileChooserNative.new('Save the backup' if save else 'Which backup?', self, Gtk.FileChooserAction.SAVE if save else Gtk.FileChooserAction.OPEN, 'Save' if save else 'Restore', 'Cancel')
        if save: import datetime; d.set_do_overwrite_confirmation(True); d.set_current_name(f'glassbar-{datetime.date.today()}.glassbar')
        else: f = Gtk.FileFilter(); f.set_name('Glassbar backups'); f.add_pattern('*.glassbar'); d.add_filter(f)
        def got(_, r): n = d.get_filename(); d.destroy(); self.dlg = None; r == Gtk.ResponseType.ACCEPT and n and then(n)
        d.connect('response', got); d.show()
    def backup(self): import backup; self.file(True, lambda n: self.do('Packing…', self.oops(lambda: backup.save(n), backup.Oops), lambda k: self.say(f'Saved {k} files in {os.path.basename(n)}.', 'good')))
    def restore(self):
        import backup, update
        def done(k): self.say('Restored. Starting again…', 'good'); GLib.timeout_add(1200, lambda: update.restart() and False)
        self.file(False, lambda n: self.do('Unpacking…', self.oops(lambda: backup.back(n), backup.Oops), done))
    def undo(self):
        if not self.sure:
            self.sure = 1; self.bl.set_text('Really? Press again'); GLib.timeout_add_seconds(5, lambda: (setattr(self, 'sure', 0), self.bl.set_text('Put it back'), False)[-1]); return
        spawn('bash', HERE + '/restore.sh')
