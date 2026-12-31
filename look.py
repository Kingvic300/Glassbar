#!/usr/bin/env python3
"""Brings the accent colour to everything outside the main program: window buttons, notifications, lock screen, login screen. Run after a change."""
import os, re, subprocess, sys
sys.dont_write_bytecode = True
import conf, buttons, desk
H = os.path.expanduser('~'); G = conf.HERE; T = H + '/.themes/Glassbar'; A = conf.accent()
if os.path.isdir(T + '/xfwm4'): buttons.theme(T + '/xfwm4', A)
p = T + '/xfce-notify-4.0/gtk.css'
if os.path.exists(p):
    t = open(p).read(); n = re.sub(r'(button:hover \{ background: |progress \{ background: )#[0-9a-fA-F]{6}', lambda m: m[1] + A, t)
    if n != t: open(p, 'w').write(n)
os.makedirs(G + '/mine/login', exist_ok=True); open(G + '/mine/login/theme.conf', 'w').write(f'[General]\naccent={A}\nbackground=wallpaper.png\n')
subprocess.run([sys.executable, G + '/lock/build.py']); subprocess.run([sys.executable, G + '/appbuttons.py'], stdout=subprocess.DEVNULL)
if '--reload' in sys.argv and not desk.CINNAMON:   # xfwm4 only reads a theme again when its name changes
    q = lambda *a: subprocess.run(['xfconf-query', '-c', 'xfwm4', '-p', '/general/theme', *a], capture_output=True, text=True).stdout.strip()
    if q() == 'Glassbar': q('-s', 'Default'); q('-s', 'Glassbar')
