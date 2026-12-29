#!/usr/bin/env python3
"""Password prompt for glassbar: a polkit authentication agent in the same black glass.
It only draws the question. The password goes straight to polkit's own checker (PolkitAgent.Session) and is never stored or logged."""
import os, pwd, signal, sys
import gi
sys.dont_write_bytecode = True
import conf
for n, v in (('Gtk', '3.0'), ('Polkit', '1.0'), ('PolkitAgent', '1.0')): gi.require_version(n, v)
from gi.repository import Gtk, Gdk, GdkPixbuf, Gio, GLib, Polkit, PolkitAgent, Pango

ACC, PATH, BUS = conf.accent(), '/org/glassbar/AuthAgent', 'org.freedesktop.PolicyKit1'
IFACE = '''<node><interface name="org.freedesktop.PolicyKit1.AuthenticationAgent">
<method name="BeginAuthentication"><arg type="s" direction="in"/><arg type="s" direction="in"/><arg type="s" direction="in"/><arg type="a{ss}" direction="in"/><arg type="s" direction="in"/><arg type="a(sa{sv})" direction="in"/></method>
<method name="CancelAuthentication"><arg type="s" direction="in"/></method></interface></node>'''
CSS = '''
* { font-family: "Open Sans"; font-size: 13px; color: #f2f2f2; text-shadow: none; -gtk-icon-shadow: none; }
window, window.background { background: transparent; }
.dim { background: rgba(0,0,0,.58); } .dim.blur { background: rgba(0,0,0,.46); }
.card { background: radial-gradient(ellipse farthest-side at top left, rgba(255,255,255,.17), rgba(255,255,255,0)), radial-gradient(ellipse farthest-side at bottom right, rgba(255,255,255,.11), rgba(255,255,255,0)), linear-gradient(to bottom, rgba(255,255,255,.10), rgba(255,255,255,0) 30%), rgba(12,12,13,.80); border: 1px solid rgba(255,255,255,.34); border-radius: 24px; padding: 30px 30px 26px 30px; box-shadow: 0 18px 60px rgba(0,0,0,.6); }
.ring { border: 2px solid ACC; border-radius: 999px; background: rgba(255,255,255,.05); min-width: 76px; min-height: 76px; } .bad .ring { border-color: #ff6b6b; }
.title { font-size: 21px; font-weight: 600; } .sub, .sub * { color: #b4b4b8; } .cmd { font-family: monospace; font-size: 12px; color: #d9d9dc; background: rgba(255,255,255,.06); border-radius: 8px; padding: 8px 12px; }
.field { background: rgba(255,255,255,.07); border: 1px solid rgba(255,255,255,.14); border-radius: 999px; padding: 3px 8px 3px 18px; } .field.on { border-color: ACC; } .bad .field { border-color: #ff6b6b; }
entry { background: none; border: none; box-shadow: none; outline: none; min-height: 38px; padding: 0; font-size: 15px; caret-color: ACC; } entry selection { background: ACC; color: #111; }
button { background: rgba(255,255,255,.08); border: none; box-shadow: none; outline: none; border-radius: 999px; padding: 11px 20px; transition: background 120ms; } button:hover, button:focus { background: rgba(255,255,255,.16); }
button.eye { background: none; padding: 8px; } button.eye:hover, button.eye:focus { background: rgba(255,255,255,.12); }
button.go { background: ACC; } button.go * { color: #1a121c; font-weight: 600; } button.go:hover, button.go:focus { background: HOT; } button.go:disabled { background: rgba(255,255,255,.08); } button.go:disabled * { color: #85858a; }
button.who { background: none; padding: 4px 12px; }
.note { color: #b4b4b8; } .bad .note { color: #ff9a9a; }
'''.replace('ACC', ACC).replace('HOT', conf.lighter(ACC))

def add(w, *c):
    for x in c: w.get_style_context().add_class(x)
    return w
def text(t, *c, wrap=True):
    l = add(Gtk.Label(label=t, wrap=wrap, justify=Gtk.Justification.CENTER, max_width_chars=44), *c); l.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR); return l
def person(i):
    try: p = pwd.getpwuid(i.get_uid()); return p.pw_gecos.split(',')[0] or p.pw_name
    except (AttributeError, KeyError): return i.to_string()

class Prompt(Gtk.Window):
    """One question. done(ok, cancelled) is called exactly once."""
    def __init__(self, action, message, icon, details, cookie, ids, done):
        super().__init__(title='Password needed'); self.cookie, self.ids, self.done = cookie, ids, done; self.tries = 0; self.session = None; self.asked = False; self.waiting = None; self.over = False
        me = os.getuid(); self.i = next((n for n, x in enumerate(ids) if isinstance(x, Polkit.UnixUser) and x.get_uid() == me), 0)
        self.set_decorated(False); self.set_skip_taskbar_hint(True); self.set_skip_pager_hint(True); self.set_keep_above(True); self.stick(); self.set_type_hint(Gdk.WindowTypeHint.DIALOG); self.set_app_paintable(True)
        v = self.get_screen().get_rgba_visual(); v and self.set_visual(v)
        d = Gdk.Display.get_default(); _, x, y = d.get_default_seat().get_pointer().get_position()[0:3]; g = d.get_monitor_at_point(x, y).get_geometry(); self.set_default_size(g.width, g.height); self.move(g.x, g.y); self.fullscreen()
        prog = details.get('program') or (details.get('command_line') or '').split(' ')[0]
        self.card = b = add(Gtk.Box(orientation=1, spacing=0), 'card'); b.set_size_request(440, -1); b.set_halign(Gtk.Align.CENTER); b.set_valign(Gtk.Align.CENTER)
        ring = add(Gtk.Box(), 'ring'); ring.set_halign(Gtk.Align.CENTER); ring.pack_start(self.picture(icon, prog), True, True, 0)
        self.field = add(Gtk.Box(spacing=4), 'field'); self.entry = Gtk.Entry(visibility=False, invisible_char=ord('●'), placeholder_text='Password', has_frame=False, input_purpose=Gtk.InputPurpose.PASSWORD); self.eye = add(Gtk.Button(relief=2, tooltip_text='Show password'), 'eye'); self.eye.add(Gtk.Image.new_from_icon_name('view-reveal-symbolic', 2))
        self.field.pack_start(self.entry, True, True, 0); self.field.pack_start(self.eye, False, False, 0)
        self.note = text('', 'note'); self.no = Gtk.Button(label='Cancel'); self.ok = add(Gtk.Button(label='Allow'), 'go'); self.ok.set_sensitive(False)
        row = Gtk.Box(spacing=10, homogeneous=True); row.pack_start(self.no, True, True, 0); row.pack_start(self.ok, True, True, 0)
        self.who = add(Gtk.Button(relief=2), 'who', 'sub'); self.who.set_halign(Gtk.Align.CENTER); self.who.set_sensitive(len(ids) > 1); self.who.set_tooltip_text('Use another account' if len(ids) > 1 else None)
        parts = [(ring, 18), (text('Password needed', 'title'), 8), (text(message or 'An app wants to make a change to your system.', 'sub'), 14)]
        cmd = details.get('command_line') or details.get('program')
        if cmd: l = text(cmd if len(cmd) < 220 else cmd[:220] + '…', 'cmd'); l.set_selectable(False); l.set_tooltip_text(cmd); parts.append((l, 14))
        for w, gap in parts + [(self.who, 6), (self.field, 8), (self.note, 12), (row, 0)]: b.pack_start(w, False, False, 0); w.set_margin_bottom(gap)
        back = add(Gtk.EventBox(), 'dim'); back.add(b); self.add(back); self.blur = self.frost(g)
        if self.blur: add(back, 'blur'); self.connect('draw', self.paint)
        self.entry.connect('activate', self.send); self.ok.connect('clicked', self.send); self.no.connect('clicked', lambda *_: self.finish(False, True)); self.eye.connect('clicked', self.peek); self.who.connect('clicked', self.swap)
        self.entry.connect('changed', self.typed); self.entry.connect('focus-in-event', lambda *_: add(self.field, 'on') and False); self.entry.connect('focus-out-event', lambda *_: self.field.get_style_context().remove_class('on'))
        self.connect('key-press-event', lambda _, e: e.keyval == Gdk.KEY_Escape and (self.finish(False, True) or True)); self.connect('delete-event', lambda *_: self.finish(False, True) or True); self.connect('map-event', self.hold)
        self.keys = Gdk.Keymap.get_default(); self.caps = self.keys.connect('state-changed', lambda *_: self.say())
        self.show_all(); self.present_with_time(Gdk.CURRENT_TIME); self.entry.grab_focus(); self.begin()
    def frost(self, g):
        """The screen behind the card, blurred. Only decoration: any trouble and the plain dark backdrop stays."""
        try:
            from PIL import Image, ImageFilter
            p = Gdk.pixbuf_get_from_window(Gdk.get_default_root_window(), g.x, g.y, g.width, g.height); m = 'RGBA' if p.get_has_alpha() else 'RGB'
            s = Image.frombytes(m, (p.get_width(), p.get_height()), p.get_pixels(), 'raw', m, p.get_rowstride()).convert('RGB').resize((g.width//8, g.height//8), Image.BOX).filter(ImageFilter.GaussianBlur(4))
            return GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(s.tobytes()), GdkPixbuf.Colorspace.RGB, False, 8, s.width, s.height, s.width*3)
        except Exception as e: print('no blur:', e, file=sys.stderr); return None
    def paint(self, _, cr):
        cr.save(); cr.scale(self.get_allocated_width()/self.blur.get_width(), self.get_allocated_height()/self.blur.get_height()); Gdk.cairo_set_source_pixbuf(cr, self.blur, 0, 0); cr.get_source().set_extend(3); cr.paint(); cr.restore(); return False
    def picture(self, icon, prog):
        t = Gtk.IconTheme.get_default(); base = os.path.basename(prog or '')
        name = next((n for n in (icon, base, base.replace('-pkexec', '')) if n and t.has_icon(n)), None)
        im = Gtk.Image.new_from_icon_name(name or 'changes-prevent-symbolic', 6); im.set_pixel_size(44 if name else 34); return im
    def hold(self, *_, n=0):   # keep the keyboard here so nothing else sees the password
        r = Gdk.Display.get_default().get_default_seat().grab(self.get_window(), Gdk.SeatCapabilities.KEYBOARD, True, None, None, None)
        if r != Gdk.GrabStatus.SUCCESS and n < 20 and not self.over: GLib.timeout_add(100, lambda: self.hold(n=n+1) and False)
        return False
    def bad(self, on): c = self.card.get_style_context(); c.add_class('bad') if on else c.remove_class('bad')
    def say(self, t=None):
        if t is None: t = 'Caps Lock is on' if self.keys.get_caps_lock_state() else ''
        self.note.set_text(t)
    def typed(self, *_):
        self.ok.set_sensitive(bool(self.entry.get_text()) and self.waiting is None)
        if self.entry.get_text(): self.bad(False); self.say()
    def peek(self, *_): on = not self.entry.get_visibility(); self.entry.set_visibility(on); self.eye.get_child().set_from_icon_name('view-conceal-symbolic' if on else 'view-reveal-symbolic', 2); self.eye.set_tooltip_text('Hide password' if on else 'Show password'); self.entry.grab_focus_without_selecting()
    def swap(self, *_): self.i = (self.i + 1) % len(self.ids); self.entry.set_text(''); self.bad(False); self.say(); self.begin()
    def begin(self):
        old, self.session = self.session, None
        if old: old.cancel()
        self.who.set_label(person(self.ids[self.i])); self.asked = False; self.waiting = None
        s = self.session = PolkitAgent.Session.new(self.ids[self.i], self.cookie)
        s.connect('request', self.request); s.connect('completed', self.completed); s.connect('show-error', lambda s, t: s is self.session and self.say(t)); s.connect('show-info', lambda s, t: s is self.session and self.say(t)); s.initiate()
    def request(self, s, prompt, echo):
        if s is not self.session: return
        self.asked = True; p = prompt.strip().rstrip(':'); self.entry.set_placeholder_text(p or 'Password')
        if self.waiting is not None: self.answer()
    def send(self, *_):
        if not self.entry.get_text() or self.waiting is not None: return
        self.waiting = self.entry.get_text(); self.ok.set_sensitive(False); self.entry.set_sensitive(False); self.bad(False); self.say('Checking…')
        if self.asked: self.answer()
    def answer(self): t, self.waiting, self.asked = self.waiting, '', False; self.session.response(t)
    def completed(self, s, ok):
        if s is not self.session or self.over: return
        if ok: self.session = None; self.finish(True, False); return
        self.session = None; self.tries += 1; self.entry.set_text(''); self.entry.set_sensitive(True)
        if self.tries >= 3: self.finish(False, False); return
        self.begin(); self.bad(True); self.say('Wrong password. Try again.'); self.entry.grab_focus()
    def finish(self, ok, cancelled):
        if self.over: return
        self.over = True; s, self.session = self.session, None
        if s: s.cancel()
        self.entry.set_text(''); self.keys.disconnect(self.caps); Gdk.Display.get_default().get_default_seat().ungrab(); self.hide(); self.destroy(); self.done(ok, cancelled)

class Agent:
    def __init__(self, subject):
        self.subject = subject; self.queue = []; self.now = None; self.bus = Gio.bus_get_sync(Gio.BusType.SYSTEM); self.owner = None
        self.bus.register_object(PATH, Gio.DBusNodeInfo.new_for_xml(IFACE).interfaces[0], self.call, None, None)
        self.first = True; Gio.bus_watch_name_on_connection(self.bus, BUS, Gio.BusNameWatcherFlags.AUTO_START, self.up, self.down)
    def up(self, _, name, owner):   # also runs again if polkit restarts
        self.owner = owner
        try: self.bus.call_sync(BUS, '/org/freedesktop/PolicyKit1/Authority', 'org.freedesktop.PolicyKit1.Authority', 'RegisterAuthenticationAgent', GLib.Variant('((sa{sv})ss)', (self.subject, os.environ.get('LANG') or 'C', PATH)), None, 0, 5000, None)
        except GLib.Error as e: print('cannot register:', e.message, file=sys.stderr); sys.stderr.flush(); os._exit(1)   # autostart then runs the stock prompt
        print('ready', flush=True)
    def down(self, *_): self.owner = None
    def call(self, bus, sender, path, iface, method, args, inv):
        if sender != self.owner: inv.return_dbus_error(BUS + '.Error.NotAuthorized', 'Only polkit may ask'); return
        if method == 'CancelAuthentication':
            c = args.unpack()[0]; self.queue = [q for q in self.queue if q[0][4] != c or self.reply(q[1], False, True)]
            if self.now and self.now.cookie == c: self.now.finish(False, True)
            inv.return_value(None); return
        self.queue.append((args.unpack(), inv)); self.next()
    def reply(self, inv, ok, cancelled):
        if ok: inv.return_value(None)
        else: inv.return_dbus_error(BUS + ('.Error.Cancelled' if cancelled else '.Error.Failed'), 'Cancelled' if cancelled else 'Not authenticated')
    def next(self):
        if self.now or not self.queue: return
        (action, message, icon, details, cookie, raw), inv = self.queue.pop(0); ids = []
        for kind, d in raw:
            if kind == 'unix-user': ids.append(Polkit.UnixUser.new(d['uid']))
            elif kind == 'unix-group': pass   # polkit expands groups to users itself
        if not ids: self.reply(inv, False, False); GLib.idle_add(self.next); return
        def done(ok, cancelled): self.now = None; self.reply(inv, ok, cancelled); GLib.idle_add(lambda: self.next() and False)
        try: self.now = Prompt(action, message, icon, details, cookie, ids, done)
        except Exception:   # never leave an app hanging: fail this one and let the stock prompt take over
            import traceback; traceback.print_exc(); self.reply(inv, False, False); self.bus.flush_sync(None); os._exit(1)

def style():
    st = Gtk.Settings.get_default(); n = conf.icons(); st.set_property('gtk-application-prefer-dark-theme', True)
    if any(os.path.isdir(d + '/icons/' + n) for d in [GLib.get_user_data_dir(), *GLib.get_system_data_dirs()]): st.set_property('gtk-icon-theme-name', n)
    p = Gtk.CssProvider(); p.load_from_data(CSS.encode()); Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), p, 900)

def main():
    style()
    if '--process' in sys.argv:   # testing: answer for one process only
        pid = int(sys.argv[sys.argv.index('--process') + 1]); start = int(open(f'/proc/{pid}/stat').read().rsplit(')', 1)[1].split()[19])
        subject = ('unix-process', {'pid': GLib.Variant('u', pid), 'start-time': GLib.Variant('t', start), 'uid': GLib.Variant('i', os.getuid())})
    else:
        sid = os.environ.get('XDG_SESSION_ID')
        if not sid: sys.exit('no session id')
        subject = ('unix-session', {'session-id': GLib.Variant('s', sid)})
    signal.signal(signal.SIGINT, signal.SIG_DFL); signal.signal(signal.SIGTERM, signal.SIG_DFL); agent = Agent(subject); Gtk.main()
if __name__ == '__main__': main()
