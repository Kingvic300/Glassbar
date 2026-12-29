#!/usr/bin/env python3
"""Black glass version of the "Unlock Login Keyring" question of GNOME Keyring (gcr-prompter). D-Bus starts it on demand.
The password is encrypted by gcr itself (GcrSecretExchange) and only goes back to the program that asked. Any trouble at the start: the stock prompt takes over."""
import ctypes as C, os, signal, sys
NAME = sys.argv[1] if len(sys.argv) > 1 else 'org.gnome.keyring.SystemPrompter'
def stock():
    for d in ('/usr/libexec', '/usr/lib/gcr', '/usr/lib', '/usr/lib/gcr-4', '/usr/lib/x86_64-linux-gnu/gcr', '/usr/lib/x86_64-linux-gnu'):
        for f in ('gcr-prompter', 'gcr4-prompter'):
            if os.access(f'{d}/{f}', os.X_OK): os.execl(f'{d}/{f}', f)
    sys.exit('no stock prompter found')
try:
    from askpass import *
    from askpass import Prompt, add, text, style
    for so in ('libgcr-4.so.4', 'libgcr-base-3.so.1'):
        try: L = C.CDLL(so); break
        except OSError: L = None
    for f, res, args in (('new', C.c_void_p, [C.c_char_p]), ('begin', C.c_void_p, [C.c_void_p]), ('receive', C.c_int, [C.c_void_p, C.c_char_p]), ('send', C.c_void_p, [C.c_void_p, C.c_char_p, C.c_ssize_t])):
        fn = getattr(L, 'gcr_secret_exchange_' + f); fn.restype, fn.argtypes = res, args
    GL = C.CDLL('libglib-2.0.so.0'); GL.g_free.argtypes = [C.c_void_p]; OB = C.CDLL('libgobject-2.0.so.0'); OB.g_object_unref.argtypes = [C.c_void_p]
    if not Gtk.init_check([])[0]: raise RuntimeError('no display')
except Exception as e: print('glassbar keyring prompt:', e, file=sys.stderr); stock()

CB = 'org.gnome.keyring.internal.Prompter.Callback'
IFACE = '''<node><interface name="org.gnome.keyring.internal.Prompter">
<method name="BeginPrompting"><arg type="o" direction="in"/></method>
<method name="PerformPrompt"><arg type="o" direction="in"/><arg type="s" direction="in"/><arg type="a{sv}" direction="in"/><arg type="s" direction="in"/></method>
<method name="StopPrompting"><arg type="o" direction="in"/></method></interface></node>'''
class Exchange:
    def __init__(self): self.x = L.gcr_secret_exchange_new(None)
    def text(self, p): t = C.string_at(p).decode(); GL.g_free(p); return t
    def begin(self): return self.text(L.gcr_secret_exchange_begin(self.x))
    def receive(self, t): return bool(L.gcr_secret_exchange_receive(self.x, t.encode()))
    def send(self, secret): return self.text(L.gcr_secret_exchange_send(self.x, None if secret is None else secret.encode(), -1))
    def __del__(self): OB.g_object_unref(self.x)

class KeyPrompt(Prompt):
    """answer(ok, secret or None, ticked) is called once per question, the window then waits for the verdict."""
    def __init__(self, kind, p, answer):
        Gtk.Window.__init__(self, title='Password needed'); self.answer_, self.kind, self.over, self.waiting, self.session = answer, kind, False, None, None
        self.set_decorated(False); self.set_skip_taskbar_hint(True); self.set_skip_pager_hint(True); self.set_keep_above(True); self.stick(); self.set_type_hint(Gdk.WindowTypeHint.DIALOG); self.set_app_paintable(True)
        v = self.get_screen().get_rgba_visual(); v and self.set_visual(v)
        d = Gdk.Display.get_default(); _, x, y = d.get_default_seat().get_pointer().get_position()[0:3]; g = d.get_monitor_at_point(x, y).get_geometry(); self.set_default_size(g.width, g.height); self.move(g.x, g.y); self.fullscreen()
        self.card = b = add(Gtk.Box(orientation=1, spacing=0), 'card'); b.set_size_request(440, -1); b.set_halign(Gtk.Align.CENTER); b.set_valign(Gtk.Align.CENTER)
        ring = add(Gtk.Box(), 'ring'); ring.set_halign(Gtk.Align.CENTER); ring.pack_start(self.picture('dialog-password-symbolic', ''), True, True, 0)
        self.title, self.sub, self.note = text('', 'title'), text('', 'sub'), text('', 'note')
        self.field, self.entry, self.eye = self.line('Password'); self.field2, self.entry2, _ = self.line('Same password again')
        self.tick = Gtk.CheckButton(); self.tick.set_halign(Gtk.Align.CENTER); self.no = Gtk.Button(); self.ok = add(Gtk.Button(), 'go')
        row = Gtk.Box(spacing=10, homogeneous=True); row.pack_start(self.no, True, True, 0); row.pack_start(self.ok, True, True, 0)
        for w, gap in ((ring, 18), (self.title, 8), (self.sub, 18), (self.field, 10), (self.field2, 10), (self.tick, 4), (self.note, 14), (row, 0)): b.pack_start(w, False, False, 0); w.set_margin_bottom(gap)
        back = add(Gtk.EventBox(), 'dim'); back.add(b); self.add(back); self.blur = self.frost(g)
        if self.blur: add(back, 'blur'); self.connect('draw', self.paint)
        self.entry.connect('activate', lambda *_: self.entry2.grab_focus() if self.new else self.send()); self.entry2.connect('activate', self.send); self.ok.connect('clicked', self.send); self.no.connect('clicked', lambda *_: self.reply(False)); self.eye.connect('clicked', self.peek)
        self.connect('key-press-event', lambda _, e: e.keyval == Gdk.KEY_Escape and (self.reply(False) or True)); self.connect('delete-event', lambda *_: self.reply(False) or True); self.connect('map-event', self.hold)
        self.keys = Gdk.Keymap.get_default(); self.caps = self.keys.connect('state-changed', lambda *_: self.waiting is None and self.say())
        self.get_child().show_all(); self.ask(kind, p); self.show(); self.present_with_time(Gdk.CURRENT_TIME)
    def line(self, hint):
        f = add(Gtk.Box(spacing=4), 'field'); e = Gtk.Entry(visibility=False, invisible_char=ord('●'), placeholder_text=hint, has_frame=False, input_purpose=Gtk.InputPurpose.PASSWORD); y = add(Gtk.Button(relief=2, tooltip_text='Show password'), 'eye'); y.set_can_focus(False); y.add(Gtk.Image.new_from_icon_name('view-reveal-symbolic', 2))
        f.pack_start(e, True, True, 0); f.pack_start(y, False, False, 0); e.connect('changed', self.typed); e.connect('focus-in-event', lambda *_: add(f, 'on') and False); e.connect('focus-out-event', lambda *_: f.get_style_context().remove_class('on')); return f, e, y
    def ask(self, kind, p):
        """Show a question. Runs again in the same window after a wrong password."""
        self.kind, self.waiting = kind, None; pw = kind == 'password'; self.new = pw and bool(p.get('password-new')); warn = p.get('warning') or ''
        self.title.set_text(p.get('message') or p.get('title') or 'Password needed'); self.sub.set_text(p.get('description') or ''); self.sub.set_visible(bool(p.get('description')))
        self.field.set_visible(pw); self.field2.set_visible(self.new); self.entry2.get_parent().get_children()[1].hide(); self.entry.set_placeholder_text('New password' if self.new else 'Password')
        self.entry.set_text(''); self.entry2.set_text(''); self.card.set_sensitive(True); t = p.get('choice-label') or ''; self.tick.set_label(t.replace('_', '')); self.tick.set_visible(bool(t)); self.tick.set_active(bool(p.get('choice-chosen')))
        self.no.set_label((p.get('cancel-label') or 'Cancel').replace('_', '')); self.ok.set_label((p.get('continue-label') or ('Unlock' if pw else 'Continue')).replace('_', '')); self.typed(); self.bad(bool(warn)); self.say(warn or None)
        (self.entry if pw else self.ok).grab_focus()
    def typed(self, *_):
        self.ok.set_sensitive(self.waiting is None and (self.kind != 'password' or self.new or bool(self.entry.get_text())))
        if self.entry.get_text(): self.bad(False); self.say()
    def send(self, *_):
        if self.waiting is not None or not self.ok.get_sensitive(): return
        if self.new and self.entry.get_text() != self.entry2.get_text(): self.bad(True); self.say('The two passwords differ.'); return self.entry2.grab_focus()
        self.reply(True)
    def reply(self, ok):
        if self.waiting is not None or self.over: return
        self.waiting = True; s = self.entry.get_text() if ok and self.kind == 'password' else None; self.entry.set_text(''); self.entry2.set_text('')
        self.bad(False); self.say('Checking…' if ok else ''); self.card.set_sensitive(False); self.answer_(ok, s, self.tick.get_active())
    def close_(self):
        if self.over: return
        self.over = True; self.keys.disconnect(self.caps); Gdk.Display.get_default().get_default_seat().ungrab(); self.hide(); self.destroy()

class Ask:
    """One program that wants to ask something."""
    def __init__(self, who, path): self.who, self.path, self.x, self.props, self.met = who, path, Exchange(), {}, False
class Prompter:
    def __init__(self, bus):
        self.bus, self.queue, self.now, self.win, self.idle = bus, [], None, None, 0
        bus.register_object('/org/gnome/keyring/Prompter', Gio.DBusNodeInfo.new_for_xml(IFACE).interfaces[0], self.call, None, None); bus.signal_subscribe('org.freedesktop.DBus', 'org.freedesktop.DBus', 'NameOwnerChanged', '/org/freedesktop/DBus', None, 0, self.gone); self.rest()
    def rest(self):   # nothing to ask for a while: leave, D-Bus starts us again
        if self.idle: GLib.source_remove(self.idle)
        self.idle = GLib.timeout_add_seconds(20, lambda: Gtk.main_quit() or False) if not self.now and not self.queue else 0
    def tell(self, a, method, args=None): self.bus.call(a.who, a.path, CB, method, args, None, 0, -1, None, None)
    def ready(self, a, reply, props, secret=None): self.tell(a, 'PromptReady', GLib.Variant('(sa{sv}s)', (reply, props, a.x.send(secret) if a.met else a.x.begin())))
    def next(self):
        if not self.now and self.queue: self.now = self.queue.pop(0); self.ready(self.now, '', {})
        self.rest()
    def drop(self, a):
        if a in self.queue: self.queue.remove(a)
        if a is self.now:
            self.now = None
            if self.win: self.win.close_(); self.win = None
        GLib.idle_add(lambda: self.next() and False)
    def gone(self, _, s, p, i, sig, args):
        name, _, new = args.unpack()
        if not new:
            for a in [a for a in (*self.queue, self.now) if a and a.who == name]: self.drop(a)
    def call(self, bus, who, path, iface, method, args, inv):
        v = args.unpack(); a = next((a for a in (*self.queue, self.now) if a and (a.who, a.path) == (who, v[0])), None); fail = lambda t: inv.return_dbus_error('org.gnome.keyring.Prompter.Error.Failed', t)
        if method == 'BeginPrompting':
            if a: return fail('already asking')
            self.queue.append(Ask(who, v[0])); inv.return_value(None); return self.next()
        if not a: return fail('not asking')
        if method == 'StopPrompting': inv.return_value(None); self.tell(a, 'PromptDone'); return self.drop(a)
        if a is not self.now or (self.win and self.win.waiting is None): return fail('busy')
        if v[1] not in ('password', 'confirm') or not a.x.receive(v[3]): return fail('bad request')
        a.met = True; a.props.update(v[2]); inv.return_value(None)
        def answer(ok, secret, ticked): a.props['choice-chosen'] = ticked; box = lambda k, v: GLib.Variant('v', GLib.Variant(k, v)); self.ready(a, 'yes' if ok else 'no', {'choice-chosen': box('b', ticked), **({'password-strength': box('i', min(len(secret), 100))} if secret is not None and a.props.get('password-new') else {})}, secret)
        if self.win: self.win.ask(v[1], a.props)
        else: self.win = KeyPrompt(v[1], a.props, answer)

def run():
    style(); signal.signal(signal.SIGINT, signal.SIG_DFL); signal.signal(signal.SIGTERM, signal.SIG_DFL)
    try: p = Prompter(Gio.bus_get_sync(Gio.BusType.SESSION))
    except GLib.Error as e: sys.exit(e.message)
    Gio.bus_own_name_on_connection(p.bus, NAME, Gio.BusNameOwnerFlags.ALLOW_REPLACEMENT, None, lambda *_: Gtk.main_quit()); Gtk.main()
if __name__ == '__main__': run()
