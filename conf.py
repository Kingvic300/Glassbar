"""The settings file, read by every part of glassbar that runs on its own."""
import json, os, re
HERE = os.path.dirname(os.path.realpath(__file__))
CONFIG = os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config')
def load():
    try:
        with open(CONFIG + '/glassbar/config.json') as f: c = json.load(f)
        return c if isinstance(c, dict) else {}
    except (OSError, ValueError): return {}
def accent():
    a = load().get('accent'); return a.lower() if isinstance(a, str) and re.fullmatch('#[0-9a-fA-F]{6}', a) else '#dd9ae6'
def lighter(a, k=.27): return '#%02x%02x%02x' % tuple(round(v + (255 - v)*k) for v in (int(a[i:i+2], 16) for i in (1, 3, 5)))
def icons(): return load().get('icons') or 'Flat-Remix-Blue-Dark'
