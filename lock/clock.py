#!/usr/bin/env python3
"""The resting lock screen: wallpaper, big clock, date, "Press any key". The same picture as the login screen before a key is pressed. xfce4-screensaver starts it (see saver.sh) and stops it when the password prompt opens."""
import os, sys, time
import cairo
sys.dont_write_bytecode = True
import gi; gi.require_version('Gtk', '3.0'); gi.require_version('GdkX11', '3.0'); gi.require_version('PangoCairo', '1.0'); gi.require_version('Pango', '1.0')
from gi.repository import Gtk, Gdk, GdkX11, GdkPixbuf, GLib, Pango, PangoCairo
G = os.path.dirname(os.path.dirname(os.path.realpath(__file__))); WALL = next((f for f in (G + '/mine/login/lock.jpg', G + '/mine/login/wallpaper.png', G + '/wallpaper.png') if os.path.exists(f)), None)

class Clock(Gtk.Window):
    def __init__(self, xid):
        super().__init__(); self.set_app_paintable(True); self.pic = None; self.now = self.told()
        self.connect('destroy', Gtk.main_quit)
        if xid:   # sits inside the locker's window, at the bottom, and lets every key and click through to it
            w = GdkX11.X11Window.foreign_new_for_display(Gdk.Display.get_default(), xid)
            if not w: sys.exit(1)
            W, H = w.get_width(), w.get_height(); self.set_decorated(False); self.set_accept_focus(False); self.set_default_size(W, H); self.realize(); g = self.get_window(); g.set_override_redirect(True); g.set_events(Gdk.EventMask.EXPOSURE_MASK | Gdk.EventMask.STRUCTURE_MASK); g.input_shape_combine_region(cairo.Region(), 0, 0); g.reparent(w, 0, 0); g.lower()
        else: self.set_default_size(960, 540)
        self.connect('draw', self.paint); GLib.timeout_add_seconds(1, self.tick)   # every second, so it is right at once after sleep. It only draws when the minute changes
    def told(self): t = time.localtime(); return str(t.tm_hour % 12 or 12) + time.strftime(':%M', t), time.strftime('%A, %B ', t) + str(t.tm_mday)
    def tick(self):
        n = self.told()
        if n != self.now: self.now = n; self.queue_draw()
        return True
    def text(self, c, t, font, y, a, W, space=0):
        l = PangoCairo.create_layout(c); l.set_font_description(Pango.FontDescription(font)); l.set_text(t, -1)
        if space: x = Pango.AttrList(); x.insert(Pango.attr_letter_spacing_new(int(space*Pango.SCALE))); l.set_attributes(x)
        w, h = l.get_pixel_size(); x = (W - w)/2
        for d, b in ((3, .05), (2, .09), (1, .2)):   # a soft shadow, for bright pictures
            for i, j in ((-d, 0), (d, 0), (0, -d), (0, d + 1)): c.set_source_rgba(0, 0, 0, b*a); c.move_to(x + i, y + j); PangoCairo.show_layout(c, l)
        c.set_source_rgba(.97, .97, .97, a); c.move_to(x, y); PangoCairo.show_layout(c, l); return y + h
    def paint(self, _, c):
        w = self.get_window(); W, H = w.get_width(), w.get_height(); s = max(.6, min(W/1920, H/1080)) if W > 700 else W/1920
        if self.pic is None or self.pic[0] != (W, H):
            p = None
            try:
                p = GdkPixbuf.Pixbuf.new_from_file(WALL); k = max(W/p.get_width(), H/p.get_height()); p = p.scale_simple(max(W, round(p.get_width()*k)), max(H, round(p.get_height()*k)), GdkPixbuf.InterpType.BILINEAR) if abs(k - 1) > .001 else p
            except (GLib.Error, TypeError) as e: print('wallpaper:', e, file=sys.stderr)
            self.pic = (W, H), Gdk.cairo_surface_create_from_pixbuf(p, 1, w) if p else None
        c.set_source_rgb(0, 0, 0); c.paint()
        if self.pic[1]: q = self.pic[1]; c.set_source_surface(q, (W - q.get_width())/2, (H - q.get_height())/2); c.paint(); c.set_source_rgba(0, 0, 0, .18); c.paint(); g = cairo.LinearGradient(0, H - 330*s, 0, H); g.add_color_stop_rgba(0, 0, 0, 0, 0); g.add_color_stop_rgba(1, 0, 0, 0, .6); c.set_source(g); c.paint()
        y = self.text(c, self.now[0], f'Open Sans Light {208*s:.0f}px', 250*s, 1, W, -4*s); self.text(c, self.now[1], f'Open Sans {32*s:.0f}px', y - 4*s, .82, W); self.text(c, 'Press any key', f'Open Sans {16*s:.0f}px', H - 150*s, .9, W)
        return True

if __name__ == '__main__':
    x = os.environ.get('XSCREENSAVER_WINDOW', ''); import signal; signal.signal(signal.SIGTERM, signal.SIG_DFL); Clock(int(x, 0) if x else 0).show_all(); Gtk.main()
