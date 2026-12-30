"""Looks on GitHub for a newer glassbar and puts it in place of this one. Own settings, pictures and the old desktop's backup are not touched."""
import io, os, shutil, subprocess, sys, tarfile, tempfile, urllib.request
HERE = os.path.dirname(os.path.realpath(__file__)); REPO = 'Kingvic300/Glassbar'
RAW = os.environ.get('GLASSBAR_RAW', f'https://raw.githubusercontent.com/{REPO}/main/'); TAR = os.environ.get('GLASSBAR_TAR', f'https://codeload.github.com/{REPO}/tar.gz/refs/heads/main')
class Oops(Exception): pass
def number(t): t = t.strip(); return int(t) if t.isdigit() and len(t) < 9 else 0
def here():
    try: return number(open(HERE + '/VERSION').read())
    except OSError: return 0
def there():
    """The newest version, or None without internet."""
    try:
        with urllib.request.urlopen(RAW + 'VERSION', timeout=8) as r: return number(r.read(20).decode('ascii', 'replace'))
    except (OSError, ValueError): return None
def fetch():
    """Load it, look at it, then copy it. The one before is kept in backup/before-update."""
    try:
        with urllib.request.urlopen(TAR, timeout=60) as r: b = r.read(60 << 20)
    except (OSError, ValueError): raise Oops('GitHub did not answer. Nothing changed.')
    with tempfile.TemporaryDirectory() as t:
        try:
            with tarfile.open(fileobj=io.BytesIO(b)) as z:
                for m in z.getmembers():
                    if not (m.isfile() or m.isdir()) or m.name.startswith('/') or '..' in m.name.split('/'): raise Oops('The download looks wrong. Nothing changed.')
                z.extractall(t, **({'filter': 'data'} if hasattr(tarfile, 'data_filter') else {}))
        except (tarfile.TarError, EOFError, OSError): raise Oops('The download is damaged. Nothing changed.')
        d = os.path.join(t, (os.listdir(t) or [''])[0]); f = d + '/VERSION'
        if not os.path.isfile(d + '/glassbar.py') or not os.path.isfile(f) or number(open(f).read()) <= here(): raise Oops('That is not a newer version. Nothing changed.')
        for n in os.listdir(d):
            if n.endswith('.py'):
                try: compile(open(d + '/' + n, encoding='utf8').read(), n, 'exec')
                except (SyntaxError, ValueError): raise Oops('The new version is broken. Nothing changed.')
        for n in ('mine', 'backup', '.git'): shutil.rmtree(d + '/' + n, ignore_errors=True)
        old = HERE + '/backup/before-update'; shutil.rmtree(old, ignore_errors=True); shutil.copytree(HERE, old, ignore=shutil.ignore_patterns('mine', 'backup', '__pycache__', '.git')); shutil.copytree(d, HERE, dirs_exist_ok=True)
    try: subprocess.run(['bash', HERE + '/keys.sh', '--new'], capture_output=True, timeout=30)   # shortcuts that came with it, never over one of yours
    except (OSError, subprocess.TimeoutExpired): pass
    return here()
def restart():
    """Close and start again, from outside."""
    subprocess.Popen(['sh', '-c', 'gapplication action org.glassbar.Shell quit; sleep 1.5; exec sh "$0"', HERE + '/run.sh'], start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
