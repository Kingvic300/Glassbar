# Setup guide

About ten minutes, from nothing to your own desktop.

## 1. Check your PC

Open a terminal and run:

    echo $XDG_CURRENT_DESKTOP $XDG_SESSION_TYPE

You need `XFCE` and `x11`.

- Another desktop? Install XFCE first (Debian and Ubuntu: `sudo apt install xfce4`), log out, and pick it at the login screen.
- `wayland`? Log out and pick the XFCE session that does not say Wayland.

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

## 3. Your picture

**Glassbar Settings**, "Your picture". Open it any time from the start menu: click your name.

1. Paste a web link and press **Get**, or press **Choose a file**, or drop a picture on the window.
2. Drag to move it, turn the wheel to zoom.
3. Press **Use this picture** and type your password.

The password is needed because the login screen belongs to the whole PC. Without it the picture still goes to the lock screen and the start menu.

Right-click a picture in the browser and copy its link for the best result. PNG, JPG, WebP, GIF and SVG work, up to 25 MB.

## 4. Your look

![Look](img/settings.png)

- **Colour**: pick a dot, or **+** for any colour
- **Glass**: darker or lighter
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

**Open saved passwords at login** stops the "Unlock Login Keyring" question on systems where the login does not do that already. The keyring must have the same password as your login.

## 7. Keys

| Keys | What |
|---|---|
| Super | Start |
| Super+Space | Search, also a calculator |
| Super+A | Quick settings |
| Super+V | Clipboard history |
| Super+. | Emoji |
| Super+N | Notifications |
| Super+1 to 9 | Apps on the dock |
| Alt+Tab | Switch apps, with live previews |
| Alt+` | Windows of the same app |
| Super+/ | All keys |

## Update

    cd Glassbar
    git pull
    ./install.sh

Your settings and picture stay.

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
