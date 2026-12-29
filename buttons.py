#!/usr/bin/env python3
"""The Glassbar window buttons, one drawing for every app. usage: buttons.py theme/xfwm4 [accent]"""
import os, re, sys
ACCENT = '#dd9ae6'; TW, TH, R = 26, 22, 7   # tile size and corner
GLYPH = {  # around 0,0. Edges land on half pixels so lines stay sharp
    'minimize': '<path d="M-4.5 0.5H4.5"/>',
    'maximize': '<rect x="-4.5" y="-4.5" width="9" height="9" rx="2"/>',
    'restore': '<rect x="-4.5" y="-2.5" width="7" height="7" rx="1.8"/><path d="M-1.5 -4.5H2.3A2.2 2.2 0 0 1 4.5 -2.3V1.5"/>',
    'close': '<path d="M-4 -4L4 4M4 -4L-4 4"/>'}
def tile(name, state='active', accent=ACCENT):
    """SVG shapes centred on 0,0. state: active, inactive, prelight, pressed"""
    fill, a, edge, fg = {'active': ('#fff', .09, .13, '#f0f0f0'), 'inactive': ('#fff', 0, 0, '#6e6e6e'), 'prelight': ('#fff', .22, .28, '#fff'), 'pressed': ('#fff', .14, .18, '#fff')}[state]
    if name == 'close' and state in ('prelight', 'pressed'): fill, a, edge, fg = accent, 1 if state == 'prelight' else .8, .35, '#1c121e'
    w = 1.7 if name == 'close' else 1.4
    return (f'<rect x="{-TW/2}" y="{-TH/2}" width="{TW}" height="{TH}" rx="{R}" fill="{fill}" fill-opacity="{a}"/>'
            f'<rect x="{-TW/2+.5}" y="{-TH/2+.5}" width="{TW-1}" height="{TH-1}" rx="{R-.5}" fill="none" stroke="#fff" stroke-opacity="{edge}"/>'
            f'<g fill="none" stroke="{fg}" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round">{GLYPH[name]}</g>')
def svg(name, state='active', accent=ACCENT):
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{TW}" height="{TH}" viewBox="{-TW/2} {-TH/2} {TW} {TH}">{tile(name, state, accent)}</svg>'

def theme(out, accent=ACCENT, w=32, h=32):
    def back(st):   # the title strip itself, so its top line runs through
        t = open(os.path.join(out, f"title-3-{'inactive' if st == 'inactive' else 'active'}.svg")).read()
        vb = re.search(r'viewBox="0 0 (\S+) (\S+)"', t); return f'<g transform="scale({w/float(vb[1])} {h/float(vb[2])})">{re.search(r"<svg[^>]*>(.*)</svg>", t, re.S)[1]}</g>'
    for f, n in (('hide', 'minimize'), ('maximize', 'maximize'), ('maximize-toggled', 'restore'), ('close', 'close')):
        for st in ('active', 'inactive', 'prelight', 'pressed'):
            with open(os.path.join(out, f'{f}-{st}.svg'), 'w') as o:
                o.write(f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">{back(st)}<g transform="translate({w/2} {h/2})">{tile(n, st, accent)}</g></svg>\n')
if __name__ == '__main__': theme(sys.argv[1], *sys.argv[2:3])
