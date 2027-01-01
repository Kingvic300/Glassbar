"""Study mode (Super+Shift+S): the focus timer with quiet notifications, your saved layout named Study, and your music. Once more and all of it ends. Loaded by glassbar.py."""
from __main__ import cfg, bg, sh
class Study:
    def __init__(self, shell): self.shell = shell; self.mine = None
    @property
    def on(self): f = getattr(self.shell, 'agenda', None); return bool(f and f.focus.phase)
    def layout(self): return next((l for l in self.shell.layouts.all if l['name'].strip().lower() == 'study'), None)
    def toggle(self):
        s = self.shell; f = s.agenda.focus; q = s.quick
        if self.on:
            f.stop(); m, self.mine = self.mine, None
            if m: bg(lambda: self.quiet(m))
            return s.osd.pop('alarm', None, 'Study mode off')
        f.start(); l = self.layout(); l and s.layouts.open(l); w = s.desk.live.get('music')
        def play():
            m = q.read_media()
            if not m: return None
            if not m['on']: q.mp = m; q.try_call('Play'); return m['bus']     # only what we started is stopped at the end
            return ''
        def then(b): self.mine = b or None; b is None and w and w.wake()
        if cfg['study_music']: bg(play, then)
        s.osd.pop('alarm', None, f"Study mode, {cfg['focus']} minutes" + ('' if l else '.  Save a layout named Study with Super+S'))
    def quiet(self, bus):
        m = self.shell.quick.read_media()
        if m and m['on'] and m['bus'] == bus: self.shell.quick.mp = m; self.shell.quick.try_call('Pause')
