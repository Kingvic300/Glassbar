"""Notifications: the pop-ups, and the card that keeps them, sorted by app. Loaded by glassbar.py.
glassbar answers org.freedesktop.Notifications itself. While another program holds that name we only listen along, so the card fills either way."""
import datetime as dt, html, json, math, os, re, subprocess, threading, time
import cairo
from gi.repository import Gtk, Gdk, GdkPixbuf, GdkX11, Gio, GLib, Pango
from __main__ import Glass, Card, Scene, cfg, save_cfg, cls, label, box, sym, btn, pad, app_img, ago, bg, sh, spawn, rounded, screen_size, HOME

NAME, PATH = 'org.freedesktop.Notifications', '/org/freedesktop/Notifications'
XML = '''<node><interface name="org.freedesktop.Notifications">
<method name="Notify"><arg type="s" direction="in"/><arg type="u" direction="in"/><arg type="s" direction="in"/><arg type="s" direction="in"/><arg type="s" direction="in"/><arg type="as" direction="in"/><arg type="a{sv}" direction="in"/><arg type="i" direction="in"/><arg type="u" direction="out"/></method>
<method name="CloseNotification"><arg type="u" direction="in"/></method>
<method name="GetCapabilities"><arg type="as" direction="out"/></method>
<method name="GetServerInformation"><arg type="s" direction="out"/><arg type="s" direction="out"/><arg type="s" direction="out"/><arg type="s" direction="out"/></method>
<signal name="NotificationClosed"><arg type="u"/><arg type="u"/></signal><signal name="ActionInvoked"><arg type="u"/><arg type="s"/></signal></interface></node>'''
CAN = ['actions', 'action-icons', 'body', 'body-markup', 'body-hyperlinks', 'icon-static', 'persistence']
PLACES = (('top-left', 'Top left'), ('top-center', 'Top middle'), ('top-right', 'Top right'), ('bottom-left', 'Bottom left'), ('bottom-center', 'Bottom middle'), ('bottom-right', 'Bottom right'))
clean = lambda s: html.unescape(re.sub(r'<[^>]*>', '', s or '')).strip()

def raw(v):
    """A picture sent along as bytes."""
    try:
        w, h, stride, alpha, bits, ch = (v.get_child_value(i).unpack() for i in range(6)); d = v.get_child_value(6).get_data_as_bytes()
        if bits != 8 or not (0 < w <= 4096 and 0 < h <= 4096) or ch != (4 if alpha else 3) or d.get_size() < (h - 1)*stride + w*ch: return None
        return GdkPixbuf.Pixbuf.new_from_bytes(d, GdkPixbuf.Colorspace.RGB, alpha, 8, w, h, stride).copy()
    except (TypeError, ValueError, AttributeError, GLib.Error): return None
def fitted(p, n):
    """Square cut of a picture, n pixels wide."""
    w, h = p.get_width(), p.get_height(); s = min(w, h); return p.new_subpixbuf((w - s)//2, (h - s)//2, s, s).scale_simple(n, n, GdkPixbuf.InterpType.BILINEAR)
def file_pic(p):
    p = GLib.filename_from_uri(p)[0] if p.startswith('file://') else p
    if not (p.startswith('/') and os.path.isfile(p)): return None
    try: return GdkPixbuf.Pixbuf.new_from_file_at_scale(p, 192, 192, True)
    except GLib.Error: return None
def themed(g, n):
    i = g and Gtk.IconTheme.get_default().lookup_by_gicon(g, n, Gtk.IconLookupFlags.FORCE_SIZE)
    try: return i and i.load_icon()
    except GLib.Error: return None

def bell(cr):
    """Centre at 32, 32."""
    cr.set_source_rgb(1, 1, 1); cr.set_line_width(2.6); cr.set_line_cap(cairo.LINE_CAP_ROUND); cr.set_line_join(cairo.LINE_JOIN_ROUND)
    cr.move_to(20, 41); cr.curve_to(24, 37, 23, 32, 23.5, 28); cr.curve_to(24.5, 17, 39.5, 17, 40.5, 28); cr.curve_to(41, 32, 40, 37, 44, 41); cr.close_path(); cr.stroke(); cr.arc(32, 43.5, 4, .25, math.pi - .25); cr.stroke()

class Note:
    def __init__(self, shell, id, app, icon, title, body, acts, hints, mine=True):
        """hints: a dict of variants."""
        g = lambda *ks: next((hints[k].unpack() for k in ks if k in hints and k not in ('image-data', 'image_data', 'icon_data')), None)
        self.id = id; self.app = app; self.at = time.time(); self.mine = mine; self.key = self.find(shell.apps, g('desktop-entry') or '', app); a = shell.apps.by_id.get(self.key); self.info = a; self.who = a.get_display_name() if a else app if app and app != 'notify-send' else 'System'
        self.title = clean(title); body = re.sub(r'<img[^>]*>', '', body or '').strip(); m = re.match(r'\s*<a href="https?://([^/"]+)[^"]*">[^<]*</a>\s*', body); self.site = m[1].removeprefix('www.') if m else None; body = body[m.end():] if m else body   # browsers put the site in front
        self.plain = clean(body)
        try: Pango.parse_markup(body, -1, '\0'); self.markup = body if '<' in body or '&' in body else None
        except GLib.Error: self.markup = re.sub(r'&(?!\w+;|#)', '&amp;', body) if re.search(r'</?(a|b|i|u)\b', body) and not re.search(r'<(?!/?(a|b|i|u)\b)', body) else None
        if not self.title: self.title, self.plain, self.markup = self.plain or self.who, '', None
        acts = list(zip(acts[::2], acts[1::2])); self.main = any(k == 'default' for k, _ in acts); self.acts = [(k, clean(n) or k) for k, n in acts if k != 'default'][:4]
        u = g('urgency'); self.urgent = u == 2; self.low = u == 0; v = g('value'); self.value = v if isinstance(v, int) else None; self.keep = bool(g('resident')); self.brief = bool(g('transient')) or self.value is not None or 'x-canonical-private-synchronous' in hints
        self.iconname = icon or ''; p = next((raw(hints[k]) for k in ('image-data', 'image_data') if k in hints), None); q = g('image-path', 'image_path') or ''
        self.photo = p or file_pic(q) or file_pic(self.iconname) or (raw(hints['icon_data']) if 'icon_data' in hints else None); own = q if q and not q.startswith(('/', 'file:')) else self.iconname if not self.iconname.startswith(('/', 'file:')) else ''
        self.icon = Gio.ThemedIcon.new(own) if own and Gtk.IconTheme.get_default().has_icon(own) else a.get_icon() if a else None
        self.badge = a.get_icon() if a and (self.photo or (own and a.get_icon() and own not in a.get_icon().to_string())) else None
    @staticmethod
    def find(a, entry, app):
        for c in (entry, app):
            c = (c or '').removesuffix('.desktop')
            if c in a.by_id: return c
            if c and c.lower() in a.by_class: return a.by_class[c.lower()]
        return next((i for i, x in a.by_id.items() if app and x.get_display_name().lower() == app.lower()), None)
    def group(self): return self.key or self.app or 'System'
    def pic(self, n):
        """Photo with the app's icon in its corner, or just the icon."""
        d = Gtk.DrawingArea(); d.set_size_request(n + 4, n + 4); d.set_valign(Gtk.Align.START); f = d.get_scale_factor(); p = fitted(self.photo, n*f) if self.photo else themed(self.icon, n*f) if self.icon else None; b = self.badge and themed(self.badge, 18*f); face = self.photo is not None
        def draw(_, cr):
            if p:
                cr.save(); face and (rounded(cr, n, n, n*.27), cr.clip()); cr.scale(1/f, 1/f); Gdk.cairo_set_source_pixbuf(cr, p, 0, 0); cr.paint(); cr.restore()
                if face: cr.save(); cr.translate(.5, .5); rounded(cr, n - 1, n - 1, n*.27); cr.restore(); cr.set_source_rgba(1, 1, 1, .18); cr.set_line_width(1); cr.stroke()
            else:   # no icon: our bell
                from widgets import ACC
                rounded(cr, n, n, n*.27); cr.set_source_rgba(*ACC, .26); cr.fill_preserve(); cr.set_source_rgba(1, 1, 1, .2); cr.set_line_width(1); cr.stroke(); cr.save(); cr.translate(n*.5, n*.5); cr.scale(n/50, n/50); cr.translate(-32, -32); bell(cr); cr.restore()
            if b: cr.translate(n - 14, n - 14); cr.scale(1/f, 1/f); Gdk.cairo_set_source_pixbuf(cr, b, 0, 0); cr.paint()
            return False
        d.connect('draw', draw); return d
    def text(self, lines, small=False):
        l = label('', *(('dim',) if small else ()), chars=1); l.set_line_wrap(True); l.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR); l.set_lines(lines); l.set_markup(self.markup) if self.markup else l.set_text(self.plain); l.set_track_visited_links(False); return l
    def buttons(self, act):
        r = box(False, 7); r.set_homogeneous(True); named = lambda k: Gtk.IconTheme.get_default().has_icon(k)
        for k, n in self.acts: r.pack_start(btn(label(n, 'small', x=.5), lambda k=k: act(k), 'pill', 'nact', tip=n if len(n) > 16 else None), True, True, 0)
        return r

class Toast(Glass):
    """One pop-up."""
    radius = 18; W = 384
    def __init__(self, pop, n):
        super().__init__(Gdk.WindowTypeHint.NOTIFICATION); self.pop = pop; self.set_accept_focus(False); self.set_title('glassbar note'); self.y = None; self.k = 0; self.going = False; self.hover = False; self.hold = None
        self.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.BUTTON_PRESS_MASK)
        for g in ('enter-notify-event', 'leave-notify-event'): self.connect(g, self.over)
        self.connect('button-release-event', self.click); self.connect_after('draw', self.edge); self.fill(n)
    def fill(self, n):
        self.n = n; c = self.get_child(); c and c.destroy(); P = self.pop
        head = box(False, 6, label(n.who, 'small', 'dim', ell=False)); n.site and head.pack_start(label('·  ' + n.site, 'small', 'dim', chars=1), True, True, 0); self.x = btn(sym('window-close', 12), lambda: P.drop(self.n), 'gone', tip='Dismiss'); self.x.set_opacity(0); self.x.set_valign(Gtk.Align.START); self.now = label('now', 'small', 'dim', ell=False)
        head.pack_end(self.now, False, False, 0); t = box(True, 2, head, label(n.title, 'ntitle', chars=1)); self.body = None
        if n.plain: self.body = n.text(2); t.pack_start(self.body, False, False, 0)
        if n.value is not None: b = cls(Gtk.ProgressBar(fraction=min(1, max(0, n.value/100))), 'fat'); t.pack_start(pad(b, 7, 0, 3, 0), False, False, 0)
        if n.acts: t.pack_start(pad(n.buttons(lambda k: P.act(self.n, k)), 8, 0, 1, 0), False, False, 0)
        t.set_valign(Gtk.Align.CENTER); r = box(False, 13, n.pic(42)); r.pack_start(t, True, True, 0); r.pack_start(self.x, False, False, 0); r = pad(r, 13, 8, 13, 15); r.set_size_request(self.W - 23, -1); self.add(r); r.show_all(); self.resize(self.W, 1); self.until = None if n.urgent else time.monotonic() + (3 if n.low or n.brief else cfg['note_for'])
    def high(self): return self.get_preferred_size()[1].height
    def edge(self, _, cr):
        if self.n.urgent: from widgets import ACC; cr.save(); cr.translate(1, 1); rounded(cr, self.W - 2, self.get_allocated_height() - 2, 17); cr.restore(); cr.set_source_rgba(*ACC, .85); cr.set_line_width(1.5); cr.stroke()
        return False
    def over(self, _, e):
        if e.detail == Gdk.NotifyType.INFERIOR: return False
        self.hover = e.type == Gdk.EventType.ENTER_NOTIFY; self.x.set_opacity(.85 if self.hover else 0)
        if self.body and self.hover: self.body.set_lines(9); self.resize(self.W, 1); GLib.idle_add(self.pop.lay)
        if not self.hover and self.until: self.until = max(self.until, time.monotonic() + 2)
        return False
    def click(self, _, e):
        if e.button == 1: self.pop.act(self.n, 'default')
        elif e.button == 2: self.pop.drop(self.n)
        elif e.button == 3: self.pop.menu(self.n, e, self)
        return True

class Pop:
    """The service itself, and the pile of pop-ups."""
    GAP = 10
    def __init__(self, shell):
        self.shell = shell; self.next = int(time.time()) % 100000 + 1; self.pile = []; self.back = None; self.timer = 0; self.con = None; self.ours = False; self.menu_on = False
        if cfg['note_at'] not in dict(PLACES): cfg['note_at'] = next((p for p, _ in PLACES if p in sh('xfconf-query', '-c', 'xfce4-notifyd', '-p', '/notify-location')), 'top-right')
        def bus(c, _):
            self.con = c
            try: c.register_object(PATH, Gio.DBusNodeInfo.new_for_xml(XML).interfaces[0], self.call, None, None)
            except (GLib.Error, TypeError) as e: print('notifications:', e)
        self.own = Gio.bus_own_name(Gio.BusType.SESSION, NAME, Gio.BusNameOwnerFlags.NONE, bus, lambda *_: setattr(self, 'ours', True), lambda *_: setattr(self, 'ours', False))   # waits in line when somebody else has the name
    def end(self): Gio.bus_unown_name(self.own); [t.destroy() for t in self.pile]
    def call(self, c, sender, path, iface, name, args, inv):
        try:
            if name == 'Notify': inv.return_value(GLib.Variant('(u)', (self.notify(args),)))
            elif name == 'CloseNotification':
                n = next((n for n in self.all() if n.id == args.unpack()[0]), None); n and self.drop(n, 3); inv.return_value(None)
            elif name == 'GetCapabilities': inv.return_value(GLib.Variant('(as)', (CAN,)))
            else: inv.return_value(GLib.Variant('(ssss)', ('glassbar', 'glassbar', '1.0', '1.2')))
        except Exception as e:
            import traceback; traceback.print_exc(); inv.return_dbus_error('org.freedesktop.DBus.Error.Failed', str(e))
    def all(self): return self.shell.notes.items + [t.n for t in self.pile if t.n not in self.shell.notes.items]
    def notify(self, v):
        app, old, icon, title, body, acts = (v.get_child_value(i).unpack() for i in range(6)); h = v.get_child_value(6); hints = {}
        for i in range(h.n_children()): e = h.get_child_value(i); hints[e.get_child_value(0).get_string()] = e.get_child_value(1).get_variant()
        was = next((n for n in self.all() if n.id == old), None) if old else None; s = hints.get('x-canonical-private-synchronous')
        if s and not was: was = next((t.n for t in self.pile if getattr(t.n, 'sync', None) == s.unpack()), None)
        id = was.id if was else old or self.next
        if id == self.next: self.next += 1
        n = Note(self.shell, id, app, icon, title, body, acts, hints); n.sync = s and s.unpack(); wait = v.get_child_value(7).unpack()
        if n.value is not None and n.iconname.startswith(('audio-', 'display-brightness', 'notification-audio')): return id   # our own level display shows these
        shown = next((t for t in self.pile if t.n is was), None) if was else None
        if not n.brief: self.shell.notes.keep(n, was)
        silent = (self.shell.status.muted and not n.urgent) or n.group() in cfg['hush']
        if shown: shown.fill(n); self.lay()
        elif not silent and not (self.shell.notes.get_visible() and not n.brief): self.show(n)
        elif n.brief: GLib.idle_add(lambda: self.tell(n, 1) and False)
        if wait == 0 and self.pile and self.pile[-1].n is n and not n.brief: self.pile[-1].until = None if n.urgent else time.monotonic() + max(cfg['note_for'], 12)
        return id
    # ---- the pile. Newest at the edge of the screen
    def show(self, n):
        if not self.pile: X, Y, W, H = screen_size(); x = self.left(); self.back = Scene.grab(max(X, x - 10), Y, Toast.W + 20, H)
        t = Toast(self, n); t.back = self.back; self.pile.append(t); t.show_all(); t.set_opacity(0); more = [q for q in self.pile if not q.going]
        if len(more) > 4: self.away(next((q for q in more if not q.n.urgent), more[0]))
        self.lay()
        if not self.timer: self.timer = GLib.timeout_add(16, self.move)
    def left(self): X, Y, W, H = screen_size(); a = cfg['note_at']; return X + 14 if a.endswith('left') else X + W - Toast.W - 14 if a.endswith('right') else X + (W - Toast.W)//2
    def lay(self):
        X, Y, W, H = screen_size(); up = cfg['note_at'].startswith('top'); at = 14 if up else 78
        for t in reversed(self.pile):
            if t.going: continue
            h = t.high(); t.to = Y + at if up else Y + H - at - h; at += h + self.GAP
            if t.y is None: t.y = t.to + (-26 if up else 26)
        return False
    def move(self):
        now = time.monotonic(); busy = any(t.hover for t in self.pile) or self.menu_on
        for t in list(self.pile):
            if t.until and not t.going:
                if busy: t.until += .016
                elif now > t.until: self.away(t)
            t.k = max(0, t.k - .11) if t.going else min(1, t.k + .11); d = t.to - t.y; t.y = t.to if abs(d) < .6 else t.y + d*.24; at = (self.left(), round(t.y))
            if t.going and not t.k: self.pile.remove(t); t.destroy(); t.n.brief and self.tell(t.n, 1); continue
            if at != t.spot_at: t.move(*at)
            if t.k != getattr(t, 'seen', None): t.seen = t.k; t.set_opacity(t.k)
        if self.pile: return self.pace()
        self.timer = 0; self.back = None; return False
    def pace(self):
        """Smooth while something moves, a slow look at the clock otherwise."""
        still = all(t.k == 1 and t.y == t.to and not t.going for t in self.pile)
        if not still: return self.again(16)
        return self.again(120)
    def again(self, ms):
        if ms == getattr(self, 'ms', 16): return True
        self.ms = ms; self.timer = GLib.timeout_add(ms, self.move); return False
    def wakeup(self):
        if self.timer: GLib.source_remove(self.timer)
        self.ms = 16; self.timer = GLib.timeout_add(16, self.move)
    def away(self, t): t.going = True; self.lay(); self.wakeup()
    # ---- what people do with them
    def tell(self, n, why): self.con and n.mine and self.con.emit_signal(None, PATH, NAME, 'NotificationClosed', GLib.Variant('(uu)', (n.id, why)))
    def drop(self, n, why=2):
        """Gone for good: pop-up, card and the app that waits for an answer."""
        for t in self.pile:
            if t.n is n and not t.going: n.brief = False; self.away(t)
        self.shell.notes.forget(n); self.tell(n, why)
    def act(self, n, key):
        if key != 'default' or n.main: self.con and n.mine and self.con.emit_signal(None, PATH, NAME, 'ActionInvoked', GLib.Variant('(us)', (n.id, key)))
        elif not (n.brief or self.front(n)): pass
        if not n.keep: self.drop(n)
    def front(self, n):
        """No action of its own: bring the app forward."""
        it = self.shell.dock.items.get(n.key)
        if it and it.wins: it.show_win(it.wins[0], GdkX11.x11_get_server_time(self.shell.dock.get_window())); return True
        return False
    def menu(self, n, e, at):
        m = Gtk.Menu(); g = n.group(); off = g in cfg['hush']
        def flip(_): cfg['hush'] = [k for k in cfg['hush'] if k != g] if off else cfg['hush'] + [g]; save_cfg()
        for t, f in ((f"{'Show' if off else 'No'} pop-ups from {n.who}", flip), ('Dismiss', lambda _: self.drop(n)), ('Notification settings', lambda _: GLib.timeout_add(150, lambda: self.shell.open_settings('extra') and False))): i = Gtk.MenuItem(label=t); i.connect('activate', f); m.append(i)
        if isinstance(at, Toast):
            self.menu_on = True; self.open = m; m.connect('deactivate', lambda *_: setattr(self, 'menu_on', False)); m.attach_to_widget(self.shell.left); m.show_all(); m.popup_at_pointer(e)
        else: at.pop_menu(m, e)

class Notes(Card):
    """Everything that came in, newest first, one block per app. In memory only."""
    def __init__(self, shell):
        super().__init__(shell); self.items = []; self.unread = 0; self.proc = None; self.stop = False; self.wide = set(); self.fresh = set(); self.pop = Pop(shell)
        self.num = label('', 'small', 'count', x=.5, ell=False); self.num.set_no_show_all(True); self.wipe = btn(label('Clear all', 'small', ell=False), self.clear, 'pill', 'wipe', tip='Remove all'); self.wipe.set_valign(Gtk.Align.CENTER); self.wipe.set_no_show_all(True); self.wipe.get_child().show()
        self.dnd = btn(sym('notifications-disabled', 14), self.quiet, 'round', 'mini', tip='Do not disturb'); gear = btn(sym('emblem-system', 14), lambda: (self.close_(), shell.open_settings('extra')), 'round', 'mini', tip='Notification settings'); top = box(False, 8, label('Notifications', 'wday', ell=False), self.num); self.num.set_valign(Gtk.Align.CENTER)
        for b in (gear, self.dnd, self.wipe): top.pack_end(b, False, False, 0)
        self.how = label('', 'small', chars=1); self.long = btn(box(False, 5, label('How long', 'small', ell=False), sym('pan-down', 11)), None, 'pill', 'wipe'); self.long.connect('button-release-event', lambda _, e: self.times(e) or True); self.strip = cls(box(False, 9, sym('notifications-disabled', 14)), 'hushed'); self.strip.pack_start(self.how, True, True, 0); self.strip.pack_start(self.long, False, False, 0); self.strip.show_all(); self.strip.set_no_show_all(True)
        self.rows = box(True, 9); self.scr = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER); self.scr.add(self.rows)
        self.add(pad(box(True, 11, top, self.strip, self.scr), 14, 12, 12, 12)); GLib.timeout_add_seconds(15, self.tick); threading.Thread(target=self.listen, daemon=True).start()
    def listen(self):
        """Another program shows the pop-ups: hear what they say."""
        time.sleep(2)
        while not self.stop:
            if self.pop.ours: time.sleep(4); continue
            try:
                self.proc = subprocess.Popen(['busctl', '--user', '--json=short', "--match=type='method_call',interface='org.freedesktop.Notifications',member='Notify'", 'monitor'], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, errors='replace')
                for l in self.proc.stdout:
                    if self.pop.ours: self.proc.terminate(); break
                    try: m = json.loads(l)
                    except ValueError: continue
                    if m.get('member') == 'Notify' and m.get('type') == 'method_call': GLib.idle_add(lambda d=m['payload']['data']: self.got(d) and False)
            except OSError: return
            time.sleep(1)
    def got(self, d):
        try: app, rep, icon, title, body, _, h, _ = d
        except ValueError: return
        if self.pop.ours: return
        ok = {k: GLib.Variant(t, h[k]['data']) for k, t in (('desktop-entry', 's'), ('image-path', 's')) if k in h}
        if any(k in h for k in ('transient', 'x-canonical-private-synchronous', 'value')): return   # volume bars and the like
        n = Note(self.shell, rep or 0, app, icon, title, body, [], ok, False); self.keep(n, next((i for i in self.items if rep and i.app == app and i.id == rep), None))
    def end(self):
        self.stop = True; self.pop.end()
        if self.proc: self.proc.terminate()
    def keep(self, n, was=None):
        self.items = [n] + [i for i in self.items if i is not was]
        for o in self.items[60:]: self.pop.tell(o, 1)
        self.items = self.items[:60]
        if self.get_visible(): self.fill()
        else: self.fresh.add(n); self.unread += was is None
        self.shell.status.dot(self.unread)
    def forget(self, n):
        if n in self.items:
            self.items = [i for i in self.items if i is not n]
            if n in self.fresh: self.fresh.discard(n); self.unread = max(0, self.unread - 1); self.shell.status.dot(self.unread)
            self.get_visible() and GLib.idle_add(lambda: self.fill() and False)
    def refresh(self):
        self.unread = 0; self.shell.status.dot(0); self.wide = set(); self.fill(); self.mode()
        for t in self.pop.pile: t.n.brief or t.going or self.pop.away(t)   # they are all in here now
    def close_(self): super().close_(); self.fresh = set()
    # ---- do not disturb
    def set_quiet(self, on, until=None):
        cfg['quiet_until'] = until; save_cfg(); self.shell.status.quiet(on); self.mode(); bg(lambda: sh('xfconf-query', '-c', 'xfce4-notifyd', '-p', '/do-not-disturb', '-n', '-t', 'bool', '-s', 'true' if on else 'false'))
    def quiet(self): self.set_quiet(not self.shell.status.muted)
    def mode(self):
        on = self.shell.status.muted; c = self.dnd.get_style_context(); (c.add_class if on else c.remove_class)('on'); self.dnd.set_tooltip_text('Do not disturb is on' if on else 'Do not disturb'); u = cfg['quiet_until']; t = u and dt.datetime.fromtimestamp(u); self.strip.set_visible(on); f = self.shell.agenda.focus
        self.how.set_text('Quiet while you focus' if f.phase == 'work' else 'Quiet until ' + t.strftime('%-I:%M ') + ('am' if t.hour < 12 else 'pm') if t else 'Do not disturb is on'); self.get_visible() and self.resize(360, 1)
    def times(self, e):
        m = Gtk.Menu(); n = dt.datetime.now(); morning = n.replace(hour=8, minute=0, second=0, microsecond=0); morning += dt.timedelta(n.hour >= 8)
        for t, u in (('For 30 minutes', n + dt.timedelta(minutes=30)), ('For an hour', n + dt.timedelta(hours=1)), ('For three hours', n + dt.timedelta(hours=3)), ('Until the morning', morning), ('Until I turn it off', None)): i = Gtk.MenuItem(label=t); i.connect('activate', lambda _, u=u: self.set_quiet(True, u and u.timestamp())); m.append(i)
        self.pop_menu(m, e)
    def tick(self):
        if cfg['quiet_until'] and time.time() > cfg['quiet_until']: self.set_quiet(False)
        if self.get_visible(): [l.set_text(ago(n.at)) for l, n in self.stamps if n in self.items]
        return True
    # ---- the list
    def clear(self, only=None):
        l = [i for i in self.items if only is None or i.group() == only]; self.items = [i for i in self.items if i not in l]; [self.pop.tell(i, 2) for i in l]; GLib.idle_add(lambda: self.fill() and False)
    def fill(self):
        at = self.scr.get_vadjustment().get_value(); self.stamps = []
        for c in self.rows.get_children(): c.destroy()
        groups = {}; [groups.setdefault(i.group(), []).append(i) for i in self.items]; n = len(self.items); self.num.set_text(str(n)); self.num.set_visible(n > 0); self.wipe.set_visible(n > 0)
        for g, l in groups.items(): self.rows.pack_start(self.block(g, l), False, False, 0)
        if not n:
            d = Gtk.DrawingArea(); d.set_size_request(64, 64); d.set_halign(Gtk.Align.CENTER); d.connect('draw', self.calm); self.rows.pack_start(pad(box(True, 4, d, pad(label('All caught up', 'h', x=.5), 8), label('New messages show here', 'dim', 'small', x=.5)), 30, 0, 34, 0), False, False, 0)
        self.rows.show_all(); self.scr.set_size_request(-1, min(self.rows.get_preferred_height_for_width(336)[1], max(240, min(620, screen_size()[3] - 200))))   # a scroller guesses too high for wrapped text
        self.resize(360, 1); GLib.idle_add(lambda: self.scr.get_vadjustment().set_value(at) and False); return False
    def block(self, g, l):
        first = l[0]; open_ = g in self.wide; many = len(l) > 1; i = themed(first.info.get_icon(), 18) if first.info else None; head = box(False, 8, *([Gtk.Image.new_from_pixbuf(i)] if i else [])); head.pack_start(label(first.who, 'small', 'h', chars=1), True, True, 0)
        if g in cfg['hush']: s = sym('notifications-disabled', 12); s.set_tooltip_text('No pop-ups from this app'); s.set_opacity(.7); head.pack_start(s, False, False, 0)
        x = btn(sym('window-close', 12), lambda: self.clear(g), 'gone', tip='Remove all from ' + first.who); head.pack_end(x, False, False, 0); b = cls(box(True, 0, pad(head, 0, 0, 4, 2)), 'card', 'ngroup')
        for k, n in enumerate(l if open_ else l[:1]):
            if k: b.pack_start(pad(cls(Gtk.Box(), 'line'), 3, 0, 3, 50), False, False, 0)
            b.pack_start(self.row(n), False, False, 0)
        if many:
            t = 'Show less' if open_ else f'{len(l) - 1} more'; b.pack_start(pad(btn(box(False, 6, label(t, 'small', 'good', ell=False), sym('pan-up' if open_ else 'pan-down', 11)), lambda: GLib.idle_add(lambda: ((self.wide.discard if open_ else self.wide.add)(g), self.fill()) and False), 'nmore'), 2, 0, 0, 44), False, False, 0); b.get_children()[-1].set_halign(Gtk.Align.START)
        return b
    def row(self, n):
        when = label(ago(n.at), 'dim', 'small', ell=False); self.stamps.append((when, n)); top = box(False, 6); top.pack_start(label(n.title, 'h', chars=1), True, True, 0)
        if n in self.fresh: d = Gtk.DrawingArea(); d.set_size_request(7, 7); d.set_valign(Gtk.Align.CENTER); d.connect('draw', self.dot); top.pack_start(d, False, False, 0)
        top.pack_start(when, False, False, 0); t = box(True, 1, top)
        if n.site: t.pack_start(label(n.site, 'dim', 'small', chars=1), False, False, 0)
        if n.plain: t.pack_start(n.text(3, True), False, False, 0)
        if n.acts and n.mine: t.pack_start(pad(n.buttons(lambda k: self.press(n, k)), 6, 0, 3, 0), False, False, 0)
        t.set_valign(Gtk.Align.CENTER); r = box(False, 10, n.pic(34)); r.pack_start(t, True, True, 0); x = btn(sym('window-close', 11), lambda: self.pop.drop(n), 'gone', tip='Dismiss'); x.set_valign(Gtk.Align.START); x.set_opacity(0); r.pack_start(x, False, False, 0); e = cls(Gtk.EventBox(), 'nrow'); e.add(r); e.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK)
        def over(e, v):
            if v.detail != Gdk.NotifyType.INFERIOR: on = v.type == Gdk.EventType.ENTER_NOTIFY; x.set_opacity(.8 if on else 0); c = e.get_style_context(); (c.add_class if on else c.remove_class)('on')
            return False
        def click(_, v):
            if v.button == 1: self.press(n, 'default')
            elif v.button == 2: self.pop.drop(n)
            elif v.button == 3: self.pop.menu(n, v, self)
            return True
        e.connect('enter-notify-event', over); e.connect('leave-notify-event', over); e.connect('button-release-event', click); return e
    def press(self, n, k):
        if k == 'default': self.close_()
        self.pop.act(n, k)
    def dot(self, _, cr): from widgets import ACC; cr.arc(3.5, 3.5, 3.2, 0, 7); cr.set_source_rgb(*ACC); cr.fill(); return False
    def calm(self, _, cr):
        from widgets import ACC
        cr.arc(32, 32, 30, 0, 7); cr.set_source_rgba(*ACC, .18); cr.fill_preserve(); cr.set_source_rgba(*ACC, .85); cr.set_line_width(2); cr.stroke(); bell(cr); return False
