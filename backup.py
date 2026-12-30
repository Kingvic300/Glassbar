"""Everything that is yours in one file: settings, tasks, events, timetable, layouts, wallpapers, pictures. And back again, also on another PC."""
import io, json, os, tarfile, time
HERE = os.path.dirname(os.path.realpath(__file__)); HOME = os.path.expanduser('~'); CONF = (os.environ.get('XDG_CONFIG_HOME') or HOME + '/.config') + '/glassbar'
PARTS = {'config': CONF, 'mine': HERE + '/mine'}; FACE = HOME + '/.face'
class Oops(Exception): pass
def save(to):
    n = 0
    def add(z, name, data): i = tarfile.TarInfo(name); i.size = len(data); i.mtime = int(time.time()); i.mode = 0o600; z.addfile(i, io.BytesIO(data))
    old = os.umask(0o077)
    try:
        with tarfile.open(to + '.part', 'w:gz', compresslevel=4) as z:
            add(z, 'glassbar.json', json.dumps(dict(kind='glassbar backup', home=HOME, here=HERE)).encode())
            for k, d in PARTS.items():
                for r, _, fs in os.walk(d):
                    for f in fs:
                        p = os.path.join(r, f)
                        if os.path.isfile(p) and not f.endswith(('.tmp', '.t.jpg')): add(z, k + '/' + os.path.relpath(p, d), open(p, 'rb').read()); n += 1
            if os.path.isfile(FACE): add(z, 'face', open(FACE, 'rb').read())
        os.replace(to + '.part', to)
    except OSError as e: raise Oops(f'Could not write it: {e.strerror}')
    finally:
        os.umask(old)
        if os.path.exists(to + '.part'): os.remove(to + '.part')
    return n
def load(f):
    """Look at all of it first, then write. Paths of the other PC become paths of this one."""
    bad = Oops('This is not a glassbar backup. Nothing changed.')
    try:
        with tarfile.open(f) as z:
            files = {}; size = 0
            for m in z:
                p = m.name.split('/'); size += m.size
                if not m.isfile() or '..' in p or '' in p or size > 2 << 30 or not (m.name in ('glassbar.json', 'face') or p[0] in PARTS and len(p) > 1): raise bad
                files[m.name] = z.extractfile(m).read()
        info = json.loads(files.pop('glassbar.json'))
        if info['kind'] != 'glassbar backup' or info['home'][0] != '/' or info['here'][0] != '/': raise bad
    except (tarfile.TarError, EOFError, KeyError, ValueError, TypeError, IndexError): raise bad
    except OSError as e: raise Oops(f'Could not read it: {e.strerror}')
    q = lambda p: json.dumps(p + '/')[1:-1]
    for name, data in files.items():
        if name == 'face': to = FACE
        else: k, rest = name.split('/', 1); to = PARTS[k] + '/' + rest
        if name.startswith('config/') and name.endswith('.json'): data = data.decode('utf8', 'replace').replace(q(info['here']), q(HERE)).replace(q(info['home']), q(HOME)).encode()
        os.makedirs(os.path.dirname(to), exist_ok=True)
        with open(to + '.part', 'wb') as o: o.write(data)
        os.replace(to + '.part', to)
    return len(files)

def back(f):
    """Restore, after keeping what is there now in backup/before-restore.glassbar."""
    import subprocess, sys
    os.makedirs(HERE + '/backup', exist_ok=True); save(HERE + '/backup/before-restore.glassbar'); n = load(f)
    try: p = json.load(open(CONF + '/config.json')).get('wallpaper')
    except (OSError, ValueError, AttributeError): p = None
    p = p if p and os.path.exists(p) else HERE + '/wallpaper.png'; q = ['xfconf-query', '-c', 'xfce4-desktop']
    try:
        for k in subprocess.run([*q, '-l'], capture_output=True, text=True).stdout.split():
            if k.endswith('/last-image'): subprocess.run([*q, '-p', k, '-s', p], capture_output=True)
        subprocess.run([sys.executable, HERE + '/look.py'], capture_output=True)
    except OSError: pass
    return n
