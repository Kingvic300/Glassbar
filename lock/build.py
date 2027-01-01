#!/usr/bin/env python3
"""Lock screen look for xfce4-screensaver, the same picture as the login screen (login/theme/Main.qml). Writes dialog.ui, and the CSS; the locker itself is untouched."""
import glob, os, re, shutil, subprocess, sys
D = os.path.dirname(os.path.realpath(__file__)); sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(D)); import conf; ACC, HOT = conf.accent(), conf.lighter(conf.accent()); m = conf.HERE + '/mine/login/blur.png'; BLUR = m if os.path.exists(m) else D + '/blur.png'; WALL = next(f for f in (os.path.dirname(m) + '/lock.jpg', os.path.dirname(m) + '/wallpaper.png', conf.HERE + '/wallpaper.png') if os.path.exists(f) or f.startswith(conf.HERE + '/wall'))
try: sw, sh = map(int, re.search(r'current (\d+) x (\d+)', subprocess.run(['xrandr', '--current'], capture_output=True, text=True).stdout).groups()); one = re.search(r' connected primary (\d+)x(\d+)', subprocess.run(['xrandr', '--current'], capture_output=True, text=True).stdout); sw, sh = map(int, one.groups()) if one else (sw, sh)
except (AttributeError, OSError): sw, sh = 1920, 1080
DIM = .24
s = max(.6, min(sw/1920, sh/1080)); S = lambda n: round(n*s)   # sizes and places are the ones of the login screen, at 1920 x 1080
FONTS = (os.environ.get('XDG_DATA_HOME') or os.path.expanduser('~/.local/share')) + '/fonts'
def font():
    """The locker knows one line only, "Tuesday, December 29   17:05". Our font shows it as 5:05. Without it the clock says 17:05."""
    try:
        f = FONTS + '/GlassbarClock.ttf'; d = open(D + '/clock.ttf', 'rb').read()
        if not os.path.exists(f) or open(f, 'rb').read() != d: os.makedirs(FONTS, exist_ok=True); open(f, 'wb').write(d); subprocess.run(['fc-cache', FONTS], capture_output=True)
        return 'Glassbar Clock' in subprocess.run(['fc-match', 'Glassbar Clock'], capture_output=True, text=True).stdout
    except OSError: return False
FONT = font()
def w(cls, id='', props='', kids='', name='', style='', pack=''):
    p = ''.join(f'<property name="{k}">{v}</property>' for k, v in (x.split('=', 1) for x in props.split('|') if x))
    n = f'<property name="name">{name}</property>' if name else ''; s = ''.join(f'<class name="{c}"/>' for c in style.split()); s = f'<style>{s}</style>' if s else ''
    a = ''.join(f'<property name="{k}">{v}</property>' for k, v in (x.split('=', 1) for x in pack.split('|') if x)); a = f'<packing>{a}</packing>' if a else ''
    return f'<object class="{cls}"' + (f' id="{id}"' if id else '') + f'>{n}{p}{kids}{s}</object>{a}'
def c(*k): return ''.join(f'<child>{x}</child>' for x in k)
def bind(prop, src, of, flags='sync-create'): return f'<property name="{prop}" bind-source="{src}" bind-property="{of}" bind-flags="{flags}"/>'
def over_(main, *k, id='', props=''): return w('GtkOverlay', id, 'visible=True|' + props, f'<child>{main}</child>' + ''.join(f'<child type="overlay">{x}</child>' for x in k))
V = 'visible=True'; img = lambda f, more='', kids='', props='': w('GtkImage', '', f'{V}|file={D}/{f}' + props, kids)
btn = lambda id, text: w('GtkButton', id, f'label={text}|{V}|can_focus=False|focus_on_click=False|can_default=True|use_underline=True', style='link')
def shrunk(name, px, *files):
    """A picture at its real size. The locker would show the user's at 80 px only"""
    try:
        from PIL import Image; Image.open(next(f for f in files if os.path.exists(f))).convert('RGBA').resize((S(px), S(px)), Image.LANCZOS).save(D + '/' + name); return D + '/' + name
    except (ImportError, OSError, StopIteration): return ''
MINE, THEME = os.path.dirname(m), os.path.dirname(D) + '/login/theme'; me = shrunk('face.png', 116, os.path.dirname(MINE) + '/avatar.png', os.path.expanduser('~/.face'), THEME + '/avatar.png')
stock = w('GtkImage', 'auth-face-image', f'{V}|halign=center|valign=center|pixel_size=80|icon_name=avatar-default' + ('|opacity=0' if me else ''), name='user_image')
face = w('GtkFrame', 'user_image_border', f'{V}|halign=center|shadow_type=none|width_request={S(156)}|height_request={S(156)}', c(over_(stock, *([w('GtkImage', '', f'{V}|file={me}')] if me else []))), 'user_image_border')
name = w('GtkLabel', 'auth-realname-label', f'{V}|label=%R|use_markup=True|xalign=0.5|ellipsize=end|margin_top={S(20)}|height_request={S(38)}', name='realname')
entry = w('GtkEntry', 'auth-prompt-entry', f'{V}|can_focus=True|hexpand=True|visibility=False|invisible_char=●|input_purpose=password|has_frame=False', name='prompt_entry')
hint = w('GtkLabel', 'glass-hint', f'no_show_all=True|label=Password|halign=start|margin_start={S(6)}', bind('visible', 'glass-typed', 'visible', 'sync-create|invert-boolean'), 'hint')
# glass-typed is the coloured disc under the arrow. It shows once something is typed, and the hint, the eye and the arrow follow it
disc = w('GtkBox', '', f'{V}|width_request={S(40)}|height_request={S(40)}', c(w('GtkBox', 'glass-typed', 'no_show_all=True|hexpand=True', bind('visible', 'auth-prompt-entry', 'text-length'), 'disc')), 'disc_off')
arrow = lambda f, flags: w('GtkImage', '', f'no_show_all=True|file={D}/{f}|hexpand=True', bind('visible', 'glass-typed', 'visible', flags))
go = over_(disc, w('GtkButton', 'auth-unlock-button', f'{V}|can_focus=True|focus_on_click=False|can_default=True|tooltip_text=Unlock', c(w('GtkBox', '', V, c(arrow('go.svg', 'sync-create'), arrow('go-light.svg', 'sync-create|invert-boolean')))), 'login_button'), props='valign=center|hexpand=False')
eye = w('GtkToggleButton', 'glass-eye', f'no_show_all=True|can_focus=False|focus_on_click=False|valign=center|relief=none|tooltip_text=Show password', bind('visible', 'glass-typed', 'visible') + bind('active', 'auth-prompt-entry', 'visibility', 'sync-create|bidirectional') + c(img('show.svg')), 'eye', 'mini')
kbd = w('GtkBox', 'auth-prompt-kbd-layout-indicator', f'{V}|valign=center')
field = w('GtkBox', 'field', f'{V}|width_request={S(380)}|height_request={S(52)}|spacing={S(4)}|margin_top={S(26)}', c(over_(entry, hint, props='hexpand=True|valign=center'), eye, go), 'field')
hid = 'no_show_all=True|wrap=True|xalign=0.5|justify=center|hexpand=True|label='
msgs = w('GtkBox', 'auth-prompt-box', f'{V}|hexpand=True|orientation=vertical|spacing=4', c(w('GtkLabel', 'status-message-label', hid, name='m1'), w('GtkLabel', 'auth-prompt-label', hid, name='m2'), w('GtkLabel', 'auth-capslock-label', hid + 'Caps Lock is on'), w('GtkLabel', 'auth-status-label', hid, name='m4')))
info = w('GtkInfoBar', 'greeter_infobar', f'no_show_all=True|margin_top={S(12)}', '<child internal-child="action_area"><object class="GtkButtonBox"/></child><child internal-child="content_area">' + w('GtkBox', 'infobar-content_area', '', c(msgs)) + '</child>', 'greeter_infobar')
H, Y = S(420), S(360); M = 2*Y - sh + H   # the locker puts this box in the middle. A margin moves the picture to where the login has it
login = w('GtkEventBox', 'login_window', f'{V}|margin_{"top" if M > 0 else "bottom"}={abs(M)}', c(w('GtkBox', 'login_box', f'{V}|orientation=vertical|halign=center|valign=center|height_request={H}', c(face, name, field, info), 'login_box')), 'login_window')
# Two mirrors of the locker's date and time line. The clock: see font(), or without it the end of the line (start is ellipsized, shrunk to nothing). The date hides its last 8 characters past the edge.
mirror = '<property name="label" bind-source="auth-date-time-label" bind-property="label" bind-flags="sync-create"/>'
plain = '<attributes><attribute name="weight" value="normal"/></attributes>'
light = lambda more='': f'<attributes><attribute name="weight" value="light"/>{more}</attributes>'
time = w('GtkLabel', 'clock_time', f'{V}|use_markup=True|halign=center', mirror + plain, 'clock_time') if FONT else w('GtkLabel', 'clock_time', f'{V}|use_markup=True|ellipsize=start|max_width_chars=1|width_request={S(256)}|xalign=1|halign=center', mirror + light('<attribute name="scale" value="0.01" start="0" end="15"/>'), 'clock_time')
date = w('GtkEventBox', 'clock_date_crop', f'{V}|halign=center', c(w('GtkLabel', 'clock_date', f'{V}|use_markup=True|xalign=0', mirror + plain, 'clock_date')), 'clock_date_crop')
# bottom strips, as on the login screen. Nothing in them takes the keyboard: typing must always reach the password field
pic = shrunk('logo.png', 26, MINE + '/logo.png', THEME + '/logo.png')
left = w('GtkBox', 'glass-left', f'{V}|spacing={S(10)}|height_request={S(46)}', c(*([w('GtkImage', '', f'{V}|file={pic}')] if pic else []), w('GtkLabel', '', f'{V}|label=Locked')), 'strip_left')
kb = w('GtkToggleButton', 'keyboard-toggle', 'can_focus=False|focus_on_click=False|no_show_all=True|valign=center|image=image1|relief=none|tooltip_text=Keyboard', style='mini')
back = w('GtkButton', 'auth-cancel-button', f'{V}|valign=center|can_focus=False|focus_on_click=False|can_default=True|tooltip_text=Back to the clock', c(img('back.svg')), style='mini')
right = w('GtkBox', 'auth-action-area', f'{V}|spacing={S(4)}|height_request={S(46)}', c(btn('auth-switch-button', '_Switch user'), btn('auth-logout-button', '_Log out'), kbd, kb, back), 'strip_right')
strips = w('GtkBox', 'glass-strips', f'{V}|valign=end|margin={S(8)}', c(left, w('GtkBox', '', f'{V}|hexpand=True'), right), 'strips')
over = w('GtkOverlay', 'lock-overlay', V, '<child>' + w('GtkImage', 'lock-image', f'{V}|opacity=0', pack='index=-1') + '</child><child type="overlay">' + w('GtkBox', 'glass-back', V, name='blurred') + '</child><child type="overlay">' + strips + '</child>', 'screen')
panel = w('GtkBox', 'lock-panel', f'{V}|orientation=vertical', c(w('GtkLabel', 'auth-date-time-label', 'visible=False|no_show_all=True|label=%s|use_markup=True'), time, date, w('GtkLabel', 'auth-hostname-label', 'visible=False|no_show_all=True|label=%h')), 'panel_window')
kbimg = w('GtkImage', 'image1', f'{V}|file={D}/keyboard.svg')
open(D + '/dialog.ui', 'w').write('<?xml version="1.0" encoding="UTF-8"?>\n<interface><requires lib="gtk+" version="3.20"/>\n' + '\n'.join((kbimg, login, over, panel)) + '\n</interface>\n')
open(D + '/dialog.css', 'w').write('')
os.makedirs(D + '/config/gtk-3.0', exist_ok=True)
shade = lambda a, f: f'linear-gradient(rgba(0,0,0,{a}), rgba(0,0,0,{a})), url("file://{f}")'
strip = f'border-radius: {S(16)}px; border: 1px solid rgba(255,255,255,.2); border-top-color: rgba(255,255,255,.36); background-image: linear-gradient(to bottom, rgba(255,255,255,.10), rgba(255,255,255,.02)), linear-gradient(rgba(5,5,6,.3), rgba(5,5,6,.3));'
open(D + '/config/gtk-3.0/gtk.css', 'w').write(f"""/* only xfce4-screensaver reads this folder */
* {{ font-family: "Open Sans"; text-shadow: none; -gtk-icon-shadow: none; color: #f7f7f7; }}
@keyframes show {{ from {{ opacity: 0; }} to {{ opacity: 1; }} }}
window, window.background, #blurred {{ background-color: #050505; background-size: cover; background-position: center; background-image: url("file://{WALL}"); }}
#blurred {{ background-image: {shade(DIM, BLUR)}; }} #screen {{ animation: show 420ms ease-out 1; }}
#login_window, #panel_window, #strips, #clock_date_crop, frame, frame > border {{ background: none; border: none; box-shadow: none; padding: 0; }}
#clock_time {{ font-family: {'"Glassbar Clock", ' if FONT else ''}"Open Sans"; font-size: {S(100)}px; margin-top: {S(60)}px; }}
#clock_date {{ font-size: {15.4*s:.1f}px; margin-top: {S(-2)}px; margin-right: {-51*s:.0f}px; color: rgba(255,255,255,.82); }}
#user_image_border {{ border: {S(3)}px solid {ACC}; border-radius: 999px; padding: {S(17)}px; background-color: rgba(255,255,255,.06); }}
#realname {{ font-size: {S(28)}px; font-weight: 600; }}
#field {{ background-color: rgba(255,255,255,.10); border: {max(1, round(1.5*s))}px solid {ACC}; border-radius: 999px; padding: 0 {S(5)}px 0 {S(20)}px; }}
#prompt_entry {{ background: none; border: none; box-shadow: none; outline: none; min-height: {S(40)}px; padding: 0; font-size: {S(16)}px; caret-color: {ACC}; }}
#hint {{ font-size: {S(16)}px; color: rgba(255,255,255,.55); }}
#prompt_entry selection {{ background-color: {ACC}; color: #111; }}
#prompt_entry:disabled {{ color: rgba(255,255,255,.55); }}
button {{ background: none; border: none; box-shadow: none; outline: none; padding: {S(8)}px {S(10)}px; min-height: 0; min-width: 0; border-radius: {S(8)}px; transition: background-color 120ms; }}
button:hover, button:checked, button:focus {{ background-color: rgba(255,255,255,.12); }}
#eye, #login_button {{ border-radius: 999px; }} #login_button {{ padding: 0; }}
#disc_off {{ background-color: rgba(255,255,255,.14); border-radius: 999px; }} #disc {{ background-color: {ACC}; border-radius: 999px; }}
#strip_left {{ {strip} padding: 0 {S(12)}px; }} #strip_right {{ {strip} padding: 0 {S(5)}px; }} #strip_left label {{ font-size: {S(13)}px; color: #f2f2f2; }}
button.link label {{ color: rgba(255,255,255,.8); font-size: {S(13)}px; }} button.link:hover label {{ color: #fff; }}
infobar, infobar > revealer > box, infobar box {{ background: none; border: none; box-shadow: none; padding: 0; }}
infobar label {{ font-size: {S(14)}px; color: rgba(255,255,255,.85); }} #m4 {{ color: #ff9a9a; }}
tooltip {{ background: #1b1b1d; border: 1px solid #3a3a3d; border-radius: 7px; }}
""")

def fits():
    """A lock screen that misses a part could lock people out. So our layout must hold every part this version of the locker has."""
    exe = next((f for d in ('/usr/libexec', '/usr/lib/xfce4-screensaver', '/usr/lib', '/usr/lib/xfce4', *glob.glob('/usr/lib/*-linux-gnu'), *glob.glob('/usr/lib/*-linux-gnu/xfce4*')) for f in [d + '/xfce4-screensaver-dialog'] if os.access(f, os.X_OK)), None)
    if not exe or not shutil.which('xfce4-screensaver'): return 'xfce4-screensaver is not installed'
    if not shutil.which('gresource'): return 'the gresource tool is missing, cannot check that the look fits'
    ui = subprocess.run(['gresource', 'extract', exe, '/org/xfce/screensaver/xfce4-screensaver-dialog.ui'], capture_output=True, text=True).stdout
    ids = lambda s: set(re.findall(r'<object [^>]*id="([^"]+)"', s)); have, need = ids(open(D + '/dialog.ui').read()), {i for i in ids(ui) if i.startswith(('auth-', 'lock-', 'greeter_', 'keyboard-', 'login_', 'status-'))}
    if len(need) < 10: return 'this version of xfce4-screensaver is built differently'
    return 'this version of xfce4-screensaver has other parts: ' + ', '.join(sorted(need - have)) if need - have else ''
if '--check' in sys.argv: sys.exit(fits() or None)
