"""The phone, through KDE Connect: battery, files, text, ring, music, its notifications, control of this PC. iPhones: see iphone.py. Loaded by glassbar.py."""
import glob, json, os, shutil, sys, time
from gi.repository import Gtk, Gio, GLib
from __main__ import Card, cfg, save_cfg, cls, label, box, sym, btn, pad, bg, sh, spawn
import desk, iphone
import subprocess

N = 'org.kde.kdeconnect'; ROOT = '/modules/kdeconnect'; D = N + '.device'; P = 'org.freedesktop.DBus.Properties'
def here(): return bool(shutil.which('kdeconnect-cli') or os.path.exists('/usr/share/dbus-1/services/org.kde.kdeconnect.service'))
def call(path, iface, meth, args=None, wake=False, wait=2500): return Gio.bus_get_sync(Gio.BusType.SESSION).call_sync(N, path, iface, meth, args, None, Gio.DBusCallFlags.NONE if wake else Gio.DBusCallFlags.NO_AUTO_START, wait, None).unpack()
def start():
    """Some systems (Kali) keep KDE Connect from starting by itself. Opening the card means it is wanted, so start it here."""
    if time.monotonic() - start.last < 15: return
    start.last = time.monotonic(); f = next((p for p in [shutil.which('kdeconnectd'), '/usr/libexec/kdeconnectd', '/usr/lib/kdeconnectd', '/usr/lib/libexec/kdeconnectd', *glob.glob('/usr/lib/*/libexec/kdeconnectd')] if p and os.path.exists(p)), None)
    if f: subprocess.Popen([f], start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
start.last = -99
def props(path, iface): return call(path, P, 'GetAll', GLib.Variant('(s)', (iface,)))[0]
def phones(wake=False, notes=False):
    """Paired ones first. [] when nothing is there or the service sleeps."""
    try: ids = call(ROOT, N + '.daemon', 'devices', GLib.Variant('(bb)', (False, False)), wake)[0]
    except GLib.Error as e:
        if wake and 'ServiceUnknown' in (Gio.DBusError.get_remote_error(e) or ''): start()
        return []
    out = []
    for i in ids:
        d = f'{ROOT}/devices/{i}'
        try: p = props(d, D)
        except GLib.Error: continue
        x = dict(id=i, path=d, name=p.get('name') or 'Phone', type=p.get('type') or 'phone', near=bool(p.get('isReachable')), paired=bool(p.get('isPaired')), asks=bool(p.get('isPairRequestedByPeer')), asked=bool(p.get('isPairRequested')), key=p.get('verificationKey') or '', pc=None, plug=False, notes=[], has=[], apple=False, mp=None, bars=None)
        if not (x['paired'] or x['near']): continue
        if not x['paired'] and not x['key'] and (x['asks'] or x['asked']):
            try: x['key'] = call(d, D, 'verificationKey')[0]
            except GLib.Error: pass
        if x['paired']:
            s = [k.replace('kdeconnect_', '') for k in p.get('supportedPlugins') or ()]; x['apple'] = bool(s) and 'notifications' not in s     # the iPhone app cannot pass them on
        if x['paired'] and x['near']:
            try: x['has'] = [k.replace('kdeconnect_', '') for k in call(d, D, 'loadedPlugins')[0]]
            except GLib.Error: pass
            try: b = props(d + '/battery', D + '.battery'); x['pc'] = b['charge'] if b.get('charge', -1) >= 0 else None; x['plug'] = bool(b.get('isCharging'))
            except (GLib.Error, KeyError): pass
            if notes and 'mprisremote' in x['has']:
                try:
                    m = props(d + '/mprisremote', D + '.mprisremote')
                    if m.get('title'): x['mp'] = dict(title=m['title'], by=m.get('artist') or m.get('player') or '', on=bool(m.get('isPlaying')))
                except GLib.Error: pass
            if notes and 'connectivity_report' in x['has']:
                try: m = props(d + '/connectivity_report', D + '.connectivity_report'); x['bars'] = (m.get('cellularNetworkType') or '', m.get('cellularNetworkStrength', -1))
                except GLib.Error: pass
            if notes and 'notifications' in x['has']:
                try:
                    for k in call(d + '/notifications', D + '.notifications', 'activeNotifications')[0][:12]:
                        try: q = props(f'{d}/notifications/{k}', D + '.notifications.notification'); x['notes'].append(dict(id=k, app=q.get('appName') or '', title=q.get('title') or '', text=q.get('text') or q.get('ticker') or '', can=bool(q.get('dismissable')), reply=bool(q.get('replyId')), at=f'{d}/notifications/{k}'))
                        except GLib.Error: pass
                except GLib.Error: pass
        out.append(x)
    return sorted(out, key=lambda x: (not x['paired'], not x['near'], x['name'].lower()))
def line(l):
    """What quick settings says."""
    i = I and I.on and I; p = next((x for x in l if x['paired']), None)
    if i and not (p and p['near'] and p['pc'] is not None): return (f'{i.pc}% · ' if i.pc is not None else '') + (p['name'] if p else i.name), True
    if not here(): return 'Not set up', False
    if not p: return 'Not linked', False
    return ((f"{p['pc']}% · " if p['pc'] is not None else '') + p['name'], True) if p['near'] else (p['name'] + ' · away', False)
def setup():
    """Install KDE Connect with the PC's own package manager. The password prompt is the system's."""
    for tool, cmd in (('apt-get', ('apt-get', 'install', '-y', '--no-install-recommends', 'kdeconnect')), ('dnf', ('dnf', 'install', '-y', 'kde-connect')), ('pacman', ('pacman', '-S', '--noconfirm', 'kdeconnect')), ('zypper', ('zypper', '-n', 'install', 'kdeconnect-kde'))):
        if shutil.which(tool):
            r = subprocess.run(['pkexec', *cmd], capture_output=True, text=True); return None if r.returncode == 0 else 'Not installed, the password was not given.' if r.returncode in (126, 127) else (r.stderr.strip().splitlines() or ['It did not work.'])[-1]
    return 'Install the package "kdeconnect" first.'

PLAYER = "p=$(busctl --user list --no-legend | grep -o '^org.mpris.MediaPlayer2[^ ]*' | head -1); [ -n \"$p\" ] && dbus-send --session --dest=$p /org/mpris/MediaPlayer2 org.mpris.MediaPlayer2.Player."
VOL = 'pactl set-sink-volume @DEFAULT_SINK@ '
RUN = {'gb-lock': ('Lock the PC', ' '.join(desk.LOCK)), 'gb-sleep': ('Sleep', 'systemctl suspend'), 'gb-play': ('Play or pause', PLAYER + 'PlayPause'), 'gb-next': ('Next song', PLAYER + 'Next'), 'gb-up': ('Louder', VOL + '+10%'), 'gb-down': ('Quieter', VOL + '-10%'), 'gb-mute': ('Sound on or off', 'pactl set-sink-mute @DEFAULT_SINK@ toggle'), 'gb-over': ('Show all windows', 'gapplication action org.glassbar.Shell overview')}
def run_file(i): return os.path.join(os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config'), 'kdeconnect', i, 'kdeconnect_runcommand', 'config')
def runs(i):
    """The commands this phone may run here."""
    try: t = next(l for l in open(run_file(i)) if l.startswith('commands='))[9:].strip()
    except (OSError, StopIteration): return {}
    try:
        if t[:1] == '"': t = json.loads(t)     # same quoting for what we need
        t = t[11:-1] if t.startswith('@ByteArray(') else t; return json.loads(t)
    except ValueError: return None
def let(i, on):
    """Put our commands in or take them out. Commands somebody made in KDE Connect itself stay."""
    was = runs(i)
    if was is None: return False
    now = {k: v for k, v in was.items() if not k.startswith('gb-')}; on and now.update({k: dict(name=n, command=c) for k, (n, c) in RUN.items()})
    f = run_file(i); os.makedirs(os.path.dirname(f), exist_ok=True); q = json.dumps(now).replace('\\', '\\\\').replace('"', '\\"')
    try: keep = [l for l in open(f).read().splitlines() if l and not l.startswith('commands=') and l != '[General]']
    except OSError: keep = []
    with open(f + '.tmp', 'w') as o: o.write('\n'.join(['[General]', f'commands="@ByteArray({q})"', *keep]) + '\n')
    os.replace(f + '.tmp', f); return True
I = None
class Phone(Card):
    def __init__(self, shell):
        global I; super().__init__(shell); self.body = box(True, 8); self.add(pad(self.body, 10, 10, 10, 10)); self.seen = None; self.word = ''; self.busy = False; self.typing = None; self.ent = None; self.more = False; self.l = []; self.warned = False
        I = iphone.IPhone(); I.hear.append(self.news); b = Gio.bus_get_sync(Gio.BusType.SESSION); b.signal_subscribe(N, D + '.share', 'shareReceived', None, None, 0, lambda *a: self.came(a[5].unpack()[0])); b.signal_subscribe(N, D + '.battery', 'refreshed', None, None, 0, lambda *a: self.low(*a[5].unpack()[::-1]))
    def news(self):
        if I.pc is not None: self.low(I.pc, False)
        if self.get_visible(): self.build(self.l)
    def low(self, pc, plug):
        """One word when the phone is nearly empty."""
        if plug or pc > 20: self.warned = False
        elif 0 <= pc <= 15 and not self.warned: import agenda; self.warned = True; agenda.notify(f'Your phone has {pc}% left', 'Time to charge it', 'phone', low=True)
    def came(self, u):
        if not u.startswith('file://'): return
        import agenda; p = GLib.filename_from_uri(u)[0]; agenda.notify('From your phone', os.path.basename(p), 'phone', (('open', 'Open'), ('show', 'Show in folder')), lambda k: spawn('xdg-open', p if k == 'open' else os.path.dirname(p)), low=True)
    def refresh(self): self.seen = None; self.word = ''; self.typing = None; self.more = False; self.build([], True); self.read(); bg(self.poke); GLib.timeout_add(1500, lambda: self.get_visible() and (self.read() or True))
    def poke(self):
        """Ask the network again: a phone app that just woke up is found at once."""
        try: call(ROOT, N + '.daemon', 'forceOnNetworkChange')
        except GLib.Error: pass
    def read(self): here() and bg(lambda: phones(True, True), self.build)
    def build(self, l, first=False):
        self.l = l; now = (l, first, self.word, self.busy, here(), self.typing, self.more, I.linking, I.code, I.word, I.on, I.ready, I.pc, dict(I.song), sorted(I.can), [dict(n) for n in I.notes.values()], cfg.get('iphone'), cfg.get('iphone_pop', True))
        if now == self.seen: return
        self.seen = now; was = self.ent.get_text() if self.ent else ''; self.ent = None; b = self.body; [c.destroy() for c in b.get_children()]; mine = [x for x in l if x['paired']]; new = [x for x in l if not x['paired']]
        if not mine and cfg.get('iphone') and I.path: mine = [dict(id='', path='', name=I.name, near=False, paired=True, pc=None, plug=False, notes=[], has=[], apple=True, mp=None, bars=None)]
        if not here():
            t = box(True, 6, label('Link your phone', 'h'), label('Its notifications show up here, and files go both ways. This needs KDE Connect on the PC and on the phone.', 'dim', wrap=True)); g = btn(label('Installing…' if self.busy else 'Install KDE Connect', x=.5), self.install, 'pill'); g.set_sensitive(not self.busy); b.pack_start(cls(t, 'card'), False, False, 0); b.pack_start(g, False, False, 0)
        elif first and not mine: b.pack_start(cls(box(True, 0, label('Looking for your phone…', 'dim')), 'card'), False, False, 0)
        for x in mine: self.show_phone(b, x, I if x is next((y for y in mine if y['apple']), mine[0]) and cfg.get('iphone') else None)
        if here() and not first and not mine: b.pack_start(cls(box(True, 6, label('Link your phone', 'h'), *(label(t, 'dim', wrap=True) for t in ('1.  Install KDE Connect on the phone', '2.  Same Wi-Fi as this PC', '3.  Open it, they find each other'))), 'card'), False, False, 0)
        for x in new:
            r = box(False, 10, sym('phone', 18)); ask = x['asks'] or x['asked']; t = box(True, 1, label(x['name'], 'h', chars=1), label((f"Same code on both? {x['key']}" if x['key'] else 'Say yes on the phone') if ask else 'Not linked yet', 'dim', 'small', chars=1)); r.pack_start(t, True, True, 0)
            if x['asks']: r.pack_start(self.go('Accept', x, 'acceptPairing', 'main'), False, False, 0)
            r.pack_start(self.go('Cancel' if ask else 'Link', x, 'cancelPairing' if ask else 'requestPairing'), False, False, 0); b.pack_start(cls(r, 'card'), False, False, 0)
        if I.linking or not I.ready and (cfg.get('iphone') or not first and (not mine or any(x['apple'] for x in mine))): self.show_link(b, any(x['apple'] for x in mine))
        w = self.word or ('' if I.on and not I.ready else I.word)
        if w: b.pack_start(self.para(w), False, False, 0)
        if self.ent and was: self.ent.set_text(was)
        b.show_all(); self.resize(360, 1)
        if self.ent: self.ent.grab_focus(); self.ent.set_position(-1)
    def para(self, t): l = label(t, 'dim', 'small', ell=False); l.set_line_wrap(True); l.set_max_width_chars(44); return l
    def show_link(self, b, sure):
        """Bluetooth, for iPhones: the way to a first link, and back to one that is not there now."""
        name = I.objs.get(I.ada(), {}).get(iphone.ADA, {}).get('Alias') or 'this PC'
        c = cls(box(True, 8), 'card'); b.pack_start(c, False, False, 0)
        if I.code:
            c.pack_start(label('Same code on the iPhone?', 'h'), False, False, 0); k = label('', x=.5); k.set_markup(f'<span size="24000" weight="light" letter_spacing="2000">{I.code[:3]} {I.code[3:]}</span>'); c.pack_start(k, False, False, 0); r = box(False, 6); r.set_homogeneous(True)
            r.pack_start(btn(label('No', x=.5), lambda: I.answer(False), 'pill'), True, True, 0); r.pack_start(btn(label('Yes, link it', x=.5), lambda: I.answer(True), 'main'), True, True, 0); c.pack_start(r, False, False, 0)
        elif I.linking:
            c.pack_start(label('On the iPhone, in this order', 'h'), False, False, 0)
            for t in ('1.  Open Settings, then Bluetooth', f'2.  Tap “{name}” in the list', '3.  Compare the code, then Pair', '4.  Say yes to notifications', *(('Linked before and nothing happens? Tap the (i) next to it, Forget This Device, then tap it again.',) if cfg.get('iphone') else ())): c.pack_start(self.para(t), False, False, 0)
            c.pack_start(btn(label('Cancel', x=.5), I.link_end, 'pill'), False, False, 0)
        else:
            t, u, go = ('See its notifications' if sure else 'iPhone?', 'And its music. iPhones send them by Bluetooth, no app has to stay open.', 'Set up') if not cfg.get('iphone') else ('Bluetooth link', f'It sends no notifications yet. On the iPhone: Settings, Bluetooth, the (i) next to “{name}”, turn on Share System Notifications.', None) if I.on else ('Bluetooth link', f'Not connected. On the iPhone open Settings, Bluetooth and tap “{name}”.', 'Connect')
            r = box(False, 10); r.pack_start(box(True, 2, label(t, 'h'), self.para(u)), True, True, 0); c.pack_start(r, False, False, 0)
            if not go: return
            g = btn(label(go, 'small', ell=False), self.link, 'main'); g.set_valign(Gtk.Align.CENTER); r.pack_start(g, False, False, 0)
    def link(self): self.word = ''; I.link()
    def go(self, t, x, meth, *c):
        def f(): bg(lambda: self.ask(x['path'], D, meth), lambda _: self.read())
        w = btn(label(t, 'small', ell=False), f, *(c or ('pill',))); w.set_valign(Gtk.Align.CENTER); return w
    def ask(self, *a):
        try: call(*a); return True
        except GLib.Error as e: print('phone:', e.message, file=sys.stderr); return False
    def show_phone(self, b, x, i):
        on = i and i.on; pc = x['pc'] if x['pc'] is not None else i.pc if on else None; s = ('Charging' if x['plug'] else 'Connected') if x['near'] else 'Connected by Bluetooth' if on else 'Away'
        if x['bars'] and x['bars'][0] and x['bars'][1] >= 0: s += f"  ·  {x['bars'][0]} " + '▂▄▆█'[:max(1, min(4, x['bars'][1]))]
        r = box(False, 12, sym('phone', 30)); t = box(True, 2, label(x['name'], 'h', chars=1), label(s + (f'  ·  {pc}%' if pc is not None else ''), 'dim', 'small', chars=1)); t.set_valign(Gtk.Align.CENTER); r.pack_start(t, True, True, 0); m = btn(sym('view-more', 15), None, 'gone', tip='More'); m.set_valign(Gtk.Align.CENTER); m.connect('clicked', lambda w: self.menu(w, x, i)); r.pack_start(m, False, False, 0); c = cls(box(True, 9, r), 'card')
        if pc is not None: c.pack_start(cls(Gtk.ProgressBar(fraction=min(pc, 100)/100), 'fat', *(['low'] if pc <= 15 and not x['plug'] else [])), False, False, 0)
        b.pack_start(c, False, False, 0)
        if x['near']:
            todo = [('document-send', 'Send files', lambda: self.pick(x)), ('edit-paste', 'Send clipboard', lambda: self.do(x, '/clipboard', '.clipboard', 'sendClipboard', 'Clipboard sent')), ('document-edit', 'Send text', lambda: self.type(('text', x['id']))), ('audio-volume-high', 'Ring', lambda: self.do(x, '/findmyphone', '.findmyphone', 'ring', 'The phone rings'))]
            if 'sftp' in x['has']: todo.append(('folder', 'Its files', lambda: self.files(x)))
            if 'sms' in x['has']: todo.append(('mail-unread', 'Messages', lambda: (self.close_(), spawn('kdeconnect-sms', '--device', x['id']))))
            for k in range(0, len(todo), 4 if len(todo) == 4 else 3):
                g = box(False, 6); g.set_homogeneous(True)
                for ic, n, f in todo[k:k + (4 if len(todo) == 4 else 3)]: g.pack_start(btn(box(True, 5, sym(ic, 16), label(n.replace('Send ', '').capitalize() if len(todo) == 4 else n, 'small', x=.5)), f, 'mode', tip=n), True, True, 0)
                b.pack_start(g, False, False, 0)
            if self.typing == ('text', x['id']): b.pack_start(self.line('Text or a link for the phone', lambda t: self.text(x, t)), False, False, 0)
        elif on: b.pack_start(self.para('For files, open KDE Connect on the phone.'), False, False, 0)
        else: b.pack_start(self.para('iOS pauses KDE Connect when you leave it. Open it on the phone to send files.' if x['apple'] else 'Open KDE Connect on the phone, on the same Wi-Fi'), False, False, 0)
        m = dict(title=i.song.get('title'), by=i.song.get('by') or '', on=i.song.get('state')) if on and i.song.get('title') else x['mp']
        if m:
            do = i.play if on and i.song.get('title') else lambda a: bg(lambda: self.ask(x['path'] + '/mprisremote', D + '.mprisremote', 'sendAction', GLib.Variant('(s)', (a,))), lambda _: self.read())
            r = box(False, 4); r.pack_start(box(True, 1, label(m['title'], 'h', chars=1), label(m['by'], 'dim', 'small', chars=1)), True, True, 0)
            for ic, a, tip in (('media-skip-backward', 'Previous', 'Previous'), ('media-playback-' + ('pause' if m['on'] else 'start'), 'PlayPause', 'Pause' if m['on'] else 'Play'), ('media-skip-forward', 'Next', 'Next')): k = btn(sym(ic), lambda a=a: do(a), tip=tip); k.set_valign(Gtk.Align.CENTER); r.pack_start(k, False, False, 0)
            b.pack_start(cls(r, 'card'), False, False, 0)
        self.show_notes(b, x, i)
    def show_notes(self, b, x, i):
        l = [dict(n, bt=True) for n in reversed(i.notes.values()) if n['title'] or n['text']] if i and i.on else [dict(n, bt=False) for n in x['notes']]
        if not l:
            if i and i.on and i.ready: b.pack_start(cls(box(True, 0, label('No notifications on the phone', 'dim', 'small')), 'card'), False, False, 0)
            return
        v = cls(box(True, 9), 'card'); h = box(False, 8); h.pack_start(label('On the phone', 'dim', 'small'), True, True, 0); b.pack_start(v, False, False, 0); v.pack_start(h, False, False, 0); most = 12 if self.more else 4
        if len(l) > 4: h.pack_start(btn(label('Less' if self.more else f'All {len(l)}', 'small', ell=False), lambda: (setattr(self, 'more', not self.more), self.build(self.l)), 'bare'), False, False, 0)
        clear = [n for n in l if (n['no'] and not n['call'] if n['bt'] else n['can'])]
        if len(clear) > 1: h.pack_start(btn(label('Clear all', 'small', ell=False), lambda: [self.drop(x, n) for n in clear], 'bare', tip='Clears them on the phone too'), False, False, 0)
        for n in l[:most]:
            r = box(False, 8); t = label(' · '.join(t for t in (n['app'] if n['title'] else '', ' '.join(n['text'].split())) if t), 'dim', 'small', chars=1); t.set_tooltip_text(n['text'][:600] or None); r.pack_start(box(True, 1, label(n['title'] or n['app'], 'h', chars=1), t), True, True, 0); v.pack_start(r, False, False, 0)
            def put(w): w.set_valign(Gtk.Align.CENTER); r.pack_start(w, False, False, 0)
            if n['bt'] and n['yes']: put(btn(label(n.get('yesname') or 'Yes', 'small', ell=False), lambda n=n: I.act(n['id'], True), 'main'))
            if n['bt'] and n['call'] and n['no']: put(btn(label(n.get('noname') or 'No', 'small', ell=False), lambda n=n: I.act(n['id'], False), 'pill'))
            if n.get('reply'): put(btn(label('Reply', 'small', ell=False), lambda n=n: self.type(('reply', n['at'])), 'pill'))
            if n['no'] and not n['call'] if n['bt'] else n['can']: put(btn(sym('window-close', 13), lambda n=n: self.drop(x, n), 'gone', tip='Clear it on the phone too'))
            if not n['bt'] and self.typing == ('reply', n['at']): v.pack_start(self.line(f"Reply to {n['title']}", lambda t, n=n: bg(lambda: self.ask(n['at'], D + '.notifications.notification', 'sendReply', GLib.Variant('(s)', (t,))), lambda ok: self.tell('Reply sent' if ok else 'The reply was not sent'))), False, False, 0)
    def drop(self, x, n):
        if n['bt']: return I.act(n['id'], False)
        bg(lambda: self.ask(n['at'], D + '.notifications.notification', 'dismiss'), lambda _: self.read())
    def type(self, what): self.typing = None if self.typing == what else what; self.word = ''; self.build(self.l)
    def line(self, hint, send):
        def go(*_):
            t = e.get_text().strip()
            if t: self.typing = None; self.ent = None; send(t)
        e = self.ent = Gtk.Entry(placeholder_text=hint); e.connect('activate', go); f = cls(box(False, 6), 'field', 'slim'); f.pack_start(e, True, True, 0); f.pack_start(btn(sym('document-send', 14), go, 'gone', tip='Send'), False, False, 0); return f
    def text(self, x, t):
        web = t.split('://')[0].lower() in ('http', 'https') and ' ' not in t; bg(lambda: self.ask(x['path'] + '/share', D + '.share', 'shareUrl' if web else 'shareText', GLib.Variant('(s)', (t,))), lambda ok: self.tell('Sent' if ok else 'It was not sent'))
    def files(self, x):
        self.tell('Opening its files…')
        def go():
            try:
                if not call(x['path'] + '/sftp', D + '.sftp', 'mountAndWait', None, False, 25000)[0]: return None
                l = call(x['path'] + '/sftp', D + '.sftp', 'getDirectories')[0]; return next(iter(l), None) or call(x['path'] + '/sftp', D + '.sftp', 'mountPoint')[0]
            except GLib.Error as e: print('phone:', e.message, file=sys.stderr)
        bg(go, lambda p: (self.close_(), spawn('xdg-open', p)) if p else self.tell('The phone did not open its files. Allow it in the KDE Connect app, under plug-ins.'))
    def menu(self, w, x, i):
        m = self.m = Gtk.Menu()
        def tick(n, on, f): k = Gtk.CheckMenuItem(label=n); k.set_active(on); k.connect('toggled', lambda k: f(k.get_active())); m.append(k)
        def item(n, f): k = Gtk.MenuItem(label=n); k.connect('activate', lambda _: f()); m.append(k)
        if x['id'] and x['near']: item('Send the last screenshot', lambda: self.last(x)); item('Say hello on the phone', lambda: self.do(x, '/ping', '.ping', 'sendPing', 'Look at the phone'))
        if x['id']: tick('The phone may control this PC', bool(any(k.startswith('gb-') for k in runs(x['id']) or ())), lambda on: self.allow(x, on))
        if i: tick('Pop up its notifications', cfg.get('iphone_pop', True), lambda on: (cfg.__setitem__('iphone_pop', on), save_cfg())); item('Remove the Bluetooth link', i.forget)
        if x['id']: item('Unlink KDE Connect', lambda: bg(lambda: self.ask(x['path'], D, 'unpair'), lambda _: self.read()))
        m.show_all(); m.popup_at_widget(w, 8, 2, None)
    def allow(self, x, on):
        def go(): return let(x['id'], on) and (not x['near'] or self.ask(x['path'], D, 'reloadPlugins'))
        bg(go, lambda ok: self.tell(('On the phone: KDE Connect, this PC, Run command. Remote input there is a touchpad and keyboard.' if on else 'The phone cannot run anything here now') if ok else 'That did not work'))
    def last(self, x):
        d = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_PICTURES) or os.path.expanduser('~'); f = [p for e in ('png', 'jpg') for p in glob.glob(f'{glob.escape(d)}/**/*creenshot*.{e}', recursive=True)]
        if f: self.send(x, [GLib.filename_to_uri(max(f, key=os.path.getmtime), None)])
        else: self.tell('No screenshot found in Pictures')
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
