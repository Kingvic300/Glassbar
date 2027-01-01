"""Looks after memory and battery: which apps are heavy, a word before the PC gets slow, saver mode in time, charging that stops at 80 %. Loaded by glassbar.py."""
import datetime, os, re, signal, time
from gi.repository import Gtk, GdkX11, Gio, GLib, Wnck
from __main__ import Card, cfg, save_cfg, cls, label, box, sym, btn, pad, app_img, bg, spawn, profile, trim
import agenda, desk
def switch(on, f):
    s = Gtk.Switch(active=on); s.quiet = False; s.connect('notify::active', lambda *_: s.quiet or f(s.get_active())); s.set_valign(Gtk.Align.CENTER)
    def put(v): s.quiet = True; s.set_active(v); s.quiet = False
    s.put = put; return s

# parts of the desktop itself. They are not listed, closing them would end the session
OURS = {'systemd', '(sd-pam)', 'dbus-daemon', 'dbus-broker', 'dbus-broker-lau', 'dbus-launch', 'Xorg', 'Xwayland', 'sddm', 'sddm-helper', 'lightdm', 'xfwm4', 'marco', 'openbox', 'picom', 'xfdesktop', 'xfsettingsd', 'xfconfd', 'pipewire', 'pipewire-pulse', 'wireplumber', 'pulseaudio', 'xcape', 'ssh-agent', 'gpg-agent',
    'polkitd', 'at-spi-bus-laun', 'at-spi2-registr', 'gnome-keyring-d', 'wrapper-2.0', 'startplasma-x11', 'sh-session', 'Xsession', 'pactl', 'busctl', 'ibus-daemon', 'fcitx5', 'kdeconnectd', 'nm-applet', 'blueman-applet', 'blueman-tray', 'light-locker', 'obexd', 'login', 'bwrap'}
def ours(n): return n in OURS or n.startswith(('xfce4-', 'cinnamon', 'csd-', 'gsd-', 'gnome-session', 'gnome-shell', 'budgie-', 'mate-settings', 'mate-session', 'mate-panel', 'mate-screensaver', 'mate-power', 'lxqt-', 'plasma', 'kwin', 'kded', 'ksmserver', 'kglobalaccel', 'baloo', 'kactivity', 'kwalletd', 'nemo-desktop', 'gvfs', 'xdg-', 'polkit-', 'evolution-', 'dconf', 'tumbler', 'goa-', 'glycin'))
def size(b): return f'{b/2**30:.1f} GB' if b >= 2**30 else f'{b/2**20:.0f} MB'
def named(p, comm):
    """What a person would call it. An interpreter is named after its script."""
    try:
        with open(f'/proc/{p}/cmdline', 'rb') as f: a = [x.decode('utf8', 'replace') for x in f.read().split(b'\0') if x]
    except OSError: return comm
    exe = os.path.basename(a[0].split(' ')[0]) if a else comm
    if re.fullmatch(r'(python|node|java|perl|ruby|bash|sh|dash|zsh|env|electron)[\d.]*', exe): s = next((x for x in a[1:] if x[0] != '-' and '=' not in x), ''); return os.path.basename(s).rsplit('.', 1)[0][:40] or exe
    return exe[:40] or comm
def memory():
    """total, free for use, swap in use, in bytes"""
    m = {}
    with open('/proc/meminfo') as f:
        for l in f: k, v = l.split(':'); m[k] = int(v.split()[0])*1024
    return m['MemTotal'], m['MemAvailable'], m.get('SwapTotal', 0) - m.get('SwapFree', 0)

def heavy(wins):
    """[(bytes, key of the app or None, name, pids)], the biggest first. wins: {pid: key of its app}. What a process alone holds, shared pieces are not counted twice."""
    me = os.getuid(); ps = {}; page = os.sysconf('SC_PAGE_SIZE'); own = os.getpid(); kids = set()
    for d in os.listdir('/proc'):
        if not d.isdigit(): continue
        try:
            if os.stat('/proc/' + d).st_uid != me: continue
            with open(f'/proc/{d}/stat') as f: s = f.read()
            with open(f'/proc/{d}/statm') as f: m = f.read().split()
        except (OSError, ValueError): continue
        a, b = s.index('('), s.rindex(')'); ps[int(d)] = (int(s[b + 2:].split()[1]), s[a + 1:b], max(0, int(m[1]) - int(m[2]))*page)
    out = {}
    for p in ps:
        line = [p]   # up to the one that was started by the desktop
        while line[-1] in ps and line[-1] not in wins and ps[line[-1]][0] in ps and not ours(ps[ps[line[-1]][0]][1]) and ps[line[-1]][0] != own: line.append(ps[line[-1]][0])
        r = line[-1]
        if own in line or (r not in wins and ours(ps[r][1])): continue
        k = ('app', wins[r]) if r in wins else ('bg', r); o = out.setdefault(k, [0, [], r]); o[0] += ps[p][2]; o[1].append(p); o[2] = r
    return [(n, k[1] if k[0] == 'app' else None, named(r, ps[r][1]) if n > 25 << 20 else '', l) for k, (n, l, r) in sorted(out.items(), key=lambda x: -x[1][0])]

class Memory(Card):
    """The heaviest apps, each with a button to close it."""
    def __init__(self, shell):
        super().__init__(shell); self.sure = {}; self.asked = {}; self.big, self.of, self.swap = label('', 'clock'), label('', 'dim', 'small', x=1, ell=False), label('', 'dim', 'small', x=1, ell=False); self.bar = cls(Gtk.ProgressBar(), 'fat')
        side = box(True, 1, self.of, self.swap); side.set_valign(Gtk.Align.CENTER); top = box(False, 8); top.pack_start(self.big, True, True, 0); top.pack_start(side, False, False, 0)
        self.list = box(True, 9); b = pad(box(True, 8, cls(box(True, 8, top, self.bar), 'card'), cls(self.list, 'card')), 10, 10, 10, 10); r = box(False, 8); r.set_homogeneous(True); r.pack_start(btn(label('Heat and CPU', x=.5), lambda: shell.toggle_from(shell.heat), 'pill'), True, True, 0); r.pack_start(btn(label('Task manager', x=.5), lambda: (self.close_(), spawn(*desk.TASKS)), 'pill'), True, True, 0); b.pack_start(r, False, False, 0); self.add(b)
    def wins(self):
        out = {}
        for w in self.shell.scr.get_windows():
            if w.get_window_type() == Wnck.WindowType.NORMAL and w.get_pid() and w.get_pid() != os.getpid(): out.setdefault(w.get_pid(), self.shell.apps.for_window(w))
        return out
    def refresh(self): self.sure = {}; self.asked = {}; self.read(); GLib.timeout_add_seconds(3, lambda: self.get_visible() and (self.read() or True))
    def read(self): w = self.wins(); bg(lambda: (memory(), heavy(w)), self.show_it)
    def show_it(self, r):
        (total, free, swap), l = r; used = total - free; self.big.set_text(f'{round(100*used/total)}%'); self.of.set_text(f'{size(used)} of {size(total)}'); self.swap.set_text(f'{size(swap)} on disk' if swap > 50 << 20 else 'In use'); self.bar.set_fraction(used/total); c = self.bar.get_style_context(); (c.add_class if free < total*.1 else c.remove_class)('low')
        for c in self.list.get_children(): c.destroy()
        l = [x for x in l if x[0] > 30 << 20][:7]; most = l[0][0] if l else 1
        for n, key, name, pids in l:
            A = self.shell.apps; low = name.lower(); a = A.by_id.get(key or low) or A.by_id.get(A.by_class.get(low)); row = box(False, 10, app_img(a.get_icon(), 24) if a else sym('system-run', 18)); t = label(a.get_display_name() if a else name, chars=1); p = cls(Gtk.ProgressBar(fraction=n/most), 'thin'); m = box(True, 3, t, p) if key else box(True, 1, t, label('In the background', 'dim', 'small')); m.set_valign(Gtk.Align.CENTER)
            row.pack_start(m, True, True, 0); s = label(size(n), 'dim', 'small', x=1, ell=False); s.set_size_request(52, -1); row.pack_start(s, False, False, 0); id = key or pids[0]; late = id in self.asked and time.time() - self.asked[id] > 4
            x = btn(label('Force' if late else 'Closing' if id in self.asked else 'Sure?' if id in self.sure else 'Close', 'small', ell=False), None, 'pill', 'wipe', tip='It did not close by itself. What is not saved is lost.' if late else None); x.set_valign(Gtk.Align.CENTER); x.connect('clicked', lambda _, id=id, key=key, pids=pids, late=late: self.end(id, key, pids, late)); row.pack_start(x, False, False, 0); self.list.pack_start(row, False, False, 0)
        if not l: self.list.pack_start(label('Nothing heavy is open', 'dim'), False, False, 0)
        self.list.show_all(); self.resize(360, 1)
    def end(self, id, key, pids, late):
        """An app is asked to close and may still ask about unsaved work. Only a second press forces it."""
        if key and not late:
            t = GdkX11.x11_get_server_time(self.get_window()); mine = [w for w in self.shell.scr.get_windows() if w.get_window_type() == Wnck.WindowType.NORMAL and self.shell.apps.for_window(w) == key]; self.asked.setdefault(id, time.time()); [w.close(t) for w in mine]
        elif not key and id not in self.sure: self.sure[id] = time.time()
        else:
            for p in [x for x in pids if x != os.getpid()]:
                try: os.stat(f'/proc/{p}').st_uid == os.getuid() and os.kill(p, signal.SIGTERM)
                except OSError: pass
            self.asked[id] = time.time()
        GLib.timeout_add(700, lambda: self.get_visible() and self.read() and False)

UP = ('org.freedesktop.UPower', '/org/freedesktop/UPower/devices/DisplayDevice')
class Care:
    def __init__(self, shell): self.shell = shell; self.level = 0; self.last = 0; self.dev = None; GLib.timeout_add_seconds(15, self.look); GLib.timeout_add_seconds(240, lambda: self.fresh() and False); GLib.timeout_add_seconds(3600, self.fresh)
    # ---- a newer glassbar
    def fresh(self):
        if cfg['fresh'] and time.time() - cfg['looked'] > 86400:
            import update
            def seen(v):
                if v is None: return   # no internet, asks again in an hour
                cfg['looked'] = time.time(); save_cfg()
                if v > update.here(): self.shell.newer = v; self.shell.agenda.once(f'update|{v}', datetime.datetime.now()) and agenda.notify('A new glassbar is ready', f'Version {v}. One click puts it in.', 'system-software-update', (('go', 'Look'),), lambda _: self.shell.open_settings('about'), low=True)
            bg(update.there, seen)
        return True
    # ---- memory
    def look(self):
        if cfg['mem_warn']:
            total, free, _ = memory()
            if free < max(total*.07, 600 << 20) and time.time() - self.last > 900: self.last = time.time(); w = self.shell.mem.wins(); bg(lambda: heavy(w), self.tell)
        return True
    def tell(self, l):
        trim(); a = l and (self.shell.apps.by_id.get(l[0][1]) if l[0][1] else None); who = a.get_display_name() if a else l[0][2] if l else ''
        agenda.notify('Memory is almost full', f'{who} uses {size(l[0][0])}. Close something before the PC gets slow.' if l else 'Close something before the PC gets slow.', 'dialog-warning', (('show', 'Show apps'),), lambda r: self.shell.mem.get_visible() or self.shell.mem.toggle())
    # ---- battery
    def power(self, pc, st):
        """Told by the strip whenever it reads the battery."""
        if st in ('Unknown', ''): return
        if st != 'Discharging':
            self.level = 0
            if cfg['saver_from']: m, cfg['saver_from'] = cfg['saver_from'], None; save_cfg(); bg(lambda: self.mode(m))   # the cable is in: back to how it was
            return
        n = 2 if pc <= 10 else 1 if pc <= 20 else 0
        if not cfg['care'] or n <= self.level: return
        self.level = n
        def saver():
            was = profile()
            if was not in ('', 'power-saver') and self.mode('power-saver'): return was
        def told(was):
            if was: cfg['saver_from'] = was; save_cfg()
            agenda.notify(f'Battery at {pc}%', ('Plug in soon.' if n == 1 else 'Plug in now, or save your work.') + (' Saver mode is on until then.' if was or cfg['saver_from'] else ''), 'battery-caution' if n == 1 else 'battery-empty', low=n == 1)
        bg(saver, told)
    def mode(self, m):
        for n in ('org.freedesktop.UPower.PowerProfiles', 'net.hadess.PowerProfiles'):
            try: self.sys(n, '/' + n.replace('.', '/'), 'org.freedesktop.DBus.Properties', 'Set', GLib.Variant('(ssv)', (n, 'ActiveProfile', GLib.Variant('s', m)))); return True
            except GLib.Error: pass
        return False
    def sys(self, *a, wait=4000): return Gio.bus_get_sync(Gio.BusType.SYSTEM).call_sync(*a, None, Gio.DBusCallFlags.ALLOW_INTERACTIVE_AUTHORIZATION, wait, None).unpack()
    def limit(self):
        """None: this laptop cannot do it. Else (on, stops at)."""
        try:
            for d in self.sys(UP[0], '/org/freedesktop/UPower', UP[0], 'EnumerateDevices', None)[0]:
                p = self.sys(UP[0], d, 'org.freedesktop.DBus.Properties', 'GetAll', GLib.Variant('(s)', (UP[0] + '.Device',)))[0]
                if p.get('PowerSupply') and p.get('ChargeThresholdSupported'): self.dev = d; return bool(p.get('ChargeThresholdEnabled')), p.get('ChargeEndThreshold') or 80
        except GLib.Error: pass
        return None
    def set_limit(self, on):
        try: self.sys(UP[0], self.dev, UP[0] + '.Device', 'EnableChargeThreshold', GLib.Variant('(b)', (on,)), wait=60000); return self.limit()
        except GLib.Error as e: print('charge limit:', e.message); return self.limit()

def limit_row(shell):
    """For the battery card. Hidden where the laptop cannot do it."""
    t = label('', 'h', chars=1); d = label('The battery lasts more years', 'dim', 'small', chars=1); sw = switch(False, lambda on: bg(lambda: shell.care.set_limit(on), put)); r = cls(box(False, 8), 'card'); m = box(True, 1, t, d); r.pack_start(m, True, True, 0); r.pack_start(sw, False, False, 0); r.set_no_show_all(True)
    def put(l):
        if l: t.set_text(f'Stop charging at {l[1]}%'); sw.put(l[0]); m.show_all(); sw.show_all()
        r.set_visible(bool(l)); shell.power.resize(360, 1)
    r.read = lambda: bg(shell.care.limit, put); return r
