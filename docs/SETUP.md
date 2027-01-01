# Setup guide

About ten minutes, from nothing to your own desktop.

## 1. Check your PC

Open a terminal and run:

    echo $XDG_CURRENT_DESKTOP $XDG_SESSION_TYPE

You need `x11`, and one of `XFCE`, `X-Cinnamon`, `GNOME`, `KDE`, `MATE`, `LXQt` or `Budgie`.

- `wayland`? Log out and pick the session that says X11 or Xorg at the login screen: "Ubuntu on Xorg", "GNOME on Xorg", "Plasma (X11)". Some systems have it as an extra package: `plasma-session-x11` on Debian and Ubuntu, `plasma-workspace-x11` on Fedora.
- No such session? GNOME 50 and Budgie 10.10 dropped X11. Glassbar cannot run there. Install XFCE beside it (Debian and Ubuntu: `sudo apt install xfce4`), log out, and pick it at the login screen.

## 2. Install

    git clone https://github.com/Kingvic300/Glassbar.git
    cd Glassbar
    ./install.sh

Run it as yourself, without `sudo`. It then:

1. shows the packages it needs and asks before installing them
2. keeps a copy of your panel, shortcuts and look
3. puts everything in `~/.local/share/glassbar` and starts it
4. opens **Glassbar Settings**

Log out and in once. The lock screen and the password prompts change at that point.

### Your desktop

GNOME, Budgie, KDE Plasma, MATE and LXQt are new and not tested on a real desktop yet. If something goes wrong, `bash ~/.local/share/glassbar/restore.sh` puts your old desktop back. Please report it.

The same steps everywhere. Outside XFCE the lock screen, the password prompts and the window frames stay the desktop's own, and quick look sits in the right-click menu of the file manager. "Put it back" brings the old panels and shortcuts back.

| | Old panels | Notifications | App tray icons |
|---|---|---|---|
| **GNOME** | The top bar goes away after you log out and in once. Ubuntu Dock, Dash to Dock and Dash to Panel are switched off | GNOME shows the pop-ups, glassbar collects them | Right-click the first button of the strip at the bottom right: the top bar comes out |
| **Budgie** | They hide until the mouse touches their edge | Budgie shows them, glassbar collects them | On the Budgie panel |
| **KDE Plasma** | Taken away, and one small panel for the tray | Plasma shows them, glassbar collects them | Right-click the first button |
| **MATE** | Taken away, and one small panel for the tray | Glassbar shows them, after you log out and in once | Right-click the first button |
| **LXQt** | The same | Glassbar shows them, after you log out and in once | Right-click the first button |

- On these five, glassbar listens for its keys itself, so they are not in the keyboard settings of the desktop
- LXQt needs `picom` for see-through windows, the installer adds it

### Cinnamon

On Linux Mint for example. What is different there:

- Your panels are switched off, not deleted, and come back with "Put it back". The tray icons of your apps sit on a small panel at the top: right-click the first button of the strip on the bottom right to show it
- Cinnamon shows the notification pop-ups, glassbar collects them on its card
- The lock screen, the password prompts and the window frames stay Cinnamon's own
- Quick look is in the right-click menu of Nemo, not on Space
- Super+Up and Super+Down give the upper and lower half. Super+/ shows the other keys

## 3. Your picture and name

**Glassbar Settings**, "Your picture". Your name is changed there too, under the picture. Open it any time from the start menu: click your name.

1. Paste a web link and press **Get**, or press **Choose a file**, or drop a picture on the window.
2. Drag to move it, turn the wheel to zoom.
3. Press **Use this picture** and type your password.

The password is needed because the login screen belongs to the whole PC. Without it the picture still goes to the lock screen and the start menu.

Right-click a picture in the browser and copy its link for the best result. PNG, JPG, WebP, GIF and SVG work, up to 25 MB.

## 4. Your look

![Look](img/settings.jpg)

- **Colour**: pick a dot, or **+** for any colour
- **Glass**: from black to see-through
- **Wallpaper**: the lock and login screens get it too
- **Start button**: any picture or logo
- **Icons**: any icon theme on your PC

Changes show at once. The login screen needs one more step, see 6.

## 5. Dock and widgets

- Pin an app: right-click it in the start menu or on the dock
- Move icons: hold and drag
- Move a widget: drag it. Switch widgets on and off in Settings
- Weather: type your city into the widget

## 6. Login screen

"Login and lock", **Turn on**. After a new colour or wallpaper the button says **Update**.

This needs SDDM with Qt 6. The page tells you which login manager you have. With another one, such as LightDM, everything else still works.

**Lock screen** looks the same as the login screen: big clock first, then the password field. The big clock needs your password once, because xfce4-screensaver only starts programs from its own system folder. **Turn on** or **Update** for the login screen puts it there too. Without it the locked screen is black until you press a key.

**Open saved passwords at login** stops the "Unlock Login Keyring" question on systems where the login does not do that already. The keyring must have the same password as your login.

## 7. Keys

| Keys | What |
|---|---|
| Super | Start |
| Super+Space | Search, also a calculator |
| Super+A | Quick settings |
| Super+M | Memory: the heaviest apps, each with a close button |
| Super+Shift+M | Heat: the busiest apps, slow one down, cool mode |
| Super+U | Screen time and data |
| Super+Shift+S | Study mode on and off |
| Super+H, held | Speak instead of typing. A short tap keeps listening until the next tap |
| Super+Shift+V | Text shortcuts |
| Super+C | Timetable, exams and deadlines |
| Super+V | Clipboard history |
| Super+. | Emoji |
| Super+N | Notifications |
| Super+1 to 9 | Apps on the dock |
| Super+Tab | All windows, with the workspaces on top |
| Print | Picture of the screen: draw a box or click a window, it is saved and copied at once. E first: draw on it or blur parts before saving. T: copy the words. C: copy a colour. V: video. Print again: whole screen. Esc: stop |
| Super+Shift+R | Record the screen: draw a box and it starts. G first: a GIF. The same key or Print ends it |
| Super+Shift+F | Start or pause the focus timer |
| Super+B | Backgrounds: add pictures, switch, or let them change by themselves |
| Super+Shift+B | Next background |
| Super+Z | Tiles: pick a place for the window |
| Super+Shift+Z | Tile all windows |
| Super+S | Saved layouts: keep the open apps and their places, bring them back with one click |
| Space, in Thunar | Quick look at a file. Works after the next login. In other file managers: right-click, "Quick look" |
| Super+Left, Super+Right | Half of the screen |
| Alt+Tab | Switch apps, with live previews |
| Alt+` | Windows of the same app |
| Super+/ | All keys |

## 8. More

- **Events and reminders:** click the clock, pick a day, type "Lunch 13:00" or "Gym every week 18:00". Click an event to change its reminder
- **Tasks with a time:** type "Call home tomorrow 6pm" in the to-do widget. Right-click a task for more
- **Focus timer:** in the calendar card, or right-click a task
- **Volume per app:** quick settings, the list button beside the volume
- **Extras** in the settings: night light by the sun, lyrics, quick look, hot corners, top edge (rest the mouse there to see all windows and desktops)
- **Notifications**: on XFCE, MATE and LXQt glassbar shows them after you log out and in once. Right-click a pop-up to silence its app. Place and seconds are under Extras. If glassbar does not run, the program from before shows them
- Recording needs `ffmpeg`; PDF pages in quick look need `poppler-utils`

## 9. Everyday help

- **Bluetooth and Wi-Fi:** Super+A, then the small arrow on the tile. Click headphones to connect, their charge shows next to the name. A new Wi-Fi asks for its password right there.
- **Search inside files:** Super+Space and a word from a PDF, document or note. The first list takes a few minutes in the background.
- **Timetable:** Super+C. Type `MTH 201 Mon Wed 10-12 LT1` and press Enter. You get a word 20 minutes before, and the desktop clock counts down. Switch on Holidays to stop it.
- **Exams and deadlines:** type `Exam MTH 201 14 Jan 9:00 LT1` or `CSC essay due 20 Jan` into the timetable. Click one below the week to change or remove it.
- **Study mode:** save a layout named Study with Super+S, and study mode opens it. Music can be switched off under Extras.
- **Memory:** Super+M, or click the System widget. You also get a warning before the PC gets slow.
- **Battery:** a word at 20% and 10%, and saver mode until you plug in. If your laptop can stop charging early, the battery card has a switch for it.
- **Phone:** Super+A, Phone. It guides you through linking with KDE Connect. For iPhone notifications, choose Set up in the same card, then on the iPhone open Settings, Bluetooth and tap the name of the PC. Compare the code, tap Pair and allow notifications.
- **Backup:** Glassbar Settings, This desktop. One file with settings, wallpapers, layouts, tasks, events and timetable. Keep it private.

## Update

Glassbar Settings, This desktop, **Update**. It looks at GitHub once a day and tells you when there is a new version. Your settings and pictures stay.

By hand: `git pull` in the Glassbar folder, then `./install.sh`.

## Remove

Glassbar Settings, "This desktop", **Put it back**. Your old panel, shortcuts and look return. Log out and in once. Or in a terminal:

    bash ~/.local/share/glassbar/restore.sh

## When something is wrong

**The dock is gone.** Start it by hand and read what it says:

    python3 ~/.local/share/glassbar/glassbar.py

**A tap on Super does nothing.** That needs the `xcape` package. Install it and run `./install.sh` again. Alt+F1 always opens Start.

**The lock screen makes trouble.** Press Ctrl+Alt+F3, log in, and run:

    loginctl unlock-sessions
    sh ~/.local/share/glassbar/lock/install.sh --undo

**The login screen makes trouble.** Press Ctrl+Alt+F3, log in, and run:

    sudo sh ~/.local/share/glassbar/login/install.sh --undo
    sudo reboot

**Something else.** Open an issue. Say which system you use, and what the first command above prints.
