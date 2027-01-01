"""Pictures people choose: login picture, wallpaper, start logo. Everything is decoded and written anew, nothing foreign is copied as it is.
Their own files live in ./mine, the shipped ones stay untouched."""
import glob, hashlib, io, os, re, shutil, socket, urllib.error, urllib.parse, urllib.request
from PIL import Image, ImageDraw, ImageFilter, ImageOps, ImageStat
HERE = os.path.dirname(os.path.realpath(__file__)); MINE = HERE + '/mine'; LOGIN = MINE + '/login'; HOME = os.path.expanduser('~'); LIMIT = 25 << 20
Image.MAX_IMAGE_PIXELS = 60_000_000
class Oops(Exception): """Text for the person, not for a log."""

def fetch(url, deep=True):
    """The picture behind a web link. A link to a page works too when the page names its picture."""
    url = url.strip()
    if '://' not in url: url = 'https://' + url
    u = urllib.parse.urlsplit(url)
    if u.scheme not in ('http', 'https') or not u.hostname: raise Oops('That is not a web link.')
    url = urllib.parse.urlunsplit((u.scheme, u.netloc.encode('idna').decode() if not u.netloc.isascii() else u.netloc, urllib.parse.quote(u.path, safe="/%:@!$&'()*+,;=~-._"), urllib.parse.quote(u.query, safe="/%:@!$&'()*+,;=~-._?[]"), ''))
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) glassbar', 'Accept': 'image/png,image/jpeg,image/webp,image/*;q=.9,text/html;q=.5'}), timeout=15) as r:
            if r.geturl().split(':')[0] not in ('http', 'https'): raise Oops('That is not a web link.')
            data = r.read(LIMIT + 1); kind = r.headers.get_content_type(); at = r.geturl()
    except urllib.error.HTTPError as e: raise Oops({404: 'Nothing found at that link.', 401: 'That link needs a login.', 403: 'That site does not hand out the picture. Save it and choose the file.'}.get(e.code, f'The site answered with error {e.code}.'))
    except (urllib.error.URLError, socket.timeout, TimeoutError): raise Oops('No answer. Check the link and your connection.')
    except (OSError, ValueError, UnicodeError, __import__('http.client').client.HTTPException): raise Oops('That link does not work.')
    if len(data) > LIMIT: raise Oops('That picture is too big (over 25 MB).')
    if kind == 'text/html' or data[:200].lstrip().lower().startswith((b'<!doctype html', b'<html')):
        import html
        for tag in re.findall(rb'<meta\s[^>]*>', data[:600_000], re.I) if deep else ():
            if re.search(rb'(og:image|twitter:image)(:secure_url)?["\'\s]', tag, re.I):
                m = re.search(rb'content\s*=\s*("([^"]*)"|\'([^\']*)\')', tag, re.I)
                if m: return fetch(urllib.parse.urljoin(at, html.unescape((m[2] or m[3] or b'').decode('utf8', 'replace'))), False)
        raise Oops('That is a web page, not a picture. Right-click the picture and copy its link.')
    return data

def read(src):
    """bytes or a path to an RGBA picture, turned the right way up."""
    try:
        if not isinstance(src, bytes):
            if os.path.getsize(src) > LIMIT*4: raise Oops('That file is too big.')
            with open(src, 'rb') as f: src = f.read()
        if b'<svg' in src[:2000].lower():
            import gi; gi.require_version('GdkPixbuf', '2.0'); from gi.repository import GdkPixbuf, GLib
            l = GdkPixbuf.PixbufLoader.new_with_type('svg'); l.connect('size-prepared', lambda l, w, h: l.set_size(*[max(1, round(v*1024/max(w, h, 1))) for v in (w, h)]))
            try: l.write(src); l.close(); p = l.get_pixbuf()
            except GLib.Error: raise Oops('That picture cannot be read.')
            m = 'RGBA' if p.get_has_alpha() else 'RGB'; return Image.frombytes(m, (p.get_width(), p.get_height()), p.get_pixels(), 'raw', m, p.get_rowstride()).convert('RGBA')
        im = Image.open(io.BytesIO(src)); im.load(); return ImageOps.exif_transpose(im).convert('RGBA')
    except Oops: raise
    except Image.DecompressionBombError: raise Oops('That picture is too big.')
    except Exception: raise Oops('That is not a picture this can read. PNG, JPG, WebP, GIF and SVG work.')

def crop(im, x=.5, y=.4, zoom=1.0, px=256):
    """Square cut around x, y (0..1), then a circle."""
    s = min(im.size)/max(1, zoom); l, t = x*(im.width - s), y*(im.height - s); q = im.crop((round(l), round(t), round(l + s), round(t + s))).resize((px, px), Image.LANCZOS)
    m = Image.new('L', (px*4, px*4)); ImageDraw.Draw(m).ellipse((4, 4, px*4 - 5, px*4 - 5), fill=255); m = m.resize((px, px), Image.LANCZOS)
    base = Image.new('RGBA', (px, px), (38, 38, 41, 255)); base.alpha_composite(q); base.putalpha(m); return base
def put(im, path):
    os.makedirs(os.path.dirname(path), exist_ok=True); im.save(path + '.new', 'PNG'); os.replace(path + '.new', path)

def set_avatar(im):
    """im: a finished 256 px circle, or None for the plain one. Start menu, lock screen and other login screens read ~/.face, ours takes mine/avatar.png."""
    f, old = HOME + '/.face', HERE + '/backup/face'
    if os.path.exists(f) and not os.path.exists(MINE + '/avatar.png') and not os.path.exists(old): os.makedirs(HERE + '/backup', exist_ok=True); shutil.copy2(f, old)
    im = im or Image.open(HERE + '/login/theme/avatar.png'); put(im, MINE + '/avatar.png'); put(im, f); os.chmod(f, 0o644)
    if not os.path.lexists(f + '.icon'): os.symlink('.face', f + '.icon')
    try:   # the account picture other tools and login screens show
        from gi.repository import Gio, GLib
        b = Gio.bus_get_sync(Gio.BusType.SYSTEM); n = 'org.freedesktop.Accounts'; v = lambda *a: GLib.Variant(*a)
        p = b.call_sync(n, '/org/freedesktop/Accounts', n, 'FindUserById', v('(x)', (os.getuid(),)), None, 0, 4000).unpack()[0]; b.call_sync(n, p, n + '.User', 'SetIconFile', v('(s)', (f,)), None, 0, 4000)
    except Exception as e: print('account picture:', e)

def my_name():
    """The name of this account as it is now. Login screen, lock screen and start menu show it. Without one: the login name."""
    import pwd
    u = pwd.getpwuid(os.getuid()); n = u.pw_gecos.split(',')[0].strip(); return n if n not in ('', 'Unknown') else u.pw_name
def set_name(n):
    """Changes the name people see. The login name and the home folder stay."""
    from gi.repository import Gio, GLib
    n = ' '.join(n.split())
    if not n: raise Oops('Type a name first.')
    if len(n) > 60: raise Oops('That name is too long.')
    if any(c in ':,' or not c.isprintable() for c in n): raise Oops('A name cannot have a comma or a colon.')   # the account file uses them
    try:
        b = Gio.bus_get_sync(Gio.BusType.SYSTEM); s = 'org.freedesktop.Accounts'; p = b.call_sync(s, '/org/freedesktop/Accounts', s, 'FindUserById', GLib.Variant('(x)', (os.getuid(),)), None, 0, 4000).unpack()[0]
        b.call_sync(s, p, s + '.User', 'SetRealName', GLib.Variant('(s)', (n,)), None, Gio.DBusCallFlags.ALLOW_INTERACTIVE_AUTHORIZATION, 60000)
    except GLib.Error as e: print('name:', e.message); raise Oops('This PC does not let glassbar change the name. In a terminal: chfn')
    return n

WALLS = MINE + '/walls'
def walls():
    """The collection, oldest first."""
    return sorted((f for f in glob.glob(WALLS + '/*') if f.endswith(('.jpg', '.png')) and not f.endswith('.t.jpg')), key=lambda f: (os.path.getmtime(f), f))
def add_wall(im):
    """Into the collection, at most 4K big. The same picture twice is one."""
    im = Image.alpha_composite(Image.new('RGBA', im.size, (0, 0, 0, 255)), im).convert('RGB')
    if im.width > 3840 or im.height > 2400: im.thumbnail((3840, 2400), Image.LANCZOS)
    p = f'{WALLS}/{hashlib.sha1(im.tobytes()).hexdigest()[:8]}'
    for e in ('.jpg', '.png'):
        if os.path.exists(p + e): return p + e
    os.makedirs(WALLS, exist_ok=True); im.save(p + '.new', 'JPEG', quality=95, subsampling=0); os.replace(p + '.new', p + '.jpg'); return p + '.jpg'
def adopt(p):
    """A wallpaper from before the collection."""
    if p and os.path.dirname(p) == MINE and os.path.exists(p):
        q = f"{WALLS}/{os.path.basename(p).removeprefix('wallpaper-')}"
        if not os.path.exists(q): os.makedirs(WALLS, exist_ok=True); shutil.copy2(p, q)
def drop_wall(p):
    if os.path.dirname(p) == WALLS: [os.remove(f) for f in (p, p.rsplit('.', 1)[0] + '.t.jpg') if os.path.exists(f)]
def thumb(p, w, h):
    """Path of a small version, made once."""
    t = (p.rsplit('.', 1)[0] if os.path.dirname(p) == WALLS else WALLS + '/default') + '.t.jpg'
    if not os.path.exists(t):
        os.makedirs(WALLS, exist_ok=True); im = Image.open(p); im.draft('RGB', (w*2, h*2)); n = f'{t}.{os.getpid()}.new'; ImageOps.fit(im.convert('RGB'), (w, h), Image.LANCZOS).save(n, 'JPEG', quality=88); os.replace(n, t)
    return t
def for_lock(p):
    """Wallpaper and its blurred copy for lock and login. None: the shipped ones."""
    if p is None: [os.remove(f) for f in (LOGIN + '/wallpaper.png', LOGIN + '/blur.png', LOGIN + '/lock.jpg') if os.path.exists(f)]; return
    im = read(p).convert('RGB'); mean = lambda i: sum(ImageStat.Stat(i.convert('L').resize((64, 36))).mean)
    if im.width > 2560: im = im.resize((2560, round(im.height*2560/im.width)), Image.LANCZOS)
    dark = lambda i, top: i.point(lambda v, k=min(1, top/max(1, mean(i))): int(v*k)) if mean(i) > top else i   # white text must stay readable on it
    put(dark(im, 105), LOGIN + '/wallpaper.png'); k = 1920/im.width; s = im.resize((1920, max(1, round(im.height*k))), Image.LANCZOS); dark(s, 105).save(LOGIN + '/lock.jpg.new', 'JPEG', quality=92); os.replace(LOGIN + '/lock.jpg.new', LOGIN + '/lock.jpg')   # a JPEG opens four times faster, nobody likes to wait at the lock
    put(dark(s.filter(ImageFilter.GaussianBlur(16)), 80), LOGIN + '/blur.png')   # shown inside the panes only

def set_logo(im):
    """Start button and login screen. None: back to the default."""
    for f in (MINE + '/logo.png', LOGIN + '/logo.png'):
        if im is None: os.path.exists(f) and os.remove(f)
        else:
            q = im.copy(); q.thumbnail((104, 104), Image.LANCZOS); c = Image.new('RGBA', (104, 104)); c.alpha_composite(q, ((104 - q.width)//2, (104 - q.height)//2)); put(c, f)
    return MINE + '/logo.png' if im else None
