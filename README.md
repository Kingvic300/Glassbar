# Glassbar

A black glass desktop for XFCE on X11: dock, start menu, search, quick settings, widgets, live window previews, clipboard history, emoji picker, plus matching login screen, lock screen and password prompts.

![Desktop with the start menu open](docs/img/start.png)

![Switching apps with live previews](docs/img/switch.png)

## Install

    git clone https://github.com/Kingvic300/Glassbar.git
    cd Glassbar
    ./install.sh

Step by step, with help when something is wrong: [setup guide](docs/SETUP.md).

It shows which packages it needs and asks before installing them. Your old settings are kept first.

Then open **Glassbar Settings** from the start menu: your picture (from a web link or a file), colour, glass, wallpaper, start button, icons, dock, widgets, login and lock screen.

Tested on Kali Linux with XFCE 4.20. The installer also knows the packages for Debian, Ubuntu, Fedora and Arch, but nobody has tried those yet. Reports are welcome.

## Needs

- XFCE on X11 (not Wayland), Python 3.9 or newer
- Login screen: SDDM with Qt 6. With another login manager everything else still works
- Lock screen: xfce4-screensaver. It is left alone when its version does not match

## Keys

Super: Start. Super+Space: search. Super+A: quick settings. Super+V: clipboard. Super+. : emoji. Super+N: notifications. Super+1 to 9: apps on the dock. Alt+Tab: windows. Super+/ shows them all.

## Remove

Glassbar Settings, "This desktop", "Put it back". Or: `bash ~/.local/share/glassbar/restore.sh`

If the lock screen ever makes trouble: Ctrl+Alt+F3, log in, `loginctl unlock-sessions`, then `sh ~/.local/share/glassbar/lock/install.sh --undo`.

## Privacy

Clipboard and notifications stay in memory only. The weather widget sends the city you type to open-meteo.com. A picture link is fetched from that site. Nothing else leaves the PC.

## License

GNU GPL version 3, see `LICENSE`. The window frames are GPL version 2, see below.

## Credits

The window frames in `theme/xfwm4` are changed from the Blacklight theme, which is based on Materia. They stay under the GNU GPL version 2, see `theme/COPYING`. The window buttons are new.
