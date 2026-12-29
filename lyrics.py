"""Song texts that move with the music. Off until switched on, because the name of the song goes to lrclib.net. Loaded by widgets.py."""
import hashlib, json, os, re, time, urllib.error, urllib.parse, urllib.request
from gi.repository import GLib

STORE = os.path.join(GLib.get_user_cache_dir(), 'glassbar', 'lyrics'); NOT = ('chrom', 'firefox', 'brave', 'edge', 'opera', 'vivaldi', 'vlc', 'mpv', 'celluloid', 'parole', 'totem', 'plasma')   # videos and browsers: their titles are nobody's business
def fits(m): return bool(m and m['by'] and 40e6 < m['len'] < 1200e6 and not any(n in m['bus'].lower() for n in NOT))
def parse(s):
    """[mm:ss.xx]text -> [(seconds, text)], several times on one line allowed."""
    out = []
    for l in (s or '').splitlines():
        t = re.findall(r'\[(\d+):(\d+(?:\.\d+)?)\]', l); w = re.sub(r'\[[\d:.]+\]|<[\d:.]+>', '', l).strip()
        out += [(int(a)*60 + float(b), w) for a, b in t]
    out.sort(key=lambda x: x[0]); return out if sum(bool(w) for _, w in out) > 3 else []
def ask(path, **q):
    r = urllib.request.Request(f'https://lrclib.net/api/{path}?' + urllib.parse.urlencode(q), headers={'User-Agent': 'glassbar'})
    try:
        with urllib.request.urlopen(r, timeout=12) as h: return json.loads(h.read(4 << 20))
    except urllib.error.HTTPError as e:
        if e.code == 404: return None
        raise
def find(title, by, sec):
    """Lines of a song, [] when there are none, None when the network did not answer. Kept on this PC, so each song is asked for once."""
    who = by.split(', ')[0]; plain = re.sub(r'\s*[\(\[](feat|ft|with)\b.*?[\)\]]|\s+-\s+.*(remaster|version|edit|mix|live|mono|stereo).*$', '', title, flags=re.I).strip() or title; f = f"{STORE}/{hashlib.sha1(f'{plain}|{who}|{round(sec/3)}'.lower().encode()).hexdigest()}.json"
    try:
        with open(f) as h: d = json.load(h)
        if d['s'] or time.time() - os.path.getmtime(f) < 7*86400: return parse(d['s'])
    except (OSError, ValueError, KeyError): pass
    try:
        d = ask('get', track_name=plain, artist_name=who, duration=round(sec)); s = d and d.get('syncedLyrics')
        if not s: l = [x for x in ask('search', track_name=plain, artist_name=who) or [] if x.get('syncedLyrics') and abs((x.get('duration') or 0) - sec) < 6]; s = min(l, key=lambda x: abs(x['duration'] - sec))['syncedLyrics'] if l else ''
    except (OSError, ValueError, TypeError, AttributeError): return None
    try:
        os.makedirs(STORE, exist_ok=True)
        with open(f, 'w') as h: json.dump(dict(s=s), h)
    except OSError: pass
    return parse(s)
