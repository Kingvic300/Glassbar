#!/usr/bin/env python3
"""Lock screen look for xfce4-screensaver. Writes dialog.ui, and the CSS; the locker itself is untouched."""
import glob, os, re, shutil, subprocess, sys
D = os.path.dirname(os.path.realpath(__file__)); sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(D)); import conf; ACC, HOT = conf.accent(), conf.lighter(conf.accent()); m = conf.HERE + '/mine/login/blur.png'; BLUR = m if os.path.exists(m) else D + '/blur.png'; WALL = next(f for f in (os.path.dirname(m) + '/lock.jpg', os.path.dirname(m) + '/wallpaper.png', conf.HERE + '/wallpaper.png') if os.path.exists(f) or f.startswith(conf.HERE + '/wall'))
try: sw, sh = map(int, re.search(r'current (\d+) x (\d+)', subprocess.run(['xrandr', '--current'], capture_output=True, text=True).stdout).groups()); one = re.search(r' connected primary (\d+)x(\d+)', subprocess.run(['xrandr', '--current'], capture_output=True, text=True).stdout); sw, sh = map(int, one.groups()) if one else (sw, sh)
except (AttributeError, OSError): sw, sh = 1920, 1080
pw, ph = max(sw, sh*16/9), max(sh, sw*9/16); CARD_Y = sh/2 - 109   # the picture covers the screen. CARD_Y: where the card begins, so the blurred picture in it lines up with the sharp one behind
def w(cls, id='', props='', kids='', name='', style='', pack=''):
    p = ''.join(f'<property name="{k}">{v}</property>' for k, v in (x.split('=', 1) for x in props.split('|') if x))
    n = f'<property name="name">{name}</property>' if name else ''; s = ''.join(f'<class name="{c}"/>' for c in style.split()); s = f'<style>{s}</style>' if s else ''
    a = ''.join(f'<property name="{k}">{v}</property>' for k, v in (x.split('=', 1) for x in pack.split('|') if x)); a = f'<packing>{a}</packing>' if a else ''
    return f'<object class="{cls}"' + (f' id="{id}"' if id else '') + f'>{n}{p}{kids}{s}</object>{a}'
def c(*k): return ''.join(f'<child>{x}</child>' for x in k)
V = 'visible=True'
btn = lambda id, text: w('GtkButton', id, f'label={text}|{V}|focus_on_click=False|can_default=True|use_underline=True', style='link')
face = w('GtkFrame', 'user_image_border', f'{V}|halign=center|shadow_type=none', c(w('GtkImage', 'auth-face-image', f'{V}|width_request=80|height_request=80|pixel_size=80|icon_name=avatar-default', name='user_image')), 'user_image_border')
name = w('GtkLabel', 'auth-realname-label', f'{V}|label=%R|use_markup=True|xalign=0.5|ellipsize=end', name='realname')
entry = w('GtkEntry', 'auth-prompt-entry', f'{V}|can_focus=True|hexpand=True|visibility=False|invisible_char=●|placeholder_text=Password|input_purpose=password|has_frame=False', name='prompt_entry')
kb = w('GtkToggleButton', 'keyboard-toggle', 'can_focus=True|no_show_all=True|valign=center|image=image1|relief=none|tooltip_text=Keyboard', style='mini')
kbd = w('GtkBox', 'auth-prompt-kbd-layout-indicator', f'{V}|valign=center')
go = w('GtkButton', 'auth-unlock-button', f'{V}|can_focus=True|can_default=True|valign=center|tooltip_text=Unlock', c(w('GtkImage', '', f'{V}|file={D}/go.svg')), 'login_button')
field = w('GtkBox', 'field', f'{V}|width_request=380|spacing=4', c(entry, kb, kbd, go), 'field')
hid = 'no_show_all=True|wrap=True|xalign=0.5|hexpand=True|label='
msgs = w('GtkBox', 'auth-prompt-box', f'{V}|hexpand=True|orientation=vertical|spacing=4', c(w('GtkLabel', 'status-message-label', hid, name='m1'), w('GtkLabel', 'auth-prompt-label', hid, name='m2'), w('GtkLabel', 'auth-capslock-label', hid + 'Caps Lock is on'), w('GtkLabel', 'auth-status-label', hid, name='m4')))
info = w('GtkInfoBar', 'greeter_infobar', 'no_show_all=True', '<child internal-child="action_area"><object class="GtkButtonBox"/></child><child internal-child="content_area">' + w('GtkBox', 'infobar-content_area', '', c(msgs)) + '</child>', 'greeter_infobar')
acts = w('GtkBox', 'auth-action-area', f'{V}|halign=center|spacing=8', c(btn('auth-switch-button', '_Switch user'), btn('auth-logout-button', '_Log out'), btn('auth-cancel-button', '_Cancel')))
bbox = w('GtkFrame', 'buttonbox_frame', f'{V}|shadow_type=none', c(acts), 'buttonbox_frame')
login = w('GtkEventBox', 'login_window', f'{V}|margin_top=170', c(w('GtkBox', 'login_box', f'{V}|orientation=vertical|spacing=14|halign=center|valign=center|height_request=404', c(face, name, field, bbox, info), 'login_box')), 'login_window')
over = w('GtkOverlay', 'lock-overlay', V, '<child>' + w('GtkImage', 'lock-image', f'{V}|opacity=0', pack='index=-1') + '</child>', 'screen')
# The locker writes one fixed line, "Tuesday, December 29   11:05", into auth-date-time-label. Two mirrors of it are cropped:
# the clock keeps the end (start is ellipsized, shrunk to nothing), the date hides its last 8 characters past the edge.
mirror = '<property name="label" bind-source="auth-date-time-label" bind-property="label" bind-flags="sync-create"/>'
light = lambda more='': f'<attributes><attribute name="weight" value="light"/>{more}</attributes>'
time = w('GtkLabel', 'clock_time', f'{V}|use_markup=True|ellipsize=start|max_width_chars=1|width_request=256|height_request=138|xalign=1|halign=center', mirror + light('<attribute name="scale" value="0.01" start="0" end="15"/>'), 'clock_time')
date = w('GtkEventBox', 'clock_date_crop', f'{V}|halign=center', c(w('GtkLabel', 'clock_date', f'{V}|use_markup=True|xalign=0', mirror + '<attributes><attribute name="weight" value="normal"/></attributes>', 'clock_date')), 'clock_date_crop')
panel = w('GtkBox', 'lock-panel', f'{V}|orientation=vertical', c(w('GtkLabel', 'auth-date-time-label', 'visible=False|no_show_all=True|label=%s|use_markup=True'), time, date, w('GtkLabel', 'auth-hostname-label', 'visible=False|no_show_all=True|label=%h')), 'panel_window')
img = w('GtkImage', 'image1', f'{V}|file={D}/keyboard.svg')
open(D + '/dialog.ui', 'w').write('<?xml version="1.0" encoding="UTF-8"?>\n<interface><requires lib="gtk+" version="3.20"/>\n' + '\n'.join((img, login, over, panel)) + '\n</interface>\n')
open(D + '/dialog.css', 'w').write('')
os.makedirs(D + '/config/gtk-3.0', exist_ok=True)
open(D + '/config/gtk-3.0/gtk.css', 'w').write(f'''/* only xfce4-screensaver reads this folder */
* {{ font-family: "Open Sans"; text-shadow: none; -gtk-icon-shadow: none; color: #f7f7f7; }}
window, window.background {{ background-color: #050505; background-image: linear-gradient(rgba(0,0,0,.16), rgba(0,0,0,.16)), url("file://{WALL}"); background-size: cover; background-position: center; }}
#login_box {{ border-radius: 30px; padding: 34px 38px 26px 38px; border: 1px solid rgba(255,255,255,.26); border-top-color: rgba(255,255,255,.5); box-shadow: inset 0 0 0 1px rgba(255,255,255,.05);
  background-image: linear-gradient(to bottom, rgba(255,255,255,.12), rgba(255,255,255,.03) 90px, rgba(255,255,255,0) 140px), linear-gradient(rgba(5,5,6,.26), rgba(5,5,6,.26)), url("file://{BLUR}"); background-size: auto, auto, {pw:.0f}px {ph:.0f}px; background-position: 0 0, 0 0, 50% {-(CARD_Y + (ph - sh)/2):.0f}px; background-repeat: no-repeat; }}
#login_window, #panel_window, frame, frame > border {{ background: none; border: none; box-shadow: none; padding: 0; }}
#clock_time {{ font-size: 100px; margin-top: 36px; }}
#clock_date_crop {{ background: none; }} #clock_date {{ font-size: 17px; margin-right: -56px; color: rgba(255,255,255,.85); }}
#user_image_border {{ border: 3px solid {ACC}; border-radius: 999px; padding: 20px; background-color: rgba(255,255,255,.06); }}
#realname {{ font-size: 28px; font-weight: 600; }}
#field {{ background-color: rgba(255,255,255,.10); border: 1px solid {ACC}; border-radius: 999px; padding: 5px 6px 5px 20px; }}
#prompt_entry {{ background: none; border: none; box-shadow: none; outline: none; min-height: 40px; padding: 0; font-size: 16px; caret-color: {ACC}; }}
#prompt_entry selection {{ background-color: {ACC}; color: #111; }}
#prompt_entry:disabled {{ color: rgba(255,255,255,.55); }}
button {{ background: none; border: none; box-shadow: none; outline: none; padding: 7px; min-height: 0; min-width: 0; border-radius: 999px; transition: background-color 120ms; }}
button:hover, button:checked, button:focus {{ background-color: rgba(255,255,255,.12); }}
#login_button {{ background-color: {ACC}; min-width: 40px; min-height: 40px; padding: 0; }}
#login_button:hover, #login_button:focus {{ background-color: {HOT}; }} #login_button:disabled {{ background-color: rgba(255,255,255,.14); }}
#auth-action-area button, button.link {{ padding: 7px 16px; }} button.link label {{ color: rgba(255,255,255,.75); font-size: 13px; }} button.link:hover label {{ color: #fff; }}
infobar, infobar > revealer > box, infobar box {{ background: none; border: none; box-shadow: none; padding: 0; }}
infobar label {{ font-size: 14px; color: rgba(255,255,255,.88); }} #m4 {{ color: #ff9a9a; }}
tooltip {{ background: #1b1b1d; border: 1px solid #3a3a3d; border-radius: 7px; }}
''')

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
