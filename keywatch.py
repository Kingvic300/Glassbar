"""Listens for text shortcuts: python3 keywatch.py name name …   Prints [name, characters to remove, what to type after] when ;name was typed.
It keeps the letters since the last ; and nothing else, writes nothing down, and ends with glassbar."""
import ctypes as C, json, select, sys
X, T = C.CDLL('libX11.so.6'), C.CDLL('libXtst.so.6'); P = C.c_void_p
class Ext(C.Structure): _fields_ = [('major', C.c_ubyte*2), ('minor', C.c_ushort*2)]
class Range(C.Structure): _fields_ = [('requests', C.c_ubyte*2), ('replies', C.c_ubyte*2), ('xrequests', Ext), ('xreplies', Ext), ('delivered', C.c_ubyte*2), ('device', C.c_ubyte*2), ('errors', C.c_ubyte*2), ('started', C.c_int), ('died', C.c_int)]
class Data(C.Structure): _fields_ = [('base', C.c_ulong), ('time', C.c_ulong), ('seq', C.c_ulong), ('kind', C.c_int), ('swapped', C.c_int), ('data', C.POINTER(C.c_ubyte)), ('len', C.c_ulong)]
X.XOpenDisplay.restype = P; T.XRecordAllocRange.restype = C.POINTER(Range); T.XRecordCreateContext.restype = C.c_ulong; T.XRecordCreateContext.argtypes = [P, C.c_int, C.POINTER(C.c_ulong), C.c_int, C.POINTER(C.POINTER(Range)), C.c_int]
X.XSync.argtypes = [P, C.c_int]; X.XConnectionNumber.argtypes = [P]; X.XkbKeycodeToKeysym.argtypes = [P, C.c_ubyte, C.c_int, C.c_int]; X.XkbKeycodeToKeysym.restype = C.c_ulong; Got = C.CFUNCTYPE(None, P, C.POINTER(Data)); T.XRecordEnableContextAsync.argtypes = [P, C.c_ulong, Got, P]; T.XRecordProcessReplies.argtypes = [P]; T.XRecordFreeData.argtypes = [C.POINTER(Data)]

class Ear:
    """The letters, one by one. A name counts at once when no longer one could follow, else at the next space. It is handed out at the first short pause, with what was typed after it, so nothing gets mixed up."""
    def __init__(self, names): self.names = set(names); self.buf = None; self.hit = None
    def feed(self, sym, state):
        h = self.hit
        if not h: self.hit = self.key(sym, state); return
        if 0xffe1 <= sym <= 0xffee and not state & 0x4c or sym in (0xfe03, 0xff7e): return
        if state & 0x4c: self.hit = None
        elif 0x20 <= sym <= 0xff: self.hit = (h[0], h[1] + 1, h[2] + chr(sym))
        elif sym == 0xff08 and h[2]: self.hit = (h[0], h[1] - 1, h[2][:-1])
        else: self.hit = None     # Enter, an arrow: the cursor is somewhere else now
    def take(self): h, self.hit, self.buf = self.hit, None, None; return h
    def key(self, sym, state):
        """-> (name, wipe, after) or None"""
        if state & (4 | 8 | 64): self.buf = None; return     # Ctrl, Alt, Super
        c = chr(sym) if 0x20 <= sym <= 0xff else None
        if c == ';': self.buf = ''; return
        if self.buf is None or 0xffe1 <= sym <= 0xffee or sym in (0xfe03, 0xff7e): return     # Shift and the like
        if sym == 0xff08: self.buf = self.buf[:-1] if self.buf else None; return
        if c == ' ':
            b, self.buf = self.buf, None; return (b, len(b) + 2, ' ') if b in self.names else None
        if not c or not (c.isalnum() or c == '_') or len(self.buf) > 20: self.buf = None; return
        self.buf += c.lower()
        if self.buf in self.names and not any(n != self.buf and n.startswith(self.buf) for n in self.names): b, self.buf = self.buf, None; return b, len(b) + 1, ''

def main():
    d, r = X.XOpenDisplay(None), X.XOpenDisplay(None)     # one to ask, one that only listens
    if not d or not r: sys.exit('no display')
    ear = Ear(sys.argv[1:]); g = T.XRecordAllocRange(); g[0].device[0], g[0].device[1] = 2, 4; who = C.c_ulong(3); ctx = T.XRecordCreateContext(d, 0, C.byref(who), 1, C.byref(g), 1)     # key press to button press, of all programs
    if not ctx: sys.exit('no RECORD')
    X.XSync(d, 0)
    def got(_, p):
        v = p[0]
        if v.kind == 0 and v.len:
            e = v.data; kind = e[0] & 0x7f
            if kind == 4: ear.buf = ear.hit = None     # a click goes elsewhere
            elif kind == 2:
                st = e[28] | e[29] << 8; grp = st >> 13 & 3; shift = st & 1; s = X.XkbKeycodeToKeysym(d, e[1], grp, shift); s = ord(chr(s).swapcase()) if st & 2 and 0x41 <= s <= 0x7a and chr(s).isalpha() else s
                ear.feed(s, st & 0xff)
        T.XRecordFreeData(p)
    f = Got(got); T.XRecordEnableContextAsync(r, ctx, f, None); n = X.XConnectionNumber(r)
    while True:
        T.XRecordProcessReplies(r)
        on = select.select([n, 0], [], [], .14 if ear.hit else None)[0]
        if 0 in on: return     # glassbar closed the pipe
        if not on and ear.hit: print(json.dumps(ear.take()), flush=True)
if __name__ == '__main__': main()
