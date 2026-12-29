#!/usr/bin/env python3
"""Renders the dark folded-ribbon wallpaper. usage: wallpaper.py out.png [width height]"""
import sys, cairo, numpy as np
from PIL import Image, ImageFilter
out = sys.argv[1]; W, H = (int(sys.argv[2]), int(sys.argv[3])) if len(sys.argv) > 3 else (1920, 1080)
SS = 2; w, h = W*SS, H*SS; k = w/1600

def layer(fn):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h); c = cairo.Context(s); c.scale(k, h/900); fn(c); s.flush()
    return np.ndarray((h, w, 4), np.uint8, s.get_data())[:, :, 3].astype(np.float32)/255
def blur(a, r):
    q = 4 if r > 6 else 1
    im = Image.fromarray((np.clip(a, 0, 1)*65535).astype(np.uint16).astype(np.float32), 'F')
    if q > 1: im = im.resize((w//q, h//q), Image.BILINEAR)
    im = im.filter(ImageFilter.GaussianBlur(r*k/q)) if im.mode != 'F' else Image.fromarray(gauss(np.asarray(im), r*k/q), 'F')
    if q > 1: im = im.resize((w, h), Image.BICUBIC)
    return np.asarray(im)/65535
def gauss(a, s):
    n = max(1, int(s*3)); x = np.arange(-n, n+1); g = np.exp(-x*x/(2*s*s)); g /= g.sum()
    for ax in (0, 1):
        p = np.pad(a, [(n, n) if i == ax else (0, 0) for i in (0, 1)], mode='edge')
        cs = np.zeros_like(a)
        for i, v in enumerate(g):
            cs += v*(p[i:i+a.shape[0], :] if ax == 0 else p[:, i:i+a.shape[1]])
        a = cs
    return a

Y, X = np.mgrid[0:h, 0:w].astype(np.float32); X /= k; Y /= h/900
img = 0.012 + 0.085*np.exp(-(((X-640)/330)**2 + ((Y-330)/250)**2)) + 0.03*np.exp(-(((X-1150)/420)**2 + ((Y-120)/160)**2))

def path(*seg):
    def f(c):
        c.move_to(*seg[0])
        for s in seg[1:]:
            c.line_to(*s) if len(s) == 2 else c.curve_to(*s)
    return f
def fill(p): return layer(lambda c: (p(c), c.close_path(), c.set_source_rgba(1, 1, 1, 1), c.fill()))
def stroke(p, lw): return layer(lambda c: (p(c), c.set_source_rgba(1, 1, 1, 1), c.set_line_width(lw), c.set_line_cap(1), c.stroke()))
def put(mask, tone):
    global img
    img = img*(1-mask) + mask*tone
def rim(p, lw, val, shade=1.0, glow=.10):
    global img
    s = stroke(p, lw); img = img + s*val*shade + blur(s, 9)*glow*shade*4

# left fold
tip = [(-20, 655), (200, 585, 480, 490, 596, 463), (612, 459, 624, 462, 617, 474), (610, 486, 540, 535, 407, 634), (250, 750, 100, 850, -20, 940)]
inner = path(tip[0], *tip[1:], (-20, 655))
put(fill(inner), 0.006 + 0.05*np.exp(-((X-600)/60)**2))
# body under the left fold, lit toward its right side
body = path((617, 468), (640, 560, 670, 625, 727, 650), (560, 735, 300, 860, -20, 1000), (-20, 940), (100, 850, 250, 750, 407, 634), (540, 535, 610, 486, 617, 474))
ex = 617 + np.clip((Y-468)/182, 0, 1)**1.6*110   # x of the lit edge
d = np.exp(-(np.clip(ex-X, 0, 999)/20)**1.3)
put(fill(body), 0.008 + 0.50*d*np.clip((Y-480)/150, 0, 1)**1.2*np.clip((655-Y)/14, 0, 1))
# grey pocket between folds
pocket = path((617, 466), (690, 470), (780, 452), (786, 520, 800, 580, 824, 606), (727, 650), (670, 625, 640, 560, 617, 466))
put(fill(pocket)*np.clip((Y-452)/75, 0, 1), 0.17 - 0.08*np.clip((Y-470)/190, 0, 1) + 0.22*np.exp(-((X-(782+(Y-452)*.2))/9)**2))
# big ribbon: inside surface
top = [(772, 460), (760, 400, 800, 372, 880, 330), (1060, 236, 1290, 160, 1436, 163), (1500, 165, 1532, 184, 1520, 212), (1500, 256, 1430, 296, 1340, 342), (1150, 440, 930, 550, 727, 650)]
ins = path(*top, (824, 606), (800, 580, 786, 520, 772, 460))
sheen = 0.24*np.exp(-((X-1425)/42)**2)*np.clip((330-Y)/150, 0, 1) + 0.05*np.exp(-((X-1330)/90)**2)
fold = 0.13*np.exp(-((X-(792+(Y-450)*.27))/14)**2)*np.clip((Y-380)/90, 0, 1)
put(fill(ins), 0.010 + sheen + fold)
# big ribbon: outside surface falling right
outer = path((1522, 200), (1530, 300, 1550, 380, 1620, 455), (1620, 545), (1300, 640, 900, 770, 520, 890), (300, 960), (-20, 1000), (300, 860, 560, 735, 727, 650), (930, 550, 1150, 440, 1340, 342), (1430, 296, 1500, 256, 1522, 200))
edge = np.exp(-((X-(1524+np.clip(Y-200, 0, 999)**1.75*0.0051))/20)**2)*np.clip((Y-190)/40, 0, 1)
put(fill(outer), 0.007 + 0.42*edge*np.exp(-((Y-300)/150)**2) + 0.02*np.exp(-((X-1250)/260)**2))
low = path((-20, 1050), (520, 890), (900, 770, 1300, 640, 1620, 541), (1620, 920), (-20, 920))
put(fill(low), 0.005 + 0.018*np.exp(-(((X-1500)/260)**2 + ((Y-700)/140)**2)))
# rims
rim(path(*tip[:3]), 1.3, .62, np.clip(X/500, .15, 1))
rim(path((617, 474), (610, 486, 540, 535, 407, 634), (250, 750, 100, 850, -20, 940)), 1.7, .85, np.clip((X-60)/450, .1, 1))
rim(path((880, 330), (1060, 236, 1290, 160, 1436, 163), (1500, 165, 1532, 184, 1520, 212)), 1.4, .6, np.clip((X-840)/520, 0, 1))
rim(path((1522, 200), (1518, 218), (1500, 256, 1430, 296, 1340, 342), (1150, 440, 930, 550, 727, 650), (560, 735, 300, 860, -20, 1000)), 1.8, .85, .35+.65*np.exp(-((X-900)/420)**2))
rim(path((1522, 200), (1530, 300, 1550, 380, 1620, 455)), 1.3, .5, np.clip((470-Y)/250, 0, 1))
rim(path((520, 890), (900, 770, 1300, 640, 1620, 541)), 1.3, .55, np.clip((X-520)/700, .1, 1))

img = np.clip(img, 0, 1)
im = Image.fromarray((img*255).astype(np.float32), 'F').resize((W, H), Image.BOX)
a = np.asarray(im) + np.random.default_rng(3).normal(0, .7, (H, W))   # dither, stops banding
Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert('RGB').save(out)
