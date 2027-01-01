"""Exams and deadlines: written into the timetable in plain words, counted down on the desktop, with a word a week and a day before. They live with the calendar events. Loaded by glassbar.py."""
import datetime as dt, re
from gi.repository import Gtk, GLib, Pango
from __main__ import cls, label, box, btn, pad, save_cfg, cfg
from widgets import Widget
import agenda, classes

KINDS = {'exam': 'Exam', 'exams': 'Exam', 'test': 'Test', 'quiz': 'Quiz', 'midterm': 'Midterm', 'final': 'Final', 'finals': 'Final', 'due': 'Deadline', 'deadline': 'Deadline', 'submission': 'Deadline', 'submit': 'Deadline', 'assignment': 'Assignment', 'project': 'Project', 'presentation': 'Presentation'}
KIND = r'(?i)\b(' + '|'.join(sorted(KINDS, key=len, reverse=True)) + r')\b'
MON = '(' + '|'.join(agenda.MONTHS) + r')[a-z]*\.?'; DATES = ((r'(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?' + MON + r'(?:,?\s+(20\d\d))?', (1, 2, 3)), (MON + r'\s+(\d{1,2})(?:st|nd|rd|th)?(?:,?\s+(20\d\d))?', (2, 1, 3)), (r'(\d{1,2})/(\d{1,2})(?:/(20\d\d))?', (1, 2, 3)))
def is_one(s):
    m = re.search(KIND, s)
    if m and m[1].lower() in ('project', 'final', 'finals', 'presentation', 'assignment') and not any(re.search('(?i)' + r, s) for r, _ in DATES) and re.search(classes.SPAN, s, re.I): return False     # 'Project Management Mon 10-12' is a class
    return bool(m)
def read(s, today=None):
    """'Exam MTH 201 14 Jan 9:00 LT1' -> an event, or a sentence that says what is missing."""
    today = today or dt.date.today(); s = ' '.join(s.split()); m = re.search(KIND, s); kind = KINDS[m[1].lower()]; cuts = [m.span()] if kind in ('Exam', 'Test', 'Quiz', 'Midterm', 'Final', 'Deadline') else []; day = at = None
    for rx, (a, b, c) in DATES:
        m = re.search(r'(?i)(?<![\w/])(?:on\s+)?' + rx + r'(?![\w/])', s)
        if m:
            mo = agenda.MONTHS.index(m[b][:3].lower()) + 1 if m[b][0].isalpha() else int(m[b])
            try: day = dt.date(int(m[c] or today.year), mo, int(m[a]))
            except ValueError: return f'There is no {m[0].strip()}'
            if not m[c] and day < today: day = day.replace(year=day.year + 1) if (day.month, day.day) != (2, 29) else day
            cuts.append(m.span()); break
    if not day:
        m = re.search(r'(?i)\bin\s+(\d{1,3}|an?)\s+(day|week)s?\b', s) or re.search(r'(?i)\b(?:on\s+|next\s+|this\s+)?(today|tomorrow|' + '|'.join(f'{d}|{d[:3]}' for d in agenda.DAYS) + r')\b', s)
        if m:
            w = m[1].lower()
            if len(m.groups()) > 1: day = today + dt.timedelta((1 if w in ('a', 'an') else int(w))*(7 if m[2].lower() == 'week' else 1))
            else: day = today + dt.timedelta(0 if w == 'today' else 1 if w == 'tomorrow' else (next(i for i, d in enumerate(agenda.DAYS) if d.startswith(w[:3])) - today.weekday()) % 7 or 7)
            cuts.append(m.span())
    if not day: return 'Which date? Like: Exam MTH 201 14 Jan 9:00 LT1'
    t = next((m for m in re.finditer(classes.SPAN, s, re.I) if not any(a < m.end() and m.start() < b for a, b in cuts)), None) or next((m for m in re.finditer(classes.ONE, s, re.I) if not any(a < m.end() and m.start() < b for a, b in cuts)), None)
    if t:
        g = t.groups(); x = classes.hour(int(g[0]), int(g[1] or 0), g[2] or g[5]) if len(g) == 6 else classes.hour(int(g[0]), int(g[1] or 0), g[2]) if g[0] else int(g[3])*60 + int(g[4])
        if len(g) == 6 and not (g[2] or g[5]) and int(g[0]) < 7 and not g[0].startswith('0'): x += 720
        if x < 1440: at = f'{x//60:02}:{x % 60:02}'; cuts.append(t.span())
    bits = []; end = 0
    for a, b in sorted(cuts) + [(len(s), len(s))]: bits.append(re.sub(r'(?i)^(and|on|at|in|for|is|by|,|:|-|\s)+\b|[\s,:-]+$|\s+(on|at|and|in|by|is)$', '', s[end:a].strip()).strip(' ,:-')); end = max(end, b)
    bits = [b for b in bits if b]
    if not bits: return 'Of what? Like: Exam MTH 201 14 Jan 9:00 LT1'
    return dict(text=f'{kind}: {bits[0]}' if kind.lower() not in bits[0].lower() else bits[0], title=bits[0], kind=kind, room=' '.join(bits[1:]), day=day.isoformat(), time=at, every=None, early=60)
def left(e, today=None): return (dt.date.fromisoformat(e['day']) - (today or dt.date.today())).days
def count(n): return 'Today' if n == 0 else 'Tomorrow' if n == 1 else f'{n} days'
def coming(A, today=None):
    """The next ones first."""
    out = []
    for e in A.events:
        try:
            if e.get('kind') and left(e, today) >= 0: out.append(e)
        except ValueError: pass
    return sorted(out, key=lambda e: (e['day'], e.get('time') or ''))
def when(e): d = dt.date.fromisoformat(e['day']); return d.strftime('%a, %-d %b') + ('  ·  ' + agenda.clock(dt.time(*map(int, e['time'].split(':')))) if e.get('time') else '') + ('  ·  ' + e['room'] if e.get('room') else '')
def add(shell, e):
    A = shell.agenda; A.events.append(e); n = left(e); now = dt.datetime.now(); [A.once(key(e, w), now) for w in ('week', 'day') if n < 7 and w == 'week' or n < 1]     # no word about what was just written
    if 'exams' not in shell.desk.live and not cfg['widgets'].get('exams'): cfg['widgets']['exams'] = True; save_cfg(); shell.desk.flip(Exams)     # the first one brings the countdown to the desktop, once
    A.changed()
def key(e, w): return f"{w}|{e['text']}|{e['day']}"
def tick(A, now):
    """A week before and the day before. The hour before comes from the calendar itself."""
    if now.hour < 8: return
    for e in coming(A, now.date()):
        n = left(e, now.date()); w = 'week' if 1 < n <= 7 else 'day' if n == 1 else None
        if w and A.once(key(e, w), now): agenda.ring('message-new-instant'); agenda.notify(f"{e['text']} {'tomorrow' if n == 1 else f'in {n} days'}", when(e), 'x-office-calendar', low=n > 1)

class Chips(Gtk.Box):
    """Under the timetable: what comes, with the days left. A click opens its menu."""
    def __init__(self, own): super().__init__(spacing=8); self.own = own; self.set_no_show_all(True)
    def fill(self):
        for c in self.get_children(): c.destroy()
        A = getattr(self.own.shell, 'agenda', None); l = coming(A) if A else []; self.set_visible(bool(l))
        for e in l[:4]:
            n = left(e); b = btn(box(True, 1, label(e['title'], 'h', chars=22), label(f"{e['kind']}  ·  {count(n)}", 'late' if n < 3 else 'dim', 'small', ell=False)), None, 'pill', tip=when(e)); b.connect('button-press-event', lambda _, v, e=e: A.options(e, self.own, v) or True); b.show_all(); self.pack_start(b, False, False, 0)
        if len(l) > 4: x = label(f'and {len(l) - 4} more', 'dim', 'small', ell=False); x.show(); self.pack_start(x, False, False, 0)

class Exams(Widget):
    key, name = 'exams', 'Exams and deadlines'; H = 168
    def make(self): self.now = None; self.rows = box(True, 9); self.rows.set_valign(Gtk.Align.CENTER); return btn(self.rows, lambda: self.desk.shell.table.toggle(), 'bare', tip='Open the timetable')
    def start(self): self.heard = lambda: (setattr(self, 'now', None), self.tick()); self.desk.shell.agenda.hear.append(self.heard); self.connect('destroy', lambda *_: self.heard in self.desk.shell.agenda.hear and self.desk.shell.agenda.hear.remove(self.heard))
    def tick(self):
        A = getattr(self.desk.shell, 'agenda', None)
        if not A or self.now == dt.date.today(): return
        self.now = dt.date.today(); l = coming(A)[:3]
        for c in self.rows.get_children(): c.destroy()
        for i, e in enumerate(l):
            n = left(e); r = box(False, 14); big = label('', x=.5, ell=False); big.set_markup(f'<span size="{17000 if n > 1 else 11500}" weight="{"light" if n > 1 else "bold"}">{n if n > 1 else count(n)}</span>' + ('<span size="8500">\ndays</span>' if n > 1 and len(l) < 3 else '')); big.set_justify(Gtk.Justification.CENTER); big.set_size_request(66, -1); n < 3 and cls(big, 'late'); r.pack_start(big, False, False, 0); t = box(True, 0, label(e['text'], 'h', chars=1), label(when(e), 'dim', 'small', chars=1)); t.set_valign(Gtk.Align.CENTER); r.pack_start(t, True, True, 0); self.rows.pack_start(r, False, False, 0)
        if not l: self.rows.pack_start(label('No exams or deadlines', 'h', x=.5), False, False, 0); self.rows.pack_start(label('Click to add one, like Exam MTH 201 14 Jan 9:00', 'dim', 'small', x=.5), False, False, 0)
        self.rows.show_all()
