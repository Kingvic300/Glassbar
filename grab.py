"""The shortcuts on desktops other than XFCE and Cinnamon: glassbar listens for its keys itself, the same way everywhere on X11. others.py makes the desktop let go of them first. A key that somebody else still holds stays theirs."""
import collections, ctypes as C, os, subprocess, threading, time
from gi.repository import Gdk, GLib, GdkX11
HERE = os.path.dirname(os.path.realpath(__file__))
MODS = {'shift': 1, 'primary': 4, 'control': 4, 'alt': 8, 'super': 64}; LOCKS = 0, 2, 16, 18   # Caps and Num Lock may be on
def wanted():
    """[(mask, keysym name, action)], from the one list in keys.sh"""
    out = []
    for l in subprocess.run(['bash', HERE + '/keys.sh', '--list'], capture_output=True, text=True).stdout.splitlines():
        a, act = l.split(); *m, k = a.replace('<', '').split('>')
        if k != 'ISO_Left_Tab': out.append((sum(MODS[x.lower()] for x in m), k, act))   # the same key as Shift+Tab
    return out

class Cookie(C.Structure): _fields_ = [('n', C.c_uint)]
class Keys:
    def __init__(self, shell):
        self.shell = shell; self.x = x = C.CDLL('libxcb.so.1'); P = C.c_void_p; self.free = C.CDLL(None).free; self.free.argtypes = [P]
        x.xcb_connect.restype = x.xcb_wait_for_event.restype = x.xcb_poll_for_event.restype = x.xcb_request_check.restype = x.xcb_query_keymap_reply.restype = P
        x.xcb_grab_key_checked.restype = x.xcb_query_keymap.restype = Cookie; x.xcb_grab_key_checked.argtypes = [P, C.c_ubyte, C.c_uint, C.c_ushort, C.c_ubyte, C.c_ubyte, C.c_ubyte]; x.xcb_request_check.argtypes = [P, Cookie]
        x.xcb_ungrab_key.argtypes = [P, C.c_ubyte, C.c_uint, C.c_ushort]; x.xcb_ungrab_keyboard.argtypes = [P, C.c_uint]; x.xcb_query_keymap.argtypes = [P]; x.xcb_query_keymap_reply.argtypes = [P, Cookie, P]
        for f in ('wait_for_event', 'poll_for_event', 'flush', 'connection_has_error'): getattr(x, 'xcb_' + f).argtypes = [P]
        self.c = x.xcb_connect(None, None); self.ask = x.xcb_connect(None, None)   # a second line for questions, the first one only waits
        self.root = Gdk.get_default_root_window().get_xid(); self.want = wanted(); self.map = {}; self.wait = 0; self.take()
        Gdk.Keymap.get_default().connect('keys-changed', self.later); threading.Thread(target=self.listen, daemon=True).start()
        [GLib.timeout_add_seconds(s, lambda: self.take() and False) for s in (5, 20)]   # at login the desktop may let go later than we start
    def later(self, *_):
        if self.wait: GLib.source_remove(self.wait)
        def now(): self.wait = 0; self.x.xcb_ungrab_key(self.c, 0, self.root, 0x8000); self.map = {}; self.take(); return False
        self.wait = GLib.timeout_add(500, now)   # another keyboard layout: the keys sit elsewhere
    def take(self):
        km = Gdk.Keymap.get_default(); missed = []
        for m, k, act in self.want:
            ok, l = km.get_entries_for_keyval(Gdk.keyval_from_name(k)); codes = {e.keycode for e in l if e.level == 0} if ok else ()
            for code in codes:
                if (code, m) in self.map: continue
                bad = 0
                for lock in LOCKS:
                    e = self.x.xcb_request_check(self.c, self.x.xcb_grab_key_checked(self.c, 0, self.root, m | lock, code, 1, 1))
                    if e: bad += 1; self.free(e)
                if bad: missed.append(act)
                else: self.map[code, m] = act
        self.missed = missed; return missed
    def down(self, code):
        r = self.x.xcb_query_keymap_reply(self.ask, self.x.xcb_query_keymap(self.ask), None)
        if not r: return False
        b = C.string_at(r + 8, 32); self.free(r); return bool(b[code >> 3] >> (code & 7) & 1)
    def listen(self):
        x = self.x; todo = collections.deque()
        def read(f):
            e = f(self.c)
            if not e: return None
            b = C.string_at(e, 32); self.free(e); return b
        while True:
            b = todo.popleft() if todo else read(x.xcb_wait_for_event)
            if b is None:
                if x.xcb_connection_has_error(self.c): return
                continue
            if b[0] & 0x7f != 2: continue
            code, m = b[1], (b[28] | b[29] << 8) & (1 | 4 | 8 | 64); act = self.map.get((code, m)); x.xcb_ungrab_keyboard(self.c, 0); x.xcb_flush(self.c)   # our cards want the keyboard now
            if act: GLib.idle_add(lambda a=act: self.shell.activate_action(a) and False)
            while self.down(code):   # held: the repeats do not count
                time.sleep(.02)
                while (e := read(x.xcb_poll_for_event)) is not None:
                    if e[0] & 0x7f == 2 and e[1] != code: todo.append(e)
                    elif e[0] & 0x7f == 2: x.xcb_ungrab_keyboard(self.c, 0)
                x.xcb_flush(self.c)
