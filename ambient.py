"""Night light that follows the sun, and hot corners. Loaded by glassbar.py."""
import datetime as dt, math, re, time
import desk
from gi.repository import GLib
from __main__ import cfg, save_cfg, bg, sh, spawn, screen_size

def sun(lat, lon, day):
    """Sunrise and sunset in local time, worked out here (NOAA's formula, right to a minute or two). None, None where the sun stays up or down."""
    r = math.radians; n = day.timetuple().tm_yday; g = 2*math.pi/365*(n - 1 + .25)
    eq = 229.18*(.000075 + .001868*math.cos(g) - .032077*math.sin(g) - .014615*math.cos(2*g) - .040849*math.sin(2*g)); d = .006918 - .399912*math.cos(g) + .070257*math.sin(g) - .006758*math.cos(2*g) + .000907*math.sin(2*g) - .002697*math.cos(3*g) + .00148*math.sin(3*g)
    c = math.cos(r(90.833))/(math.cos(r(lat))*math.cos(d)) - math.tan(r(lat))*math.tan(d)
    if abs(c) > 1: return None, None
    h = math.degrees(math.acos(c)); zero = dt.datetime.combine(day, dt.time(), dt.timezone.utc); at = lambda m: (zero + dt.timedelta(minutes=m)).astimezone().replace(tzinfo=None)
    return at(720 - 4*(lon + h) - eq), at(720 - 4*(lon - h) - eq)

class Sun:
    """Changes the light only when day turns to night or back. Switched by hand in between, it stays that way until then."""
    def __init__(self, shell):
        self.shell = shell; self.fading = 0
        if cfg['night']: self.paint(1)   # the screen forgets it at every start
        GLib.timeout_add(3000, lambda: self.tick() and False); GLib.timeout_add_seconds(30, self.tick)
    def times(self, day=None):
        w = cfg['weather']; day = day or dt.date.today()
        if w: a, b = sun(w['lat'], w['lon'], day)
        if not w or not a: a, b = dt.datetime.combine(day, dt.time(7)), dt.datetime.combine(day, dt.time(19))
        return a, b
    def dark(self): now = dt.datetime.now(); a, b = self.times(); return not a <= now < b
    def tick(self):
        if cfg['sun']:
            d = self.dark()
            if d != cfg['dark']: cfg['dark'] = d; self.set(d, True)
        return True
    def auto(self, on): cfg['sun'] = on; cfg['dark'] = None; save_cfg(); self.tick() if on else cfg['night'] and self.set(False, True)
    def set(self, on, slow=False):
        q = self.shell.quick; was = cfg['night']; q.night_on = cfg['night'] = on; save_cfg(); q.on(q.tg['night'], on)
        if on != was: self.fade(on) if slow else self.paint(on)
    def fade(self, on):
        """Over some seconds, so it does not jump."""
        self.fading += 1; me = self.fading; k = [0]
        def step():
            if me != self.fading: return False
            k[0] += 1; self.paint(k[0]/10 if on else 1 - k[0]/10); return k[0] < 10
        GLib.timeout_add(500, step)
    def paint(self, k):
        g = f'1:{1 - .18*k:.3f}:{1 - .4*k:.3f}'; bg(lambda: [sh('xrandr', '--output', n, '--gamma', g) for n in re.findall(r'^(\S+) connected', sh('xrandr', '--current'), re.M)])

CORNERS = (('tl', 'Top left'), ('tr', 'Top right'), ('bl', 'Bottom left'), ('br', 'Bottom right'))
DOES = ((None, 'Nothing'), ('overview', 'All windows'), ('desktop', 'Show the desktop'), ('start', 'Start menu'), ('search', 'Search'), ('quick', 'Quick settings'), ('notifications', 'Notifications'), ('tiles', 'Tiles'), ('layouts', 'Saved layouts'), ('shot', 'Picture of the screen'), ('lock', 'Lock'))
class Corners:
    """Asks for the pointer a few times a second. A window in the corner could be covered by others, this cannot."""
    def __init__(self, shell): self.shell = shell; self.here = self.last = None; self.since = self.moved = 0; self.done = False; self.timer = 0; cfg['corners'].setdefault('t', 'overview'); self.lay()
    def lay(self):
        on = any(cfg['corners'].values())
        if on and not self.timer: self.timer = GLib.timeout_add(110, self.look)
        elif not on and self.timer: GLib.source_remove(self.timer); self.timer = 0
    def look(self):
        """Looks often near an edge, seldom in the middle or while the mouse rests."""
        x, y, down = self.shell.tiler.mouse(); X, Y, W, H = screen_size(); l, r, t, b = x <= X + 1, x >= X + W - 2, y <= Y + 1, y >= Y + H - 2; c = ('t' if t else 'b') + ('l' if l else 'r') if (l or r) and (t or b) else 't' if t and X + 40 <= x < X + W - 40 else None; now = time.monotonic()
        if (x, y) != self.last: self.last = (x, y); self.moved = now
        if c != self.here: self.here = c; self.since = now; self.done = False
        elif c and not self.done:
            if down: self.done = True   # dragging something there is not a wish
            elif now - self.since >= (.32 if c == 't' else .2):   # the edge is easier to touch by accident
                self.done = True
                if not (c == 't' and self.shell.over.get_visible()): self.go(cfg['corners'].get(c))
        near = y < Y + 200 or y > Y + H - 200; self.timer = GLib.timeout_add(100 if c and not self.done else 300 if now - self.moved > 4 else 110 if near else 200, self.look); return False
    def go(self, what):
        s = self.shell; a = s.scr.get_active_window()
        if not what or s.shots.top or s.shots.rec or s.menu or (a and a.is_fullscreen()): return
        if what == 'desktop': s.scr.toggle_showing_desktop(not s.scr.get_showing_desktop())
        elif what == 'lock': spawn(*desk.LOCK)
        else: s.activate_action(what, None)
