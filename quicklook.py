"""Quick look: Space on a file in Thunar, or a right-click in Nemo, shows it at once, without opening an app. Loaded by glassbar.py."""
import io, os, re, shutil, subprocess, tarfile, time, zipfile
from gi.repository import Gtk, Gdk, GdkPixbuf, Gio, GLib, Pango
from PIL import Image, ImageOps
import desk
from __main__ import Popup, Scene, bg, box, btn, sym, label, pad, cls, app_img, rounded, screen_size

ACT = 'glassbar-look'; THUNAR = GLib.get_user_config_dir() + '/Thunar'; NEMO = GLib.get_user_data_dir() + f'/nemo/actions/{ACT}.nemo_action'
def size(n):
    for u in ('bytes', 'KB', 'MB', 'GB'):
        if n < 1000 or u == 'GB': return f'{n:.0f} {u}' if u in ('bytes', 'KB') or n >= 100 else f'{n:.1f} {u}'
        n /= 1000
def run(*a, t=8):
    try: return subprocess.run(a, capture_output=True, timeout=t, stdin=subprocess.DEVNULL).stdout
    except (OSError, subprocess.TimeoutExpired): return b''
def nemo(on):
    """An entry in Nemo's right-click menu. Space is taken there, and an action cannot have a key. Nemo sees it at once."""
    if not on: return os.path.exists(NEMO) and os.remove(NEMO)
    os.makedirs(os.path.dirname(NEMO), exist_ok=True)
    with open(NEMO, 'w', encoding='utf8') as h: h.write('[Nemo Action]\nActive=true\nName=Quick look\nComment=Show the file without opening an app\nExec=gapplication launch org.glassbar.Shell %F\nIcon-Name=edit-find-symbolic\nSelection=notnone\nExtensions=any;\nQuote=double\n')
SCRIPT = '#!/bin/sh\n# Quick look (glassbar)\nexec gapplication launch org.glassbar.Shell "$@"\n'
CONF, DATA = GLib.get_user_config_dir(), GLib.get_user_data_dir()
MENU = {   # the right-click menus of the other file managers: what to say, where the entry goes, what is in it
    'nautilus': ('Right-click a file, Scripts, "Quick look"', DATA + '/nautilus/scripts/Quick look', SCRIPT), 'caja': ('Right-click a file, Scripts, "Quick look"', CONF + '/caja/scripts/Quick look', SCRIPT),
    'dolphin': ('Right-click a file in Dolphin, "Quick look"', DATA + '/kio/servicemenus/glassbar-look.desktop', '[Desktop Entry]\nType=Service\nMimeType=all/allfiles;inode/directory;\nX-KDE-ServiceTypes=KonqPopupMenu/Plugin\nX-KDE-Priority=TopLevel\nActions=look;\n\n[Desktop Action look]\nName=Quick look\nIcon=edit-find\nExec=gapplication launch org.glassbar.Shell %F\n'),
    'pcmanfm-qt': ('Right-click a file, "Quick look"', DATA + '/file-manager/actions/glassbar-look.desktop', '[Desktop Entry]\nType=Action\nName=Quick look\nIcon=edit-find\nProfiles=look;\n\n[X-Action-Profile look]\nMimeTypes=all/all;\nExec=gapplication launch org.glassbar.Shell %F\n')}
MENU['nemo'] = 'Right-click a file in Nemo, "Quick look"', NEMO, None
WHERE = MENU.get(desk.FILES, ('Needs a file manager that glassbar knows',))[0]
def menu(on):
    _, f, t = MENU[desk.FILES]
    if on: os.makedirs(os.path.dirname(f), exist_ok=True); open(f, 'w', encoding='utf8').write(t); os.chmod(f, 0o755)
    elif os.path.exists(f): os.remove(f)
def hook(on=True):
    """Space in Thunar. Its own actions and keys stay as they are. The key counts from the next start of Thunar, it reads that file only once."""
    if desk.FILES == 'nemo': return nemo(on)
    if desk.FILES in MENU: return menu(on)
    u, a = THUNAR + '/uca.xml', THUNAR + '/accels.scm'; os.makedirs(THUNAR, exist_ok=True); rd = lambda f: open(f, encoding='utf8').read() if os.path.exists(f) else ''
    def wr(f, s):
        with open(f + '.new', 'w', encoding='utf8') as h: h.write(s)
        os.replace(f + '.new', f)
    s = rd(u); mine = re.compile(r'\s*<action>(?:(?!</action>).)*<unique-id>' + ACT + r'</unique-id>.*?</action>', re.S)
    if on and ACT not in s:
        if s and '</actions>' not in s: return
        if not s: s = next((rd(f) for f in ('/etc/xdg/Thunar/uca.xml',) if '</actions>' in rd(f)), '<?xml version="1.0" encoding="UTF-8"?>\n<actions>\n</actions>\n')
        wr(u, s.replace('</actions>', f'''<action>
	<icon>edit-find</icon>
	<name>Quick look</name>
	<submenu></submenu>
	<unique-id>{ACT}</unique-id>
	<command>gapplication launch org.glassbar.Shell %F</command>
	<description>Show the file without opening an app</description>
	<range>*</range>
	<patterns>*</patterns>
	<directories/><audio-files/><image-files/><other-files/><text-files/><video-files/>
</action>
</actions>''', 1))
    elif not on and ACT in s: wr(u, mine.sub('', s))
    s = rd(a); line = f'(gtk_accel_path "<Actions>/ThunarActions/uca-action-{ACT}" "space")'; rest = [l for l in s.splitlines() if ACT not in l]
    if on and line not in s: wr(a, '\n'.join(rest + [line]) + '\n')
    elif not on and ACT in s: wr(a, '\n'.join(rest) + '\n')

class Look(Popup):
    radius = 18
    def __init__(self, shell):
        super().__init__(shell); self.files = []; self.n = 0; self.page = 1; self.turn = 0; self.name = label('', 'wday', chars=1); self.info = label('', 'dim', 'small', chars=1)
        top = box(False, 8, sym('edit-find', 16)); top.pack_start(box(True, 0, self.name, self.info), True, True, 4); self.num = label('', 'dim', 'small', ell=False); top.pack_start(self.num, False, False, 4)
        self.prev, self.next = btn(sym('go-previous', 15), lambda: self.step(-1), 'pill', tip='Previous (←)'), btn(sym('go-next', 15), lambda: self.step(1), 'pill', tip='Next (→)')
        for b in (self.prev, self.next, btn(label('Open', ell=False), self.launch, 'pill', tip='Enter'), btn(sym('window-close', 14), self.close_, 'pill', tip='Space')): b.set_valign(Gtk.Align.CENTER); top.pack_start(b, False, False, 0)
        self.hold = Gtk.EventBox(visible_window=False); self.add(pad(box(True, 12, top, self.hold), 14, 14, 14, 14)); self.hold.add_events(Gdk.EventMask.SCROLL_MASK)
    def place(self, X, Y, W, H, w, h): return X + (W - w)//2, Y + max(8, (H - 60 - h)//2)
    def grab_back(self, x, y, w, h): self.spot_at = (x, y); self.back = Scene.grab(*screen_size())
    def show_files(self, files):
        files = [f for f in files if os.path.exists(f)]
        if not files: return
        if self.get_visible(): return self.close_()   # Space again
        if len(files) > 1: self.files, self.n = files, 0
        else:   # one file: the arrows walk through its folder, in the order Thunar shows
            d = os.path.dirname(files[0]) or '/'; key = lambda n: [int(x) if x.isdigit() else x.lower() for x in re.split(r'(\d+)', n)]
            try: l = [n for n in os.listdir(d) if not n.startswith('.') or n == os.path.basename(files[0])]
            except OSError: l = [os.path.basename(files[0])]
            l.sort(key=lambda n: (not os.path.isdir(os.path.join(d, n)), key(n))); self.files = [os.path.join(d, n) for n in l]; self.n = self.files.index(files[0]) if files[0] in self.files else 0
            if files[0] not in self.files: self.files = files
        self.page = 1; self.toggle()
    def refresh(self): self.load()
    def step(self, n):
        if 0 <= self.n + n < len(self.files): self.n += n; self.page = 1; self.load()
    def launch(self):
        f = self.files[self.n]; self.close_()
        try: Gio.AppInfo.launch_default_for_uri(GLib.filename_to_uri(f), None)
        except GLib.Error as e: print(e.message)
    def key(self, w, e):
        k = e.keyval
        if k in (Gdk.KEY_space, Gdk.KEY_Escape): self.close_()
        elif k in (Gdk.KEY_Return, Gdk.KEY_KP_Enter): self.launch()
        elif k in (Gdk.KEY_Left, Gdk.KEY_Right): self.step(1 if k == Gdk.KEY_Right else -1)
        elif k in (Gdk.KEY_Up, Gdk.KEY_Down, Gdk.KEY_Page_Up, Gdk.KEY_Page_Down):
            d = 1 if k in (Gdk.KEY_Down, Gdk.KEY_Page_Down) else -1; c = self.hold.get_child()
            if self.pages > 1 and 1 <= self.page + d <= self.pages: self.page += d; self.load()
            elif isinstance(c, Gtk.ScrolledWindow): a = c.get_vadjustment(); a.set_value(a.get_value() + d*(a.get_page_size()*.9 if k in (Gdk.KEY_Page_Down, Gdk.KEY_Page_Up) else 60))
        else: return super().key(w, e)
        return True
    def load(self):
        f = self.files[self.n]; self.turn += 1; me = self.turn; self.pages = 1; many = len(self.files) > 1; self.name.set_text(os.path.basename(f) or f); self.name.set_tooltip_text(f); self.info.set_text('…'); self.num.set_text(f'{self.n + 1} of {len(self.files)}' if many else ''); self.prev.set_sensitive(self.n > 0); self.next.set_sensitive(self.n < len(self.files) - 1)
        if not self.hold.get_child(): self.put(self.plain(f))
        X, Y, W, H = screen_size(); room = (int(W*.72), int(H*.74)); page = self.page
        def got(r):
            if me != self.turn: return
            kind, v, info, self.pages = r; self.info.set_text(info); self.put(self.picture(v) if kind == 'pic' else self.words(v) if kind == 'text' else self.plain(f, v))
        bg(lambda: self.read(f, room, page), got)
    def put(self, w):
        c = self.hold.get_child(); c and c.destroy(); self.hold.add(w); w.show_all(); self.resize(1, 1)
        if self.get_visible(): GLib.idle_add(self.centre)
    def centre(self): n = self.get_preferred_size()[1]; self.move(*self.place(*screen_size(), n.width, n.height)); self.queue_draw(); return False
    # ---- reading, away from the window
    def read(self, f, room, page):
        """(kind, content, line below the name, pages). Never raises."""
        try:
            s = os.stat(f); when = time.strftime('%-d %b %Y', time.localtime(s.st_mtime))
            if os.path.isdir(f):
                l = sorted(os.listdir(f), key=str.lower); l = [n for n in l if not n.startswith('.')]; return 'plain', [n + ('/' if os.path.isdir(os.path.join(f, n)) else '') for n in l[:12]] + ([f'and {len(l) - 12} more'] if len(l) > 12 else []), f"Folder  ·  {len(l)} item{'s'*(len(l) != 1)}  ·  {when}", 1
            if not os.path.isfile(f): return 'plain', [], 'Not a normal file', 1
            t = Gio.content_type_guess(f, None)[0] or ''; what = Gio.content_type_get_description(t) or 'File'; base = f'{what}  ·  {size(s.st_size)}  ·  {when}'
            if t.startswith('image/'):
                if t == 'image/svg+xml': p = GdkPixbuf.Pixbuf.new_from_file_at_size(f, *(min(r, 900) for r in room)); return 'pic', p, base, 1
                im = Image.open(f); w, h = im.size; im.draft('RGB', room); im = ImageOps.exif_transpose(im); im.thumbnail(room, Image.LANCZOS); return 'pic', self.pix(im), f'{w} × {h}  ·  {base}', 1
            if t == 'application/pdf' and shutil.which('pdftoppm'):
                m = re.search(rb'Pages:\s+(\d+)', run('pdfinfo', f)); n = int(m[1]) if m else 1; d = run('pdftoppm', '-png', '-f', str(page), '-l', str(page), '-scale-to-x', '-1', '-scale-to-y', str(room[1]), f)
                if d: im = Image.open(io.BytesIO(d)); im.thumbnail(room, Image.LANCZOS); return 'pic', self.pix(im), f'Page {page} of {n}' + ('  (↑ ↓)' if n > 1 else '') + f'  ·  {base}', n
            if t.startswith(('video/', 'audio/')) and shutil.which('ffprobe'):
                g = run('ffprobe', '-v', 'error', '-show_entries', 'format=duration:stream=width,height', '-of', 'default=nw=1', f).decode(errors='replace'); m = re.search(r'duration=([\d.]+)', g); sec = float(m[1]) if m else 0; z = re.search(r'width=(\d+)\nheight=(\d+)', g); long = f'{int(sec)//60}:{int(sec) % 60:02}  ·  ' if sec else ''
                d = run('ffmpeg', '-v', 'error', '-ss', str(sec*.1 if t.startswith('video/') else 0), '-i', f, '-frames:v', '1', '-vf', f'scale=w={room[0]}:h={room[1]}:force_original_aspect_ratio=decrease', '-c:v', 'png', '-f', 'image2pipe', '-', t=12)
                if d: im = Image.open(io.BytesIO(d)); im.thumbnail(room if t.startswith('video/') else (420, 420)); return 'pic', self.pix(im), long + (f'{z[1]} × {z[2]}  ·  ' if z and t.startswith('video/') else '') + base, 1
                return 'plain', [], long + base, 1
            if zipfile.is_zipfile(f) and not re.search('officedocument|opendocument|epub', t): n = zipfile.ZipFile(f).namelist(); return 'plain', n[:12] + ([f'and {len(n) - 12} more'] if len(n) > 12 else []), f'{len(n)} files inside  ·  {base}', 1
            with open(f, 'rb') as h: d = h.read(200_000)
            if b'\0' not in d[:8000]:
                try: return 'text', d.decode('utf8', 'strict' if len(d) < 200_000 else 'ignore') or '(empty)', base, 1
                except UnicodeDecodeError:
                    if t.startswith('text/'): return 'text', d.decode('latin1'), base, 1
            return 'plain', [], base, 1
        except Exception as e: return 'plain', [], 'Cannot be read: ' + (getattr(e, 'strerror', None) or str(e) or 'unknown')[:120], 1
    def pix(self, im): im = im.convert('RGBA'); return GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(im.tobytes()), GdkPixbuf.Colorspace.RGB, True, 8, im.width, im.height, im.width*4)
    # ---- showing
    def picture(self, p):
        w, h = p.get_width(), p.get_height(); a = Gtk.DrawingArea(); a.set_size_request(max(w, 420), h); a.set_halign(Gtk.Align.CENTER)
        def draw(a, cr):
            x = (a.get_allocated_width() - w)//2; cr.translate(x, 0); rounded(cr, w, h, min(10, w/2, h/2)); cr.clip()
            if p.get_has_alpha() and w > 0: cr.set_source_rgba(1, 1, 1, .06); cr.paint()
            Gdk.cairo_set_source_pixbuf(cr, p, 0, 0); cr.paint(); return False
        a.connect('draw', draw); return a
    def words(self, s):
        v = Gtk.TextView(editable=False, cursor_visible=False, monospace=True, wrap_mode=Gtk.WrapMode.WORD_CHAR, left_margin=14, right_margin=14, top_margin=12, bottom_margin=12); v.set_can_focus(False); v.get_buffer().set_text(s.replace('\0', ' ')); cls(v, 'looktext'); W, H = screen_size()[2:]; sc = cls(Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER), 'card'); sc.add(v); sc.set_size_request(min(820, W - 160), min(max(160, 36 + 18*sum(1 + len(l)//100 for l in s[:20000].split('\n'))), int(H*.68))); return sc
    def plain(self, f, lines=()):
        t = 'inode/directory' if os.path.isdir(f) else Gio.content_type_guess(f, None)[0]; i = app_img(Gio.content_type_get_icon(t), 112); b = box(False, 24, pad(i, 10, 10, 10, 14))
        if lines: b.pack_start(box(True, 5, *(label(x, 'dim', chars=1) for x in lines)), True, True, 0); b.set_size_request(480, -1); b.get_children()[-1].set_valign(Gtk.Align.CENTER)
        else: b.set_halign(Gtk.Align.CENTER); b.set_size_request(-1, 170)
        o = box(True, 0, b); o.set_size_request(480, -1); return o
