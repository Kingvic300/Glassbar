"""Screenshots and screen recording (Print, Super+Shift+R). Draw a box and it is taken; with Edit on you can mark it first. Also copies the words or a colour from the screen, pins a picture on top, and records GIFs. Loaded by glassbar.py."""
import datetime, io, math, os, shutil, signal, subprocess, tempfile, time
import cairo
from gi.repository import Gtk, Gdk, GdkX11, GdkPixbuf, GLib, Pango, PangoCairo, Wnck
from __main__ import Glass, Scene, box, btn, sym, label, pad, cls, bg, sh, spawn, rounded, screen_size

def folder(kind, sub):
    d = GLib.get_user_special_dir(kind) or os.path.expanduser('~/' + sub.split('/')[0]); d = os.path.join(d, sub.split('/')[1]); os.makedirs(d, exist_ok=True); return d
def stamp(): return datetime.datetime.now().strftime('%Y-%m-%d %H.%M.%S')
def free(path):   # never write over an older one
    a, b = os.path.splitext(path); n = 2
    while os.path.exists(path): path = f'{a} ({n}){b}'; n += 1
    return path
def tell(title, text, path=None, icon='camera-photo', pin=None):
    """A notification. With a file: buttons that open it or its folder. pin: what a click on Pin does."""
    def go():
        a = ['notify-send', '-a', 'Screenshot', '-i', path if path and path.endswith('.png') else icon]
        if path and '--action' in sh('notify-send', '--help'):
            try: r = subprocess.run([*a, '-A', 'open=Open', '-A', 'show=Folder', *(('-A', 'pin=Pin') if pin else ()), title, text], capture_output=True, text=True, timeout=120).stdout.strip()   # waits for a click
            except (OSError, subprocess.TimeoutExpired): return
            if r == 'pin': GLib.idle_add(lambda: pin() and False)
            if r in ('open', 'show'): spawn('xdg-open', path if r == 'open' else os.path.dirname(path))
        else: sh(*a, title, text)
    bg(go)

def words(p):
    """The text in a picture. Small letters are made bigger first, light text on dark is turned around."""
    from PIL import Image, ImageOps, ImageStat
    n = 4 if p.get_has_alpha() else 3; im = Image.frombytes('RGBA' if n == 4 else 'RGB', (p.get_width(), p.get_height()), p.get_pixels(), 'raw', 'RGBA' if n == 4 else 'RGB', p.get_rowstride()).convert('L'); k = 3 if im.height < 900 and im.width < 1400 else 2
    if ImageStat.Stat(im).median[0] < 128: im = ImageOps.invert(im)
    im = ImageOps.expand(ImageOps.autocontrast(im.resize((im.width*k, im.height*k), Image.LANCZOS), cutoff=1), 24, 255); b = io.BytesIO(); im.save(b, 'PNG'); out = ''
    for mode in ('3', '6'):     # a page with columns, then a single block
        try: r = subprocess.run(['tesseract', '-', '-', '--psm', mode, '--dpi', str(96*k)], input=b.getvalue(), capture_output=True, timeout=60, env={**os.environ, 'OMP_THREAD_LIMIT': '2'})
        except (OSError, subprocess.TimeoutExpired): return ''
        out = '\n'.join(l.rstrip() for l in r.stdout.decode('utf8', 'replace').replace('\f', '').strip().splitlines() if not l.strip() or any(c.isalnum() for c in l))
        if len(out.strip()) > 1: break
    return out.strip()

class Pin(Gtk.Window):
    """A picture that floats above all windows. Drag it, the wheel makes it bigger or smaller, a double click or Esc takes it away."""
    def __init__(self, shell, pic, x, y):
        super().__init__(type=Gtk.WindowType.TOPLEVEL); self.pic = pic; self.k = 1; self.off = (0, 0); self.set_title('glassbar pin'); self.set_type_hint(Gdk.WindowTypeHint.UTILITY); self.set_decorated(False); self.set_skip_taskbar_hint(True); self.set_skip_pager_hint(True); self.set_keep_above(True); self.stick(); self.set_app_paintable(True); v = self.get_screen().get_rgba_visual(); v and self.set_visual(v); self.set_resizable(False); self.set_focus_on_map(False)
        self.area = Gtk.DrawingArea(); self.add(self.area); self.area.connect('draw', self.draw); self.size(); self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.SCROLL_MASK | Gdk.EventMask.SMOOTH_SCROLL_MASK); self.connect('button-press-event', self.press); self.connect('scroll-event', self.wheel); self.add_events(Gdk.EventMask.BUTTON1_MOTION_MASK); self.connect('motion-notify-event', lambda _, e: bool(e.state & Gdk.ModifierType.BUTTON1_MASK) and (self.move(int(e.x_root - self.off[0]), int(e.y_root - self.off[1])) or True)); self.connect('key-press-event', lambda _, e: e.keyval == Gdk.KEY_Escape and (self.destroy() or True)); shell.add_window(self); self.move(x - 1, y - 1); self.show_all(); self.move(x - 1, y - 1)
    def size(self): self.w, self.h = (max(24, round(v*self.k)) for v in (self.pic.get_width(), self.pic.get_height())); self.area.set_size_request(self.w + 2, self.h + 2); self.resize(1, 1)
    def draw(self, _, cr):
        cr.set_operator(cairo.OPERATOR_SOURCE); cr.set_source_rgba(0, 0, 0, 0); cr.paint(); cr.set_operator(cairo.OPERATOR_OVER); cr.save(); rounded(cr, self.w + 2, self.h + 2, 8); cr.clip(); cr.translate(1, 1); cr.scale(self.w/self.pic.get_width(), self.h/self.pic.get_height()); Gdk.cairo_set_source_pixbuf(cr, self.pic, 0, 0); cr.paint(); cr.restore(); cr.translate(.5, .5); rounded(cr, self.w + 1, self.h + 1, 8); cr.set_source_rgba(1, 1, 1, .55); cr.set_line_width(1); cr.stroke(); return True
    def press(self, _, e):
        if e.type == Gdk.EventType._2BUTTON_PRESS or e.button == 2: self.destroy()
        elif e.button == 1 and e.type == Gdk.EventType.BUTTON_PRESS: x, y = self.get_position(); self.off = (e.x_root - x, e.y_root - y); self.present_with_time(e.time)     # moved by us: a drag by the window manager would swallow the double click
        elif e.button == 3 and e.type == Gdk.EventType.BUTTON_PRESS:
            m = Gtk.Menu(); self.menu = m
            for n, f in (('Copy', lambda: Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_image(self.pic)), ('Full size', lambda: (setattr(self, 'k', 1), self.size())), ('Remove', self.destroy)): i = Gtk.MenuItem(label=n); i.connect('activate', lambda _, f=f: f()); m.append(i)
            m.attach_to_widget(self); m.show_all(); m.popup_at_pointer(e)
        return True
    def wheel(self, _, e):
        ok, _, dy = e.get_scroll_deltas(); d = dy if ok else {Gdk.ScrollDirection.UP: -1, Gdk.ScrollDirection.DOWN: 1}.get(e.direction, 0); self.k = min(4, max(.15, self.k*(1 - .1*max(-2, min(2, d))))); self.size(); self.area.queue_draw(); return True

COLOURS = ((.96, .26, .26), (1, .80, .16), (.25, .80, .42), (.25, .60, 1), (1, 1, 1))
TOOLS = (('arrow', 'Arrow (A)'), ('box', 'Box (B)'), ('pen', 'Pen (P)'), ('mark', 'Highlighter (H)'), ('text', 'Text (T)'), ('blur', 'Hide a part (X)'))

class Shots:
    def __init__(self, shell): self.shell = shell; self.top = None; self.rec = None; self.sound = True; self.gif = False
    def start(self, video=False, what=None):
        if self.rec: return self.rec.stop()   # the same key ends it
        if self.top: return
        root = Gdk.get_default_root_window(); w, h = root.get_width(), root.get_height(); pic = Gdk.pixbuf_get_from_window(root, 0, 0, w, h)
        if not pic: return
        for p in self.shell.popups: p.close_()
        self.top = Picker(self, pic, what or ('video' if video else 'photo'))
    def read(self, p):
        """Words of that part of the screen, ready to paste."""
        if not shutil.which('tesseract'):
            import agenda, helpers
            def put(e): agenda.notify('Reading text is ready' if not e else 'Not installed', e or 'Press Print, choose Text, and draw a box.', 'accessories-text-editor', low=True)
            return agenda.notify('Reading text needs a small program', 'The free package tesseract-ocr. It works without internet.', 'accessories-text-editor', (('go', 'Install'),), lambda _: bg(lambda: helpers.install(('tesseract-ocr',), ('tesseract',), ('tesseract', 'tesseract-data-eng'), ('tesseract-ocr',)), put), low=True)
        def done(t):
            if not t: return tell('No words found there', 'Draw the box a bit bigger, around the text only.', icon='accessories-text-editor')
            c = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD); c.set_text(t, -1); c.store(); n = len(t.split()); tell(f"{n} word{'s'*(n != 1)} copied", ' '.join(t.split())[:140], icon='accessories-text-editor')
        self.shell.osd.pop('accessories-text-editor', None, 'Reading…'); bg(lambda: words(p), done)
    def colour(self, c): b = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD); t = '#%02x%02x%02x' % c; b.set_text(t, -1); b.store(); tell(f'{t} copied', 'rgb(%d, %d, %d)' % c, icon='applications-graphics')
    def pin(self, pic, x, y): Pin(self.shell, pic, x, y)
    def record(self, r):
        if not shutil.which('ffmpeg'): return tell('Recording needs ffmpeg', 'Install the package ffmpeg first.', icon='dialog-warning')
        self.rec = Recorder(self, r)

class Picker(Gtk.Window):
    """The frozen screen. Drag an area or click a window: that takes the picture or starts the recording. With Edit on you draw on it first."""
    video = property(lambda self: self.what == 'video')
    def __init__(self, own, pic, what):
        super().__init__(type=Gtk.WindowType.POPUP); self.own = own; self.pic = pic; self.W, self.H = pic.get_width(), pic.get_height(); self.surf = Gdk.cairo_surface_create_from_pixbuf(pic, 1, None); self.what = what; self.edit = False
        self.r = None; self.pull = None; self.tool = None; self.marks = []; self.col = COLOURS[0]; self.xy = (-9, -9); self.hot = None; self.keys = []; self.write = None; self.over = None; self.wins = self.windows(); self.mosaics = {}; self.done = False
        self.set_app_paintable(True); self.set_default_size(self.W, self.H); self.move(0, 0); self.area = Gtk.DrawingArea(); self.add(self.area); self.area.connect('draw', self.draw)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.KEY_PRESS_MASK)
        self.connect('button-press-event', self.down); self.connect('button-release-event', self.up); self.connect('motion-notify-event', self.motion); self.connect('key-press-event', self.key); self.show_all(); self.get_window().raise_(); self.tries = 0; self.take()
    def take(self):
        s = Gdk.Display.get_default().get_default_seat()
        if self.done: return False
        ok = s.grab(self.get_window(), Gdk.SeatCapabilities.ALL, False, Gdk.Cursor.new_from_name(self.get_display(), 'crosshair'), None, None) == Gdk.GrabStatus.SUCCESS
        if ok: _, x, y, _ = self.get_window().get_device_position(s.get_pointer()); self.xy = (x, y); self.aim()
        elif self.tries < 25: self.tries += 1; GLib.timeout_add(40, self.take)   # the shortcut key may still be down
        else: self.end()   # never leave a picture over the screen that no key can close
        return False
    def end(self):
        if self.done: return
        self.done = True; Gdk.Display.get_default().get_default_seat().ungrab(); self.own.top = None; self.destroy()
    def windows(self):
        """Visible windows, top one first, without the shadows apps draw around themselves."""
        s = self.own.shell.scr; s.force_update(); now = s.get_active_workspace(); out = []
        for w in reversed(s.get_windows_stacked()):
            if w.is_minimized() or w.get_window_type() == Wnck.WindowType.DESKTOP or not (w.is_pinned() or (now and w.is_on_workspace(now))): continue
            x, y, a, b = w.get_geometry()
            try: l, r, t, d = self.own.shell.tiler.shadow(w)
            except Exception: l = r = t = d = 0
            x, y, a, b = x + l, y + t, a - l - r, b - t - d; x2, y2 = min(self.W, x + a), min(self.H, y + b); x, y = max(0, x), max(0, y)
            if x2 - x > 20 and y2 - y > 20: out.append((x, y, x2 - x, y2 - y))
        return out
    def aim(self): x, y = self.xy; self.over = next((r for r in self.wins if r[0] <= x < r[0] + r[2] and r[1] <= y < r[1] + r[3]), None) if not self.r and not self.pull else None; self.area.queue_draw()
    # ---- drawing
    def text(self, cr, t, x, y, px=13, c=(1, 1, 1, 1), mid=False, bold=False):
        l = PangoCairo.create_layout(cr); f = Pango.FontDescription('Open Sans Bold' if bold else 'Open Sans'); f.set_absolute_size(px*Pango.SCALE); l.set_font_description(f); l.set_text(t, -1); _, e = l.get_pixel_extents(); cr.move_to(x - (e.width/2 if mid else 0), y); cr.set_source_rgba(*c); PangoCairo.show_layout(cr, l); return e.width, e.height
    def mosaic(self, r):
        """Coarse blocks, then smoothed: what was there cannot be read back."""
        if r not in self.mosaics:
            x, y, w, h = r; p = self.pic.new_subpixbuf(x, y, w, h); n = 14; a, b = max(1, w//n), max(1, h//n)
            self.mosaics[r] = Gdk.cairo_surface_create_from_pixbuf(p.scale_simple(a, b, GdkPixbuf.InterpType.BILINEAR).scale_simple(w, h, GdkPixbuf.InterpType.BILINEAR), 1, None)
            if len(self.mosaics) > 40: self.mosaics = {r: self.mosaics[r]}
        return self.mosaics[r]
    def paint(self, cr):
        """The picture with everything drawn on it; used for the screen and for the file."""
        cr.set_source_surface(self.surf, 0, 0); cr.paint()
        for m in sorted(self.marks, key=lambda m: m['k'] != 'blur'):
            k, p, c = m['k'], m['p'], m['c']; cr.save(); cr.set_line_cap(cairo.LINE_CAP_ROUND); cr.set_line_join(cairo.LINE_JOIN_ROUND); a, b = p[0], p[-1]; x, y, w, h = min(a[0], b[0]), min(a[1], b[1]), abs(a[0] - b[0]), abs(a[1] - b[1])
            if k == 'blur':
                x, y = max(0, int(x)), max(0, int(y)); w, h = min(int(w), self.W - x), min(int(h), self.H - y)
                if w > 2 and h > 2: cr.rectangle(x, y, w, h); cr.clip(); cr.set_source_surface(self.mosaic((x, y, w, h)), x, y); cr.paint()
            elif k == 'box': cr.translate(x, y); rounded(cr, w, h, min(6, w/2, h/2)); cr.set_source_rgb(*c); cr.set_line_width(4); cr.stroke()
            elif k == 'arrow':
                d = math.hypot(b[0] - a[0], b[1] - a[1])
                if d > 3:
                    s = min(24, 8 + d*.2); u, v = (b[0] - a[0])/d, (b[1] - a[1])/d; cr.set_source_rgb(*c); cr.set_line_width(max(3, s*.22)); cr.move_to(*a); cr.line_to(b[0] - u*s*.7, b[1] - v*s*.7); cr.stroke()
                    cr.move_to(*b); cr.line_to(b[0] - u*s - v*s*.5, b[1] - v*s + u*s*.5); cr.line_to(b[0] - u*s*.72, b[1] - v*s*.72); cr.line_to(b[0] - u*s + v*s*.5, b[1] - v*s - u*s*.5); cr.close_path(); cr.set_line_width(2); cr.fill_preserve(); cr.stroke()
            elif k in ('pen', 'mark'):
                cr.move_to(*a)
                for i in range(1, len(p)): q, n = p[i], p[min(i + 1, len(p) - 1)]; e = ((q[0] + n[0])/2, (q[1] + n[1])/2); cr.curve_to(q[0], q[1], q[0], q[1], *e)
                cr.set_line_width(20 if k == 'mark' else 4); cr.set_source_rgba(*c, .42 if k == 'mark' else 1); len(p) > 1 and cr.stroke()
            elif k == 'text' and m['t']:
                for i, line in enumerate(m['t'].split('\n')): [self.text(cr, line, a[0] + dx, a[1] + dy + i*30, 22, (0, 0, 0, .55), bold=True) for dx, dy in ((1, 1), (-1, 1), (0, 2))]; self.text(cr, line, a[0], a[1] + i*30, 22, (*c, 1), bold=True)
            cr.restore()
    def draw(self, _, cr):
        if self.what == 'colour': self.paint(cr); return self.loupe(cr)
        self.paint(cr); r = self.r or self.over; cr.set_fill_rule(cairo.FILL_RULE_EVEN_ODD); cr.rectangle(0, 0, self.W, self.H); r and cr.rectangle(*r); cr.set_source_rgba(0, 0, 0, .48 if self.r else .34); cr.fill(); cr.set_fill_rule(cairo.FILL_RULE_WINDING); self.keys = []
        from widgets import ACC
        if r:
            x, y, w, h = r; cr.set_source_rgb(*(ACC if self.r else (1, 1, 1))); cr.set_line_width(2); cr.rectangle(x - 1, y - 1, w + 2, h + 2); cr.stroke()
            t = f'{int(w)} × {int(h)}'; ty = y - 30 if y > 34 else y + 8; cr.save(); cr.translate(x if y > 34 else x + 8, ty); rounded(cr, 10 + len(t)*7.6, 22, 7); cr.set_source_rgba(.08, .08, .09, .85); cr.fill(); cr.restore(); self.text(cr, t, (x if y > 34 else x + 8) + 9, ty + 2, 12)
        if self.write is not None:
            m = self.write; n = m['t'].split('\n'); tw, _ = self.text(cr, n[-1] or ' ', 0, 0, 22, (0, 0, 0, 0), bold=True) if n[-1] else (0, 0); cr.set_source_rgb(*m['c']); cr.rectangle(m['p'][0][0] + tw + 2, m['p'][0][1] + (len(n) - 1)*30 + 2, 2, 27); cr.fill()
        if self.r and not self.pull:
            if not self.tool:
                for hx, hy, _ in self.handles(): cr.new_path(); cr.arc(hx, hy, 5.5, 0, 7); cr.set_source_rgb(1, 1, 1); cr.fill_preserve(); cr.set_source_rgb(*ACC); cr.set_line_width(2); cr.stroke()
            self.toolbar(cr, self.edit_bar(), ACC)
        elif not self.r and not self.pull: self.toolbar(cr, self.pick_bar(), ACC)
        return False
    def at(self):
        """Colour under the mouse."""
        x, y = min(self.W - 1, max(0, int(self.xy[0]))), min(self.H - 1, max(0, int(self.xy[1]))); i = y*self.pic.get_rowstride() + x*self.pic.get_n_channels(); return tuple(self.dots()[i:i + 3])
    def dots(self):
        if not hasattr(self, 'raw'): self.raw = self.pic.get_pixels()
        return self.raw
    def loupe(self, cr):
        """The few pixels around the mouse, large, with the colour in words."""
        from widgets import ACC
        x, y = int(self.xy[0]), int(self.xy[1]); R, n = 62, 11; cx, cy = x + 88 if x + 170 < self.W else x - 88, y + 88 if y + 190 < self.H else y - 108; self.keys = []; c = self.at()
        cr.save(); cr.arc(cx, cy, R, 0, 7); cr.clip(); cr.set_source_rgb(0, 0, 0); cr.paint(); s = 2*R/n; cr.translate(cx - R - (x - n//2)*s, cy - R - (y - n//2)*s); cr.scale(s, s); cr.set_source_surface(self.surf, 0, 0); cr.get_source().set_filter(cairo.FILTER_NEAREST); cr.paint(); cr.restore()
        cr.rectangle(cx - s/2, cy - s/2, s, s); cr.set_source_rgb(0, 0, 0); cr.set_line_width(3); cr.stroke_preserve(); cr.set_source_rgb(1, 1, 1); cr.set_line_width(1.4); cr.stroke(); cr.new_path(); cr.arc(cx, cy, R, 0, 7); cr.set_source_rgba(0, 0, 0, .5); cr.set_line_width(6); cr.stroke_preserve(); cr.set_source_rgb(1, 1, 1); cr.set_line_width(3); cr.stroke()
        cr.save(); cr.translate(cx - 54, cy + R + 9); rounded(cr, 108, 28, 9); cr.set_source_rgba(.08, .08, .09, .93); cr.fill(); cr.translate(8, 7); rounded(cr, 14, 14, 4); cr.set_source_rgb(*(v/255 for v in c)); cr.fill_preserve(); cr.set_source_rgba(1, 1, 1, .6); cr.set_line_width(1); cr.stroke(); cr.restore(); self.text(cr, '#%02x%02x%02x' % c, cx - 24, cy + R + 13, 13); self.toolbar(cr, self.pick_bar(), ACC); return False
    def edit_bar(self):
        return [(k, t, None, self.tool == k) for k, t in TOOLS] + [None] + [('c', '', c, self.col == c) for c in COLOURS] + [None, ('undo', 'Undo (Ctrl+Z)', None, 0), ('pin', 'Pin on top', 'Pin', 0), ('save', 'Save (Ctrl+S)', 'Save', 0), ('copy', 'Copy (Enter)', 'Copy', 1), None, ('close', 'Close (Esc)', None, 0)]
    def pick_bar(self): return [('photo', 'Take a picture', 'Picture', self.what == 'photo'), ('video', 'Record a video (V)', 'Video', self.video), ('words', 'Copy the words (T)', 'Text', self.what == 'words'), ('colour', 'Copy a colour (C)', 'Colour', self.what == 'colour')] + ([] if self.what == 'colour' else [None, ('full', 'Whole screen (F)', 'Whole screen', 0)]) + ([('sound', 'Sound of the computer', 'Sound on' if self.own.sound else 'Sound off', 0), ('gif', 'A short GIF without sound (G)', 'GIF', self.own.gif)] if self.video else [('edit', 'Draw on it before it is saved (E)', 'Edit', self.edit)] if self.what == 'photo' else []) + [None, ('close', 'Close (Esc)', None, 0)]
    def toolbar(self, cr, items, ACC):
        def wide(i): return 13 if i is None else 26 if i[0] == 'c' else 34 if not i[2] else 26 + self.text(cr, i[2], 0, 0, 13, (0, 0, 0, 0))[0]
        ws = [wide(i) for i in items]; w = sum(ws) + 2*(len(ws) - 1) + 14; h = 46; X, Y, SW, SH = screen_size()
        if self.r:
            rx, ry, rw, rh = self.r; x = min(max(X + 8, rx + rw/2 - w/2), X + SW - w - 8); y = ry + rh + 14
            if y + h + 30 > Y + SH: y = ry - h - 14
            if y < Y + 34: y = ry + rh - h - 40
        else: x, y = X + (SW - w)/2, Y + 34
        cr.save(); cr.translate(x, y); rounded(cr, w, h, 15); cr.set_source_rgba(.085, .085, .095, .93); cr.fill_preserve(); cr.set_source_rgba(1, 1, 1, .16); cr.set_line_width(1); cr.stroke(); cr.restore(); self.keys.append((None, None, (x, y, w, h), '')); q = x + 7; tip = None
        for i, a in zip(items, ws):
            if i is None: cr.set_source_rgba(1, 1, 1, .16); cr.rectangle(q + 6, y + 12, 1, h - 24); cr.fill(); q += a + 2; continue
            k, t, v, on = i; r = (q, y + 6, a, 34); hot = r[0] <= self.xy[0] < r[0] + a and y <= self.xy[1] < y + h; cx, cy = q + a/2, y + h/2
            if k == 'c':
                cr.new_path(); cr.arc(cx, cy, 8, 0, 7); cr.set_source_rgb(*v); cr.fill()
                if on or hot: cr.arc(cx, cy, 11, 0, 7); cr.set_source_rgba(1, 1, 1, .95 if on else .4); cr.set_line_width(1.6); cr.stroke()
            else:
                if on or hot: cr.save(); cr.translate(r[0], r[1]); rounded(cr, a, 34, 10); cr.restore(); cr.set_source_rgba(*((*ACC, .95) if on else (1, 1, 1, .13))); cr.fill()
                if v: self.text(cr, v, cx, y + 13, 13, (1, 1, 1, 1 if k != 'sound' or self.own.sound else .6), mid=True, bold=False)
                else: self.glyph(cr, k, cx, cy)
                if hot and t and not v: tip = (t, cx)
                elif hot and '(' in t: tip = (t, cx)
            self.keys.append((k, v, r, t)); q += a + 2
        hint = tip or (('Click to write, Esc when done', x + w/2) if self.tool == 'text' and self.r else None if self.r else ('Click to copy the colour. Esc stops.' if self.what == 'colour' else 'Draw a box around the text. Esc stops.' if self.what == 'words' else 'Draw a box, or click a window. Esc stops.', x + w/2))
        if hint: tw = self.text(cr, hint[0], 0, 0, 12, (0, 0, 0, 0))[0]; cr.save(); cr.translate(hint[1] - tw/2 - 10, y + h + 7); rounded(cr, tw + 20, 23, 8); cr.set_source_rgba(.085, .085, .095, .85); cr.fill(); cr.restore(); self.text(cr, hint[0], hint[1], y + h + 10, 12, (1, 1, 1, .95), mid=True)
    def glyph(self, cr, k, x, y):
        cr.save(); cr.translate(x, y); cr.set_source_rgb(1, 1, 1); cr.set_line_width(1.8); cr.set_line_cap(cairo.LINE_CAP_ROUND); cr.set_line_join(cairo.LINE_JOIN_ROUND); L = lambda *p: (cr.move_to(*p[0]), [cr.line_to(*q) for q in p[1:]], cr.stroke())
        if k == 'arrow': L((-7, 7), (7, -7)); L((-1, -7), (7, -7), (7, 1))
        elif k == 'box': cr.translate(-8, -6.5); rounded(cr, 16, 13, 3); cr.stroke()
        elif k == 'pen': L((-7, 7), (-6, 3), (4, -7), (7, -4), (-3, 6), (-7, 7)); L((1.5, -4.5), (4.5, -1.5))
        elif k == 'mark': cr.set_line_width(6); cr.set_source_rgba(1, 1, 1, .5); L((-6, 5), (6, 5)); cr.set_line_width(1.8); cr.set_source_rgb(1, 1, 1); L((-3, 1), (3, -8), (7, -5), (1, 3), (-3, 1))
        elif k == 'text': L((-6, -4), (-6, -7), (6, -7), (6, -4)); L((0, -7), (0, 7)); L((-3, 7), (3, 7))
        elif k == 'blur': [(cr.set_source_rgba(1, 1, 1, (.95, .35, .65)[(i*2 + j) % 3]), cr.rectangle(-7.5 + i*5, -7.5 + j*5, 4.4, 4.4), cr.fill()) for i in range(3) for j in range(3)]
        elif k == 'undo': cr.arc(0, 1, 6, -2.3, 2.2); cr.stroke(); L((-4.5, -8), (-4.3, -3.4), (.2, -3.4))
        elif k == 'close': L((-5, -5), (5, 5)); L((-5, 5), (5, -5))
        cr.restore()
    def handles(self): x, y, w, h = self.r; return [(x + w*a/2, y + h*b/2, (a, b)) for a in range(3) for b in range(3) if (a, b) != (1, 1)]
    # ---- hands
    def motion(self, _, e):
        x, y = min(max(0, e.x_root), self.W), min(max(0, e.y_root), self.H); self.xy = (x, y); p = self.pull
        if p:
            k = p['k']; fx, fy = p['from']
            if k == 'new' and abs(x - fx) + abs(y - fy) > 5: self.over = None; self.r = (int(min(x, fx)), int(min(y, fy)), max(1, int(abs(x - fx))), max(1, int(abs(y - fy))))
            elif k == 'move': a, b, w, h = p['r']; self.r = (int(min(max(0, a + x - fx), self.W - w)), int(min(max(0, b + y - fy), self.H - h)), w, h)
            elif k == 'size':
                a, b, w, h = p['r']; l, t, r, d = a, b, a + w, b + h; i, j = p['at']; l, r = (x, r) if i == 0 else (l, x) if i == 2 else (l, r); t, d = (y, d) if j == 0 else (t, y) if j == 2 else (t, d); self.r = (int(min(l, r)), int(min(t, d)), max(4, int(abs(r - l))), max(4, int(abs(d - t))))
            elif k == 'draw': m = p['m']; m['p'].append((x, y)) if m['k'] in ('pen', 'mark') else m.update(p=[m['p'][0], (x, y)])
        self.aim(); self.shape(); return True
    def shape(self):
        n = 'crosshair'; x, y = self.xy
        if any(r[0] <= x < r[0] + r[2] and r[1] <= y < r[1] + r[3] for _, _, r, _ in self.keys): n = 'pointer' if any(k and r[0] <= x < r[0] + r[2] for k, _, r, _ in self.keys) else 'default'
        elif self.r and not self.tool:
            h = next((c for a, b, c in self.handles() if abs(a - x) < 11 and abs(b - y) < 11), None); X, Y, w, q = self.r; n = {(0, 0): 'nwse-resize', (2, 2): 'nwse-resize', (0, 2): 'nesw-resize', (2, 0): 'nesw-resize', (1, 0): 'ns-resize', (1, 2): 'ns-resize', (0, 1): 'ew-resize', (2, 1): 'ew-resize'}[h] if h else 'move' if X <= x < X + w and Y <= y < Y + q else n
        elif self.tool == 'text': n = 'text'
        if n != getattr(self, 'cur', None): self.cur = n; Gdk.Display.get_default().get_default_seat().grab(self.get_window(), Gdk.SeatCapabilities.ALL, False, Gdk.Cursor.new_from_name(self.get_display(), n), None, None)
    def down(self, _, e):
        x, y = self.xy = (e.x_root, e.y_root)
        if e.type != Gdk.EventType.BUTTON_PRESS:
            if self.r and not self.tool: self.pull = None; self.do('copy')
            return True
        if e.button == 3: self.back(); return True
        if e.button != 1: return True
        k = next((i for i in reversed(self.keys) if i[2][0] <= x < i[2][0] + i[2][2] and i[2][1] <= y < i[2][1] + i[2][3]), None)
        if k: k[0] and self.do(k[0], k[1]); return True
        if self.what == 'colour': c = self.at(); self.end(); self.own.colour(c); return True
        self.finish_text(); r = self.r
        if r and self.tool == 'text': self.write = dict(k='text', p=[(x, y - 15)], c=self.col, t=''); self.marks.append(self.write)
        elif r and self.tool: m = dict(k=self.tool, p=[(x, y)], c=self.col if self.tool != 'mark' or self.col != COLOURS[4] else COLOURS[1]); self.marks.append(m); self.pull = dict(k='draw', m=m); self.pull['from'] = (x, y)
        else:
            h = next((c for a, b, c in self.handles() if abs(a - x) < 11 and abs(b - y) < 11), None) if r else None
            self.pull = dict(k='size', at=h, r=r) if h else dict(k='move', r=r) if r and r[0] <= x < r[0] + r[2] and r[1] <= y < r[1] + r[3] else dict(k='new', was=self.over); self.pull['from'] = (x, y)
            if self.pull['k'] == 'new' and not self.marks: self.r = None
        self.area.queue_draw(); return True
    def up(self, _, e):
        p, self.pull = self.pull, None
        if p and p['k'] == 'new' and not self.r and p['was']: self.r = p['was']
        if p and p['k'] == 'draw' and len(p['m']['p']) < 2 and p['m'] in self.marks: self.marks.remove(p['m'])
        if self.r and (self.r[2] < 5 or self.r[3] < 5): self.r = None
        if p and p['k'] == 'new' and self.r: self.picked()
        else: self.aim()
        return True
    def picked(self):
        """The area is known: nothing more to press, unless drawing was asked for."""
        if self.video: r = self.r; self.end(); self.own.record(r)
        elif self.what == 'words': p = self.picture(); self.end(); self.own.read(p)
        elif self.edit: self.aim()
        else: self.do('take')
    def finish_text(self):
        if self.write is not None and not self.write['t'].strip(): self.marks.remove(self.write)
        self.write = None
    def back(self):
        if self.write is not None: self.finish_text()
        elif self.tool: self.tool = None
        elif self.r: self.r = None; self.marks = []
        else: return self.end()
        self.aim()
    def do(self, k, v=None):
        if k != 'c': self.finish_text()
        if k == 'c':
            self.col = v
            if self.write is not None: self.write['c'] = v
        elif k in dict(TOOLS): self.tool = None if self.tool == k else k
        elif k == 'undo': self.marks and self.marks.pop()
        elif k in ('photo', 'video', 'words', 'colour'): self.what = k; self.over = None
        elif k == 'gif': self.own.gif = not self.own.gif
        elif k == 'pin': p = self.picture(); x, y = self.r[:2]; self.end(); return self.own.pin(p, x, y)
        elif k == 'edit': self.edit = not self.edit
        elif k == 'sound': self.own.sound = not self.own.sound
        elif k == 'full': X, Y, W, H = screen_size(); self.r = (X, Y, W, H); return self.picked()
        elif k == 'close': return self.end()
        elif k in ('save', 'copy', 'take'):
            p = self.picture(); at = self.r[:2]; self.end()
            if k != 'save': c = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD); c.set_image(p); c.store()
            if k == 'copy': return tell('Picture copied', 'Paste it anywhere with Ctrl+V.')
            f = free(os.path.join(folder(GLib.UserDirectory.DIRECTORY_PICTURES, 'Pictures/Screenshots'), f'Screenshot {stamp()}.png'))
            def write():
                try: p.savev(f, 'png', [], []); return None
                except GLib.Error as x: return x.message
            return bg(write, lambda bad: tell('Could not save the picture', bad, icon='dialog-warning') if bad else tell('Picture saved and copied' if k == 'take' else 'Picture saved', os.path.basename(f), f, pin=lambda: self.own.pin(p, *at)))
        self.aim()
    def picture(self):
        x, y, w, h = self.r; x, y = max(0, x), max(0, y); w, h = min(w, self.W - x), min(h, self.H - y); s = cairo.ImageSurface(cairo.FORMAT_RGB24, w, h); cr = cairo.Context(s); cr.translate(-x, -y); self.paint(cr); return Gdk.pixbuf_get_from_surface(s, 0, 0, w, h)
    def key(self, _, e):
        k = e.keyval; ctrl = e.state & Gdk.ModifierType.CONTROL_MASK; low = Gdk.keyval_name(Gdk.keyval_to_lower(k)) or ''
        if k == Gdk.KEY_Escape: self.back() if self.write is not None else self.end()     # only while writing a text it ends the text first
        elif self.write is not None and not ctrl:
            m = self.write; u = Gdk.keyval_to_unicode(k)
            if k == Gdk.KEY_BackSpace: m['t'] = m['t'][:-1]
            elif k in (Gdk.KEY_Return, Gdk.KEY_KP_Enter): m['t'] += '\n'
            elif u >= 32 and u != 127: m['t'] += chr(u)
            self.area.queue_draw()
        elif ctrl and low == 'z': self.do('undo')
        elif self.r and (k in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) or ctrl and low == 'c'): self.do('copy')
        elif self.r and ctrl and low == 's': self.do('save')
        elif self.r and not ctrl and low in ('a', 'b', 'p', 'h', 't', 'x'): self.do(dict(a='arrow', b='box', p='pen', h='mark', t='text', x='blur')[low])
        elif low == 'e' and not self.r and self.what == 'photo': self.do('edit')
        elif low == 'g' and not self.r and self.video: self.do('gif')
        elif low in ('p', 'v', 't', 'c') and not self.r and not ctrl: self.do(dict(p='photo', v='video', t='words', c='colour')[low])
        elif self.what == 'colour' and k in (Gdk.KEY_Return, Gdk.KEY_KP_Enter): c = self.at(); self.end(); self.own.colour(c)
        elif self.what == 'colour' and k in (Gdk.KEY_Left, Gdk.KEY_Right, Gdk.KEY_Up, Gdk.KEY_Down): x, y = self.xy; self.xy = (x + (k == Gdk.KEY_Right) - (k == Gdk.KEY_Left), y + (k == Gdk.KEY_Down) - (k == Gdk.KEY_Up)); self.area.queue_draw()
        elif (low == 'f' or not self.r and k in (Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_Print)) and self.what != 'colour': self.do('full')
        elif self.r and k in (Gdk.KEY_Left, Gdk.KEY_Right, Gdk.KEY_Up, Gdk.KEY_Down): x, y, w, h = self.r; self.r = (min(max(0, x + (k == Gdk.KEY_Right) - (k == Gdk.KEY_Left)), self.W - w), min(max(0, y + (k == Gdk.KEY_Down) - (k == Gdk.KEY_Up)), self.H - h), w, h); self.area.queue_draw()
        return True

class Recorder(Glass):
    """Films the area, shows a small pill with the time. Never inside the picture."""
    radius = 17
    def __init__(self, own, r):
        super().__init__(Gdk.WindowTypeHint.NOTIFICATION); self.own = own; self.gif = own.gif; x, y, w, h = r; self.r = (x, y, max(16, w - w % 2), max(16, h - h % 2)); self.p = None; self.t0 = None; self.over = False; self.bad = None
        self.set_accept_focus(False); self.set_keep_above(True); dot = Gtk.DrawingArea(); dot.set_size_request(12, 12); dot.set_valign(Gtk.Align.CENTER); dot.connect('draw', lambda _, cr: (cr.arc(6, 6, 5, 0, 7), cr.set_source_rgba(1, .27, .27, 1 if self.t0 is None or int(time.monotonic()*1.4) % 2 else .45), cr.fill()) and False); self.dot = dot
        self.num = label('0:00', ell=False); self.num.set_width_chars(5); self.add(pad(box(False, 9, dot, self.num, btn(sym('media-playback-stop', 14), self.stop, 'round', tip='Stop')), 6, 8, 6, 14)); self.get_child().show_all()
        _, n = self.get_preferred_size(); X, Y, W, H = screen_size(); a, b = n.width, n.height; cx = min(max(X + 8, x + w//2 - a//2), X + W - a - 8); self.where = (cx, y - b - 12) if y - b - 12 >= Y + 4 else (cx, y + h + 12) if y + h + b + 12 <= Y + H - 4 else (x + w + 12, y + 8) if x + w + a + 12 <= X + W else (x - a - 12, y + 8) if x - a - 12 >= X else None
        at = self.where or (X + (W - a)//2, Y + (H - b)//2); self.grab_back(*at, a, b); self.move(*at); self.show(); self.move(*at); GLib.timeout_add(120, self.count)
    def grab_back(self, x, y, w, h): self.spot_at = (x, y); self.back = Scene.grab(x, y, w, h)
    def line(self): return None if self.t0 is None else self.clock()
    def clock(self): s = int(time.monotonic() - self.t0); return f'{s//60}:{s % 60:02}'
    def count(self):
        if self.over: return False
        if not self.where: self.hide()   # the whole screen is filmed: the clock at the bottom shows the time instead
        GLib.timeout_add(180, self.roll); return False
    def roll(self):
        if self.over: return False
        x, y, w, h = self.r; self.file = free(os.path.join(folder(GLib.UserDirectory.DIRECTORY_VIDEOS, 'Videos/Recordings'), f'Recording {stamp()}.mp4')); snd = []
        if self.gif: self.final = os.path.splitext(self.file)[0] + '.gif'; self.file = os.path.join(tempfile.mkdtemp(prefix='glassbar-'), 'film.mp4')
        if self.own.sound and not self.gif:
            s = sh('pactl', 'get-default-sink').strip()
            if s: snd = ['-thread_queue_size', '1024', '-f', 'pulse', '-i', s + '.monitor', '-c:a', 'aac', '-b:a', '160k']
        cmd = ['ffmpeg', '-hide_banner', '-loglevel', 'error', '-nostats', '-y', '-thread_queue_size', '512', '-f', 'x11grab', '-framerate', '30', '-video_size', f'{w}x{h}', '-i', f"{os.environ.get('DISPLAY', ':0')}+{x},{y}", *snd, '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '23', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', self.file]
        self.p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True); self.t0 = time.monotonic(); self.err = ''; bg(self.p.stderr.read, self.gone); GLib.timeout_add(500, self.tick); return False
    def tick(self):
        if self.over or self.t0 is None: return False
        if self.gif and time.monotonic() - self.t0 > 30: self.stop(); return False     # longer ones get far too big
        self.num.set_text(self.clock()); self.dot.queue_draw(); self.own.shell.status.tick(); return True
    def stop(self):
        if self.over: return
        self.over = True; self.hide()
        if not self.p: self.own.rec = None; self.destroy(); return
        try: self.p.stdin.write('q'); self.p.stdin.flush()
        except (OSError, ValueError): pass
        GLib.timeout_add_seconds(20, self.force)
    def force(self): self.p.poll() is None and self.p.send_signal(signal.SIGINT); return False
    def gone(self, err):
        """ffmpeg ended, by us or by itself."""
        def end(code):
            self.own.rec = None; self.over = True; self.own.shell.status.tick(); ok = os.path.exists(self.file) and os.path.getsize(self.file) > 1000
            if ok and self.gif: self.own.shell.osd.pop('camera-video', None, 'Making the GIF…'); bg(lambda: small(self.file, self.final), lambda bad: tell('The GIF did not work', bad, icon='dialog-warning') if bad else tell('GIF saved', f'{os.path.basename(self.final)}, {os.path.getsize(self.final)/1e6:.1f} MB', self.final, 'camera-video'))
            elif ok: tell('Recording saved', os.path.basename(self.file), self.file, 'camera-video')
            else: tell('Recording did not work', (err or 'ffmpeg stopped').strip().splitlines()[-1][:180], icon='dialog-warning')
            self.destroy()
        bg(self.p.wait, end)

def small(film, out):
    """A film as a GIF: 12 pictures a second, at most 800 wide, with its own colours. None when it worked."""
    try: r = subprocess.run(['nice', 'ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-i', film, '-vf', "fps=12,scale='min(800,iw)':-2:flags=lanczos,split[a][b];[a]palettegen=max_colors=160:stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle", '-threads', '2', out], capture_output=True, text=True, timeout=180); return None if r.returncode == 0 else (r.stderr.strip().splitlines() or ['ffmpeg stopped'])[-1][:180]
    except (OSError, subprocess.TimeoutExpired) as e: return str(e)[:180]
    finally: shutil.rmtree(os.path.dirname(film), ignore_errors=True)
