"""Typing for you: text shortcuts like ;mail, and speaking instead of typing (hold Super+H). All on this PC. Loaded by glassbar.py."""
import ctypes, datetime as dt, hashlib, json, os, re, shutil, signal, subprocess, sys, time, urllib.request
import cairo
from gi.repository import Gtk, Gdk, GdkX11, GLib
from __main__ import Popup, Glass, Scene, Bar, cfg, cls, label, box, sym, btn, pad, bg, screen_size, HERE
import agenda

def install(apt, dnf=None, pacman=None, zypper=None):
    """Packages with the PC's own package manager. The password prompt is the system's. None when it worked, else a sentence."""
    for tool, names, cmd in (('apt-get', apt, 'apt-get update; apt-get install -y --no-install-recommends "$@"'), ('dnf', dnf, 'dnf install -y "$@"'), ('pacman', pacman, 'pacman -S --noconfirm "$@"'), ('zypper', zypper, 'zypper -n install "$@"')):
        if shutil.which(tool):
            if not names: break
            r = subprocess.run(['pkexec', 'sh', '-c', cmd, 'sh', *names], capture_output=True, text=True); return None if r.returncode == 0 else 'Not installed, the password was not given.' if r.returncode in (126, 127) else (r.stderr.strip().splitlines() or ['It did not work.'])[-1][:180]
    return f'Install the package "{apt[0]}" first.'

class Hands:
    """Puts text into the window in front."""
    def __init__(self, shell): self.shell = shell
    def put(self, text, wipe=0, done=None):
        """wipe: that many characters before the cursor go first."""
        plain = text.isascii() and text.isprintable() and len(text) <= 160; C = self.shell.clips; board = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD); first = Gtk.Clipboard.get(Gdk.SELECTION_PRIMARY); was = None if plain else (board.wait_for_text(), first.wait_for_text())
        if not plain:     # other letters and long texts are pasted, typing them one by one is slow. What was copied before comes back after
            for b in (board, first): C.own = time.monotonic(); b.set_text(text, -1)
        def go():
            gone = ['key', '--clearmodifiers', '--delay', '1', '--repeat', str(wipe), 'BackSpace'] if wipe else []     # one command, done before the next key of a fast typist
            subprocess.run(['xdotool', *gone, *(['type', '--clearmodifiers', '--delay', '1', '--', text] if plain else ['key', '--clearmodifiers', 'shift+Insert'])], timeout=30)
        def back():
            for b, t in zip((board, first), was): C.own = time.monotonic(); b.set_text(t, -1) if t else b.clear()
            return False
        bg(go, lambda _: (plain or GLib.timeout_add(900, back), done and done()))

# ---------- text shortcuts ----------
def filled(t):
    n = dt.datetime.now(); return t.replace('{date}', n.strftime('%-d %B %Y')).replace('{time}', agenda.clock(n))
class Snips(Popup):
    """;name, and the text appears. The list, and the program that listens for the names while there are any."""
    def __init__(self, shell):
        super().__init__(shell); self.shell = shell; self.all = {k: v for k, v in agenda.load('snippets.json', {}).items() if isinstance(v, str) and re.fullmatch(r'\w{1,20}', k)}; self.ear = None; self.at = 0
        self.msg = label('', 'dim', 'small'); self.list = box(True, 6); sc = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, propagate_natural_height=True); sc.set_max_content_height(340); sc.add(self.list)
        self.name = Gtk.Entry(placeholder_text='mail', max_length=20, width_chars=8); self.text = Gtk.Entry(placeholder_text='The text that appears. {date} and {time} work too.'); f1, f2 = (cls(box(False, 2), 'field', 'slim') for _ in (0, 1)); f1.pack_start(label(';', 'h', ell=False), False, False, 0); f1.pack_start(self.name, True, True, 0); f2.pack_start(self.text, True, True, 0); p = btn(sym('list-add', 14), self.add_it, 'plus', tip='Add'); p.set_valign(Gtk.Align.CENTER); f2.pack_start(p, False, False, 0)
        self.name.connect('activate', lambda _: self.text.grab_focus()); self.text.connect('activate', lambda _: self.add_it()); r = box(False, 8); r.pack_start(f1, False, False, 0); r.pack_start(f2, True, True, 0); b = pad(box(True, 13, box(True, 1, label('Text shortcuts', 'title'), self.msg), sc, r), 18, 20, 18, 20); b.set_size_request(520, -1); self.add(b); GLib.timeout_add_seconds(4, lambda: self.listen() and False)
    def place(self, X, Y, W, H, w, h): return X + (W - w)//2, Y + (H - h)//3
    def say(self, t=''): self.msg.set_text(t or ('Type ; and the name, in any app' if self.all else 'Add the first one, like ;mail for your email address'))
    def refresh(self, say=''):
        self.say(say)
        for c in self.list.get_children(): c.destroy()
        for k, v in sorted(self.all.items()):
            r = cls(box(False, 10), 'bar'); l = cls(label(';' + k, 'h', ell=False), 'good'); l.set_width_chars(9); r.pack_start(l, False, False, 0); r.pack_start(label(v.replace('\n', ' '), chars=1), True, True, 0)
            for ic, tip, f in (('document-edit', 'Change', lambda k=k, v=v: (self.name.set_text(k), self.text.set_text(v), self.text.grab_focus())), ('window-close', 'Remove', lambda k=k: self.drop(k))): x = btn(sym(ic, 13), f, 'gone', tip=tip); x.set_valign(Gtk.Align.CENTER); r.pack_start(x, False, False, 0)
            self.list.pack_start(r, False, False, 0)
        self.list.show_all()
    def after_show(self): self.name.grab_focus()
    def add_it(self):
        k, v = self.name.get_text().strip().lstrip(';').lower(), self.text.get_text().strip()
        if not re.fullmatch(r'\w{1,20}', k): self.say('The name needs letters or numbers only, like mail'); return self.name.grab_focus()
        if not v: return self.text.grab_focus()
        self.all[k] = v; self.name.set_text(''); self.text.set_text(''); self.keep(f'Saved. Type ;{k} anywhere.'); self.name.grab_focus()
    def drop(self, k): self.all.pop(k, None); GLib.idle_add(lambda: self.keep() and False)
    def keep(self, say=''): agenda.store('snippets.json', self.all); os.chmod(f'{agenda.CONF}/snippets.json', 0o600); self.refresh(say); self.resize(1, 1); self.listen()
    # ---- hearing the names
    def listen(self):
        self.hush()
        if not self.all: return
        try: p = self.ear = subprocess.Popen([sys.executable, HERE + '/keywatch.py', *self.all], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        except OSError as e: return print('text shortcuts:', e, file=sys.stderr)
        def heard(ch, _):
            l = ch.readline()
            if not l: ch.close(); return False
            k, n, after = json.loads(l)
            if k in self.all and p is self.ear and time.monotonic() > self.at: self.at = time.monotonic() + .5; self.shell.hands.put(filled(self.all[k]) + after, n)
            return True
        GLib.io_add_watch(p.stdout, GLib.PRIORITY_DEFAULT, GLib.IOCondition.IN | GLib.IOCondition.HUP, heard)
    def hush(self):
        p, self.ear = self.ear, None
        if p: p.stdin.close(); bg(p.wait)

# ---------- voice ----------
MODEL = 'ggml-base.en-q5_1.bin'; URL = 'https://huggingface.co/ggerganov/whisper.cpp/resolve/main/' + MODEL; SIZE = 59721011; SUM = '4baf70dd0d7c4247ba2b81fafd9c01005ac77c2f9ef064e00dcf195d0e2fdd2f'
HOLD = os.path.join(GLib.get_user_data_dir(), 'glassbar-voice')
class Pill(Glass):
    """A small sign low in the middle: listening, writing."""
    radius = 18
    def __init__(self):
        super().__init__(Gdk.WindowTypeHint.NOTIFICATION); self.set_accept_focus(False); self.img = sym('audio-input-microphone', 18); self.t = label('', 'h', ell=False); self.add(pad(box(False, 12, self.img, self.t), 12, 18, 12, 16)); self.get_child().show_all(); self.connect('realize', lambda *_: self.input_shape_combine_region(cairo.Region())); self.connect('size-allocate', lambda _, a: self.spot(a))
    def spot(self, a): X, Y, W, H = screen_size(); self.move(X + (W - a.width)//2, Y + H - a.height - 22 - Bar.H)
    def say(self, t):
        if not t: return self.hide()
        self.t.set_text(t); self.resize(1, 1)
        if not self.get_visible(): X, Y, W, H = screen_size(); self.back = Scene.grab(X + W//2 - 250, Y + H - 190, 500, 120); self.show(); self.spot(self.get_allocation())
class Voice:
    """Records while the keys are held, turns it into text on this PC, types it. The recording is deleted right after."""
    def __init__(self, shell):
        self.shell = shell; self.rec = None; self.busy = False; self.pill = None; self.file = os.path.join(GLib.get_user_runtime_dir(), 'glassbar-voice.wav')
        try: x = self.x = ctypes.CDLL('libX11.so.6'); x.XOpenDisplay.restype = ctypes.c_void_p; x.XQueryKeymap.argtypes = [ctypes.c_void_p, ctypes.c_char*32]; self.d = x.XOpenDisplay(None)
        except (OSError, AttributeError): self.d = None
        self.still = os.path.join(GLib.get_user_runtime_dir(), 'glassbar-voice.key'); self.repeat()
    def tool(self): return shutil.which('whisper-cli')
    def model(self): p = f'{HOLD}/{MODEL}'; return p if os.path.exists(p) and os.path.getsize(p) == SIZE else None
    def down(self):
        """Is any key held?"""
        if not self.d: return False
        return any(self.keys())
    def keys(self): b = (ctypes.c_char*32)(); self.x.XQueryKeymap(self.d, b); return b.raw
    def repeat(self, off=False):
        """A key that is held calls its shortcut 25 times a second. That one key stays quiet while we listen."""
        if off and self.d:
            k = [str(i) for i in range(8, 256) if self.keys()[i//8] >> i % 8 & 1 and i not in (37, 50, 62, 64, 66, 105, 108, 133, 134)][:3]
            if k: open(self.still, 'w').write(' '.join(k)); [subprocess.run(['xset', '-r', i]) for i in k]
        elif not off and os.path.exists(self.still): [i.isdigit() and subprocess.run(['xset', 'r', i]) for i in open(self.still).read().split()]; os.remove(self.still)
    def sign(self, t):
        if not self.pill: self.pill = Pill(); self.shell.add_window(self.pill)
        self.pill.say(t)
    def toggle(self):
        if self.rec: return None if self.held else self.stop()
        if self.busy: return
        if not (self.tool() and self.model()): return self.offer()
        cmd = ['pw-record', '--rate', '16000', '--channels', '1', self.file] if shutil.which('pw-record') else ['parecord', '--rate=16000', '--channels=1', '--file-format=wav', self.file]
        try: os.path.exists(self.file) and os.remove(self.file); old = os.umask(0o077); self.rec = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); os.umask(old)
        except OSError as e: self.rec = None; return agenda.notify('Could not record', str(e), 'dialog-warning', low=True)
        self.t0 = time.monotonic(); self.held = True; self.repeat(True); self.sign('Listening…'); GLib.timeout_add(60, self.watch)
    def watch(self):
        if not self.rec: return False
        s = time.monotonic() - self.t0
        if self.held and not self.down():
            if s > .6: self.stop(); return False
            self.held = False; self.repeat(); self.sign('Listening…  Super+H again to end')     # only tapped: goes on until the next tap
        if s > 120: self.stop(); return False
        return True
    def stop(self):
        p, self.rec = self.rec, None; self.busy = True; self.repeat(); self.sign('Writing…')
        def work():
            time.sleep(.25); p.send_signal(signal.SIGINT)     # the end of the last word
            try: p.wait(5)
            except subprocess.TimeoutExpired: p.kill()
            try: return said(self.tool(), self.model(), self.file)
            finally: os.path.exists(self.file) and os.remove(self.file)
        def done(t):
            self.busy = False
            if t: self.sign(None); self.shell.hands.put(t + ' ')
            else: self.sign('Heard nothing. Is the microphone on?'); GLib.timeout_add(2500, lambda: self.rec or self.busy or self.sign(None))
        bg(work, done)
    # ---- the first time
    def offer(self): agenda.notify('Speak instead of typing', f'Needs {"" if self.tool() else "the package whisper.cpp and "}a speech model of 60 MB, once. After that it works without internet. English only.', 'audio-input-microphone', (('go', 'Set it up'),), lambda _: self.setup(), low=True)
    def setup(self):
        if self.busy: return
        self.busy = True; got = [0]
        def show(): self.sign(f'Getting the speech model  {round(100*got[0]/SIZE)}%' if got[0] else 'Installing…'); return self.busy
        def work():
            if not self.tool():
                e = install(('whisper.cpp',), None, None, None)
                if e: return e
                if not self.tool(): return 'The program whisper-cli is still missing.'
            return None if self.model() else fetch(got)
        def done(e): self.busy = False; self.sign(None); agenda.notify('Voice typing is ready' if not e else 'Voice typing is not ready', e or 'Hold Super+H, speak, let go.', 'audio-input-microphone', low=True)
        show(); GLib.timeout_add(500, show); bg(work, done)
def fetch(got):
    """The model, going on where a broken download stopped. Only a file with the right checksum is used."""
    os.makedirs(HOLD, exist_ok=True); part = f'{HOLD}/{MODEL}.part'; why = ''
    for n in range(12):
        have = os.path.getsize(part) if os.path.exists(part) else 0
        if have < SIZE:
            try:
                with urllib.request.urlopen(urllib.request.Request(URL, headers={'Range': f'bytes={have}-'} if have else {}), timeout=20) as r, open(part, 'ab' if r.status == 206 else 'wb') as f:
                    got[0] = f.tell()
                    while b := r.read(1 << 16): f.write(b); got[0] += len(b)
            except OSError as e: why = str(e); time.sleep(min(20, 2*n + 1)); continue
        if os.path.getsize(part) < SIZE: continue
        h = hashlib.sha256()
        with open(part, 'rb') as f:
            while b := f.read(1 << 20): h.update(b)
        if h.hexdigest() == SUM: os.replace(part, f'{HOLD}/{MODEL}'); return None
        os.remove(part); why = 'The file arrived damaged'
    return f'The download did not finish. {why}. Try again, it goes on where it stopped.'
def said(tool, model, wav):
    """What was spoken. Two cores at low priority, so the PC stays usable."""
    try: long = (os.path.getsize(wav) - 44)/32000
    except OSError: return ''
    if long < .3: return ''
    ear = ['-ac', str(int(long*50) + 160)] if long < 25 else []     # looks only at the part that has sound, three times as fast
    try: r = subprocess.run(['nice', '-n', '5', tool, '-m', model, '-f', wav, '-l', 'en', '-nt', '-np', *ear, '-t', str(max(1, min(4, (os.cpu_count() or 2)//2)))], capture_output=True, text=True, timeout=180)
    except (OSError, subprocess.TimeoutExpired): return ''
    return ' '.join(re.sub(r'\[[^\]]*\]|\([^)]*\)|\*[^*]*\*', ' ', r.stdout).split())
