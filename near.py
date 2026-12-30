"""Bluetooth and Wi-Fi inside quick settings: connect headphones, see their battery, type a Wi-Fi password. Loaded by glassbar.py."""
import subprocess, time
from gi.repository import Gtk, Gio, GLib
from __main__ import cls, label, box, sym, btn, pad, bg, sh, spawn

B = 'org.bluez'; DEV = 'org.bluez.Device1'; ADA = 'org.bluez.Adapter1'
def bz(path, iface, meth, args=None, wait=3000): return Gio.bus_get_sync(Gio.BusType.SYSTEM).call_sync(B, path, iface, meth, args, None, Gio.DBusCallFlags.NO_AUTO_START, wait, None).unpack()
def devices():
    """dict(ada, on, devs). Without Bluetooth ada is None."""
    try: o = bz('/', 'org.freedesktop.DBus.ObjectManager', 'GetManagedObjects', wait=1500)[0]
    except GLib.Error: return dict(ada=None, on=False, devs=[])
    ada = next((p for p in sorted(o) if ADA in o[p]), None); out = []
    for p, i in o.items():
        d = i.get(DEV)
        if not d or not p.startswith((ada or '!') + '/'): continue
        name = d.get('Name') or d.get('Alias') or ''; known = bool(d.get('Paired') or d.get('Trusted'))
        if not known and (not d.get('Name') or 'RSSI' not in d): continue   # strangers without a name are of no use
        out.append(dict(path=p, name=d.get('Alias') or name, icon=d.get('Icon') or 'bluetooth-active', on=bool(d.get('Connected')), known=known, paired=bool(d.get('Paired')), pc=i.get('org.bluez.Battery1', {}).get('Percentage'), near=d.get('RSSI', -200)))
    return dict(ada=ada, on=bool(ada and o[ada][ADA].get('Powered')), devs=sorted(out, key=lambda d: (not d['on'], not d['known'], not d['icon'].startswith('audio'), -d['near'] if not d['known'] else 0, d['name'].lower())))
def said(d): return (f"{d['pc']}% · " if d['pc'] is not None else '') + d['name']
ICONS = {'audio-headset': 'audio-headphones', 'audio-headphones': 'audio-headphones', 'audio-card': 'audio-speakers', 'phone': 'phone', 'computer': 'computer', 'input-mouse': 'input-mouse', 'input-keyboard': 'input-keyboard', 'input-gaming': 'input-gaming', 'video-display': 'video-display'}

class Blue(Gtk.Box):
    """The list under the Bluetooth tile."""
    def __init__(self, q): super().__init__(orientation=Gtk.Orientation.VERTICAL); cls(self, 'card'); self.q = q; self.open = False; self.scan = 0; self.busy = {}; self.bad = {}; self.seen = None; self.ada = None
    def toggle(self):
        self.open = not self.open; self.seen = None; self.bad = {}
        for c in self.get_children(): c.destroy()
        if self.open: self.pack_start(label('One moment…', 'dim'), False, False, 0); self.read(); self.show_all()
        else: self.stop()
        self.set_visible(self.open); self.q.fit()
    def shut(self): self.open = False; self.stop(); self.hide()
    def read(self): bg(devices, self.put)
    def look(self):
        """New devices are searched only when asked for, it can make running music stutter."""
        a = self.ada
        if not a or self.scan: return
        self.scan = time.time() + 30; self.seen = None
        def go():
            try: bz(a, ADA, 'StartDiscovery')
            except GLib.Error as e: print('bluetooth:', e.message)
        bg(go, lambda _: self.read()); GLib.timeout_add_seconds(30, lambda: self.stop() and False)
    def stop(self):
        a = self.ada
        if not self.scan: return
        self.scan = 0; self.seen = None
        def go():
            try: bz(a, ADA, 'StopDiscovery')
            except GLib.Error: pass
        bg(go, lambda _: self.open and self.read())
    def put(self, r):
        if not self.open: return
        self.ada = r['ada']; now = (r['on'], bool(self.scan), dict(self.busy), dict(self.bad), [{k: v for k, v in d.items() if k != 'near'} for d in r['devs']])
        if now == self.seen: return
        self.seen = now; [c.destroy() for c in self.get_children()]
        if not r['ada'] or not r['on']: self.pack_start(label('Bluetooth is off' if r['ada'] else 'This PC has no Bluetooth', 'dim'), False, False, 0); self.show_all(); return self.q.fit()
        for d in [x for x in r['devs'] if x['known'] or self.scan][:8]: self.pack_start(self.line(d), False, False, 0)
        if not self.get_children(): self.pack_start(label('No devices yet', 'dim'), False, False, 0)
        t = label('Looking for new devices…' if self.scan else 'Look for new devices', 'small', x=.5); b = btn(t, self.stop if self.scan else self.look, 'pill', tip='Stop looking' if self.scan else 'Put the headphones in pairing mode first'); self.pack_start(pad(b, 6), False, False, 0); self.show_all(); self.q.fit()
    def line(self, d):
        p = d['path']; row = box(False, 10); row.pack_start(sym(ICONS.get(d['icon'], 'bluetooth-active'), 14), False, False, 0); row.pack_start(label(d['name'], chars=1), True, True, 0)
        st = self.busy.get(p) or self.bad.get(p) or ('Connected' if d['on'] else 'Saved' if d['known'] else 'New')
        if d['on'] and d['pc'] is not None and p not in self.busy: g = Gtk.ProgressBar(fraction=d['pc']/100); cls(g, 'fat', *(['low'] if d['pc'] <= 15 else [])); g.set_size_request(34, -1); g.set_valign(Gtk.Align.CENTER); row.pack_start(g, False, False, 0); st = f"{d['pc']}%"
        row.pack_start(label(st, 'small', 'late' if p in self.bad and p not in self.busy else 'dim', ell=False), False, False, 0); b = btn(row, lambda: self.press(d), tip='Disconnect' if d['on'] else 'Connect'); b.set_sensitive(p not in self.busy)
        b.connect('button-press-event', lambda _, e: e.button == 3 and d['known'] and (self.menu(d, e) or True)); return b
    def menu(self, d, e):
        m = Gtk.Menu()
        for n, f in (('Disconnect' if d['on'] else 'Connect', lambda: self.press(d)), ('Forget this device', lambda: self.run(d, 'Forgetting…', lambda: bz(self.ada, ADA, 'RemoveDevice', GLib.Variant('(o)', (d['path'],))))), ('Bluetooth settings', lambda: self.q.out('blueman-manager'))): i = Gtk.MenuItem(label=n); i.connect('activate', lambda _, f=f: f()); m.append(i)
        self.q.pop_menu(m, e)
    def press(self, d):
        p = d['path']
        def join():
            if not d['paired']: bz(p, DEV, 'Pair', wait=45000); bz(p, 'org.freedesktop.DBus.Properties', 'Set', GLib.Variant('(ssv)', (DEV, 'Trusted', GLib.Variant('b', True))))
            bz(p, DEV, 'Connect', wait=45000)
        self.run(d, 'Disconnecting…', lambda: bz(p, DEV, 'Disconnect', wait=15000)) if d['on'] else self.run(d, 'Pairing…' if not d['paired'] else 'Connecting…', join)
    def run(self, d, word, work):
        p = d['path']; self.busy[p] = word; self.bad.pop(p, None); new = not d['paired']
        def go():
            try: work(); return None
            except GLib.Error as e: return Gio.DBusError.get_remote_error(e) or '', e.message
        def done(e):
            self.busy.pop(p, None)
            if e and 'AlreadyConnected' not in e[0]: self.bad[p] = 'Needs a code' if new and 'Authentication' in e[0] else 'Not found nearby' if any(w in e[1].lower() for w in ('page-timeout', 'host is down', 'not available')) else 'No answer'; print('bluetooth:', *e)
            self.read(); self.q.poll()
        bg(go, done); self.read()

def wifi(ssid, word):
    """Join with a password. It goes in by the pipe, so no other program can read it off the command line. None: joined, else what to say."""
    had = sh('nmcli', '-t', '-f', 'UUID', 'connection', 'show').split()
    try: r = subprocess.run(['nmcli', '-w', '40', '--ask', 'device', 'wifi', 'connect', ssid], input=word + '\n', capture_output=True, text=True, timeout=60, env={**__import__('os').environ, 'LC_ALL': 'C'})
    except (OSError, subprocess.TimeoutExpired): r = None
    if r and r.returncode == 0: return None
    for l in sh('nmcli', '-t', '-f', 'UUID,NAME', 'connection', 'show').splitlines():   # what a wrong password leaves behind
        u, n = l.split(':', 1)
        if u not in had and n.replace('\\:', ':').startswith(ssid): sh('nmcli', 'connection', 'delete', 'uuid', u)
    e = r.stderr.lower() if r else ''; return 'Wrong password' if 'secrets were required' in e or 'property is invalid' in e or '802-1x' in e else 'Network not found' if 'no network with ssid' in e else 'Could not connect'

class Ask(Gtk.Box):
    """A password line that opens under a network."""
    def __init__(self, q, ssid):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=4); self.q = q; self.ssid = ssid; self.e = Gtk.Entry(placeholder_text='Password', visibility=False); self.e.set_input_purpose(Gtk.InputPurpose.PASSWORD); self.e.connect('activate', lambda _: self.go())
        self.e.set_icon_from_icon_name(1, 'view-reveal-symbolic'); self.e.connect('icon-press', lambda *_: self.e.set_visibility(not self.e.get_visibility())); f = cls(box(False, 6), 'field', 'slim'); f.pack_start(self.e, True, True, 0); self.b = btn(label('Join', 'small', ell=False), self.go, 'pill', 'wipe'); self.b.set_valign(Gtk.Align.CENTER); f.pack_start(self.b, False, False, 0)
        self.t = label('', 'small', 'late'); self.t.set_no_show_all(True); self.pack_start(f, False, False, 0); self.pack_start(pad(self.t, 0, 0, 2, 6), False, False, 0)
    def go(self):
        w = self.e.get_text()
        if len(w) < 5: return self.err('A Wi-Fi password has at least 8 letters')
        self.t.hide(); self.b.get_child().set_text('Joining…'); self.set_sensitive(False); bg(lambda: wifi(self.ssid, w), self.done)
    def done(self, r):
        self.q.poll()
        if self.q.asking is not self: return
        if r is None: self.q.asking = None; self.q.look_nets(); return
        self.set_sensitive(True); self.b.get_child().set_text('Join'); self.err(r); self.e.grab_focus()
    def err(self, t): self.t.set_text(t); self.t.show(); self.q.fit()
