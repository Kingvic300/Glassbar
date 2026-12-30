"""Finds files by name and by what is written in them. The list lives in a small database on disk, not in memory.
finder.py --index [--no-text] brings it up to date and ends. Only changed files are read again. Nothing leaves the PC."""
import os, re, sqlite3, subprocess, sys, time, zlib
HOME = os.path.expanduser('~'); DB = (os.environ.get('XDG_CACHE_HOME') or HOME + '/.cache') + '/glassbar/files.db'
SKIP = {'node_modules', 'target', 'vendor', '__pycache__', 'venv', 'dist', 'build', 'snap', 'site-packages'}
PLAIN = {'txt', 'md', 'tex', 'rst', 'org', 'csv'}; ZIPS = {'docx': r'word/(document|footnotes)\.xml', 'pptx': r'ppt/(slides/slide|notesSlides/notesSlide)\d+\.xml', 'xlsx': r'xl/sharedStrings\.xml', 'odt': r'content\.xml', 'odp': r'content\.xml', 'ods': r'content\.xml', 'epub': r'.*\.x?html?'}
MOST = 400_000   # letters kept per file

def text(p, ext):
    """What is written in a file, or None."""
    if ext in PLAIN:
        with open(p, 'rb') as f: b = f.read(MOST)
        return None if b'\0' in b else b.decode('utf8', 'replace')
    if ext == 'pdf': return subprocess.run(['pdftotext', '-q', '-enc', 'UTF-8', '-l', '400', p, '-'], capture_output=True, timeout=30).stdout[:MOST*2].decode('utf8', 'replace')[:MOST]
    import html, zipfile; out = []; n = 0
    try:
        with zipfile.ZipFile(p) as z:
            for i in z.infolist():
                if n > MOST: break
                if re.fullmatch(ZIPS[ext], i.filename) and i.file_size < 30 << 20:
                    t = z.read(i).decode('utf8', 'replace'); t = re.sub(r'</(w:p|a:p|text:p|text:h|si|p|h\d|li|div)>', '\n', t); t = re.sub(r'<[^>]+>', '', t); out.append(t); n += len(t)
    except zipfile.BadZipFile: return None
    return html.unescape('\n'.join(out))[:MOST]

def index(words=True):
    os.nice(19); os.makedirs(os.path.dirname(DB), exist_ok=True)
    try: subprocess.run(['ionice', '-c', '3', '-p', str(os.getpid())], capture_output=True)
    except OSError: pass
    import fcntl; old = os.umask(0o077); lock = open(DB + '.lock', 'w')
    try: fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError: return   # one at a time
    c = sqlite3.connect(DB, timeout=20)
    c.executescript('pragma journal_mode=wal; pragma synchronous=normal; create table if not exists f(id integer primary key, path text unique, name text, at real, dir int, read int default 0); create table if not exists body(id integer primary key, z blob); create virtual table if not exists t using fts5(b, content="", contentless_delete=1, tokenize="unicode61 remove_diacritics 2", prefix="2 3")')
    have = {p: (i, at) for i, p, at in c.execute('select id, path, at from f')}; inside = None
    def gone(i): c.execute('delete from t where rowid=?', (i,)); c.execute('delete from body where id=?', (i,))
    for d, dirs, files in os.walk(HOME):
        deep = d.count('/') - HOME.count('/')
        if '.git' in dirs: inside = d + '/'
        code = inside and (d + '/').startswith(inside)   # the texts of a code project are not notes
        dirs[:] = [] if deep >= 7 else [x for x in dirs if x[0] != '.' and x not in SKIP]
        for x, isdir in [(x, 1) for x in dirs] + [(x, 0) for x in files if x[0] != '.']:
            p = d + '/' + x
            try: p.encode(); at = 0 if isdir else os.lstat(p).st_mtime
            except (OSError, UnicodeEncodeError): continue
            h = have.pop(p, None)
            if h and h[1] == at: continue
            ext = x.rsplit('.', 1)[-1].lower() if '.' in x else ''; want = not isdir and (ext == 'pdf' or ext in ZIPS or ext in PLAIN and not code)
            if h: gone(h[0]); c.execute('update f set at=?, read=? where id=?', (at, not want, h[0]))
            else: c.execute('insert into f(path, name, at, dir, read) values(?,?,?,?,?)', (p, fold(x), at, isdir, not want))
    for i, _ in have.values(): gone(i); c.execute('delete from f where id=?', (i,))
    c.commit(); del have
    if not words: return
    for n, (i, p) in enumerate(c.execute('select id, path from f where read=0 order by at desc').fetchall()):
        try: b = text(p, p.rsplit('.', 1)[-1].lower()) if os.path.getsize(p) < 80 << 20 else None
        except (OSError, KeyError, RuntimeError, ValueError, NotImplementedError, zlib.error, subprocess.TimeoutExpired): b = None
        b = b and re.sub(r'[ \t\r\f\v]+', ' ', b).strip()
        if b: c.execute('insert into t(rowid, b) values(?,?)', (i, b)); c.execute('insert or replace into body values(?,?)', (i, zlib.compress(b.encode(), 6)))
        c.execute('update f set read=1 where id=?', (i,))
        if n % 20 == 19: c.commit()
    c.commit(); c.execute('pragma wal_checkpoint(truncate)')

def forget():
    for e in ('', '-wal', '-shm'):
        try: os.remove(DB + e)
        except OSError: pass

def fold(s):
    if s.isascii(): return s.lower()
    import unicodedata; return ''.join(c for c in unicodedata.normalize('NFD', s) if not unicodedata.combining(c)).lower()
def search(q):
    """([(path, is folder)], [(path, the place it says so)])"""
    if not os.path.exists(DB): return [], []
    try:
        c = sqlite3.connect(f'file:{DB}?mode=ro', uri=True, timeout=1); like = fold(q).replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')
        names = c.execute("select path, dir from f where name like ? escape '\\' order by name not like ? escape '\\', length(name), at desc limit 3", (f'%{like}%', like + '%')).fetchall(); w = re.findall(r'\w+', q); found = []
        if len(q) > 2 and w:
            ask = ' '.join(f'"{x}"' for x in w[:-1]) + f' "{w[-1]}"*'
            for p, z in c.execute('select f.path, body.z from t join f on f.id=t.rowid join body on body.id=t.rowid where t match ? order by rank limit 4', (ask,)).fetchall():
                b = zlib.decompress(z).decode(); m = re.search(r'\W+'.join(map(re.escape, w)), b, re.I) or re.search(r'\b' + re.escape(w[0]), b, re.I); at = m.start() if m else max(0, fold(b).find(fold(w[0]))); a = max(0, at - 30)
                found.append((p, ('…' if a else '') + ' '.join(b[a:at + 90].split())))
        return names, found
    except sqlite3.Error as e: print('search:', e, file=sys.stderr); return [], []
if __name__ == '__main__':
    if '--index' in sys.argv: index('--no-text' not in sys.argv)
    else: print(*search(' '.join(sys.argv[1:])), sep='\n')
