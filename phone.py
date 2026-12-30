"""The phone, through KDE Connect: battery, files, ring, its notifications. Loaded by glassbar.py."""
import os, shutil, time
from gi.repository import Gtk, Gio, GLib
from __main__ import Card, cls, label, box, sym, btn, pad, bg, sh, spawn
import subprocess

N = 'org.kde.kdeconnect'; ROOT = '/modules/kdeconnect'; D = N + '.device'; P = 'org.freedesktop.DBus.Properties'
def here(): return bool(shutil.which('kdeconnect-cli') or os.path.exists('/usr/share/dbus-1/services/org.kde.kdeconnect.service'))
def call(path, iface, meth, args=None, wake=False, wait=2500): return Gio.bus_get_sync(Gio.BusType.SESSION).call_sync(N, path, iface, meth, args, None, Gio.DBusCallFlags.NONE if wake else Gio.DBusCallFlags.NO_AUTO_START, wait, None).unpack()
def props(path, iface): return call(path, P, 'GetAll', GLib.Variant('(s)', (iface,)))[0]
def phones(wake=False, notes=False):
    """Paired ones first. [] when nothing is there or the service sleeps."""
    try: ids = call(ROOT, N + '.daemon', 'devices', GLib.Variant('(bb)', (False, False)), wake)[0]
    except GLib.Error: return []
    out = []
    for i in ids:
        d = f'{ROOT}/devices/{i}'
        try: p = props(d, D)
        except GLib.Error: continue
        x = dict(id=i, path=d, name=p.get('name') or 'Phone', type=p.get('type') or 'phone', near=bool(p.get('isReachable')), paired=bool(p.get('isPaired')), asks=bool(p.get('isPairRequestedByPeer')), asked=bool(p.get('isPairRequested')), key=p.get('verificationKey') or '', pc=None, plug=False, notes=[])
        if not (x['paired'] or x['near']): continue
        if not x['paired'] and not x['key'] and (x['asks'] or x['asked']):
            try: x['key'] = call(d, D, 'verificationKey')[0]
            except GLib.Error: pass
        if x['paired'] and x['near']:
            try: b = props(d + '/battery', D + '.battery'); x['pc'] = b['charge'] if b.get('charge', -1) >= 0 else None; x['plug'] = bool(b.get('isCharging'))
            except (GLib.Error, KeyError): pass
            if notes:
                try:
                    for k in call(d + '/notifications', D + '.notifications', 'activeNotifications')[0][:12]:
                        try: q = props(f'{d}/notifications/{k}', D + '.notifications.notification'); x['notes'].append(dict(id=k, app=q.get('appName') or '', title=q.get('title') or '', text=q.get('text') or q.get('ticker') or '', can=bool(q.get('dismissable'))))
                        except GLib.Error: pass
                except GLib.Error: pass
        out.append(x)
    return sorted(out, key=lambda x: (not x['paired'], not x['near'], x['name'].lower()))
def line(l):
    """What quick settings says."""
    if not here(): return 'Not set up', False
    p = next((x for x in l if x['paired']), None)
    if not p: return 'Not linked', False
    return ((f"{p['pc']}% · " if p['pc'] is not None else '') + p['name'], True) if p['near'] else (p['name'] + ' · away', False)
def setup():
    """Install KDE Connect with the PC's own package manager. The password prompt is the system's."""
    for tool, cmd in (('apt-get', ('apt-get', 'install', '-y', '--no-install-recommends', 'kdeconnect')), ('dnf', ('dnf', 'install', '-y', 'kde-connect')), ('pacman', ('pacman', '-S', '--noconfirm', 'kdeconnect')), ('zypper', ('zypper', '-n', 'install', 'kdeconnect-kde'))):
        if shutil.which(tool):
            r = subprocess.run(['pkexec', *cmd], capture_output=True, text=True); return None if r.returncode == 0 else 'Not installed, the password was not given.' if r.returncode in (126, 127) else (r.stderr.strip().splitlines() or ['It did not work.'])[-1]
    return 'Install the package "kdeconnect" first.'

class Phone(Card):
    def __init__(self, shell): super().__init__(shell); self.body = box(True, 8); self.add(pad(self.body, 10, 10, 10, 10)); self.seen = None; self.word = ''; self.busy = False; self.ringing = 0
    def refresh(self): self.seen = None; self.word = ''; self.build([], True); self.read(); GLib.timeout_add(1500, lambda: self.get_visible() and (self.read() or True))
    def read(self): here() and bg(lambda: phones(True, True), self.build)
    def build(self, l, first=False):
        now = (l, first, self.word, self.busy, here())
        if now == self.seen: return
        self.seen = now; b = self.body; [c.destroy() for c in b.get_children()]; mine = [x for x in l if x['paired']]; new = [x for x in l if not x['paired']]
        if not here():
            t = box(True, 6, label('Link your phone', 'h'), label('Its notifications show up here, and files go both ways. This needs KDE Connect on the PC and on the phone.', 'dim', wrap=True)); g = btn(label('Installing…' if self.busy else 'Install KDE Connect', x=.5), self.install, 'pill'); g.set_sensitive(not self.busy); b.pack_start(cls(t, 'card'), False, False, 0); b.pack_start(g, False, False, 0)
        elif first and not l: b.pack_start(cls(box(True, 0, label('Looking for your phone…', 'dim')), 'card'), False, False, 0)
        for x in mine: self.show_phone(b, x)
        if here() and not first and not mine: b.pack_start(cls(box(True, 6, label('Link your phone', 'h'), *(label(t, 'dim', wrap=True) for t in ('1.  Install KDE Connect on the phone', '2.  Same Wi-Fi as this PC', '3.  Open it, they find each other'))), 'card'), False, False, 0)
        for x in new:
            r = box(False, 10, sym('phone', 18)); ask = x['asks'] or x['asked']; t = box(True, 1, label(x['name'], 'h', chars=1), label((f"Same code on both? {x['key']}" if x['key'] else 'Say yes on the phone') if ask else 'Not linked yet', 'dim', 'small', chars=1)); r.pack_start(t, True, True, 0)
            if x['asks']: r.pack_start(self.go('Accept', x, 'acceptPairing', 'main'), False, False, 0)
            r.pack_start(self.go('Cancel' if ask else 'Link', x, 'cancelPairing' if ask else 'requestPairing'), False, False, 0); b.pack_start(cls(r, 'card'), False, False, 0)
        if self.word: b.pack_start(label(self.word, 'dim', 'small', x=.5, wrap=True), False, False, 0)
        b.show_all(); self.resize(360, 1)
    def go(self, t, x, meth, *c):
        def f(): bg(lambda: self.ask(x['path'], D, meth), lambda _: self.read())
        w = btn(label(t, 'small', ell=False), f, *(c or ('pill',))); w.set_valign(Gtk.Align.CENTER); return w
    def ask(self, *a):
        try: call(*a); return True
        except GLib.Error as e: print('phone:', e.message); return False
    def show_phone(self, b, x):
        im = sym('phone', 30); s = 'Away' if not x['near'] else 'Charging' if x['plug'] else 'Connected'; r = box(False, 12, im); t = box(True, 2, label(x['name'], 'h', chars=1), label(s + (f"  ·  {x['pc']}%" if x['pc'] is not None else ''), 'dim', 'small')); t.set_valign(Gtk.Align.CENTER); r.pack_start(t, True, True, 0); c = cls(box(True, 9, r), 'card')
        if x['pc'] is not None: c.pack_start(cls(Gtk.ProgressBar(fraction=x['pc']/100), 'fat', *(['low'] if x['pc'] <= 15 and not x['plug'] else [])), False, False, 0)
        b.pack_start(c, False, False, 0)
        if not x['near']: b.pack_start(label('Open KDE Connect on the phone, on the same Wi-Fi', 'dim', 'small', x=.5), False, False, 0); return
        g = box(False, 6); g.set_homogeneous(True)
        for ic, n, f in (('document-send', 'Send files', lambda: self.pick(x)), ('edit-paste', 'Send clipboard', lambda: self.do(x, '/clipboard', '.clipboard', 'sendClipboard', 'Clipboard sent')), ('audio-volume-high', 'Ring', lambda: self.do(x, '/findmyphone', '.findmyphone', 'ring', 'The phone rings'))): g.pack_start(btn(box(True, 5, sym(ic, 16), label(n, 'small', x=.5)), f, 'mode'), True, True, 0)
        b.pack_start(g, False, False, 0)
        if x['notes']:
            v = cls(box(True, 8), 'card'); v.pack_start(label('On the phone', 'dim', 'small'), False, False, 0); b.pack_start(v, False, False, 0)
            for n in x['notes'][:5]:
                r = box(False, 8); r.pack_start(box(True, 1, label(n['title'] or n['app'], 'h', chars=1), label(' · '.join(t for t in (n['app'] if n['title'] else '', ' '.join(n['text'].split())) if t), 'dim', 'small', chars=1)), True, True, 0); v.pack_start(r, False, False, 0)
                if n['can']: k = btn(sym('window-close', 13), lambda n=n: bg(lambda: self.ask(f"{x['path']}/notifications/{n['id']}", D + '.notifications.notification', 'dismiss'), lambda _: self.read()), 'gone', tip='Clear it on the phone too'); k.set_valign(Gtk.Align.CENTER); r.pack_start(k, False, False, 0)
    def tell(self, t): self.word = t; self.seen = None; self.read()
    def do(self, x, path, iface, meth, said): bg(lambda: self.ask(x['path'] + path, D + iface, meth), lambda ok: self.tell(said if ok else 'The phone app does not allow that. Look at its plug-in settings.'))
    def pick(self, x):
        self.close_(); d = self.dlg = Gtk.FileChooserNative.new(f"Send to {x['name']}", None, Gtk.FileChooserAction.OPEN, 'Send', 'Cancel'); d.set_select_multiple(True)
        def got(_, r):
            u = d.get_uris(); d.destroy(); self.dlg = None
            if r == Gtk.ResponseType.ACCEPT and u: self.send(x, u)
        d.connect('response', got); d.show()
    def send(self, x, uris):
        import agenda; bg(lambda: [self.ask(x['path'] + '/share', D + '.share', 'shareUrl', GLib.Variant('(s)', (u,))) for u in uris], lambda r: agenda.notify(f"Sending to {x['name']}" if all(r) else 'Sending did not work', f'{len(uris)} files' if len(uris) > 1 else GLib.uri_unescape_string(uris[0].rsplit('/', 1)[1], None) or '', 'phone', low=True))
    def install(self):
        self.busy = True; self.close_()   # the password window needs the screen
        def done(e):
            import agenda; self.busy = False; agenda.notify('KDE Connect is ready' if not e else 'KDE Connect was not installed', e or 'Now install it on the phone and open it.', 'phone', (('go', 'Go on'),) if not e else (), lambda r: self.get_visible() or self.toggle(), low=True)
        bg(setup, done)
