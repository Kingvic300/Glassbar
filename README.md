# Glassbar

A glass desktop for XFCE, Cinnamon, GNOME, KDE Plasma, MATE, LXQt and Budgie on X11: dock, start menu, search, quick settings, widgets, live window previews, calendar with reminders, focus timer, screenshots, text from the screen, GIFs and recording, voice typing, text shortcuts, exams, study mode, screen time, heat care, notifications, song lyrics, night light, saved window layouts, clipboard history, emoji picker, search inside files, class timetable, memory and battery care, Bluetooth and Wi-Fi without extra windows, phone link, plus matching login screen, lock screen and password prompts.

![Desktop with widgets](docs/img/desktop.jpg)

![Notifications with buttons](docs/img/notifications.jpg)

![Start menu](docs/img/start.jpg)

![All windows and desktops](docs/img/overview.jpg)

![Switching apps with live previews](docs/img/switch.jpg)

## Install

    git clone https://github.com/Kingvic300/Glassbar.git
    cd Glassbar
    ./install.sh

Step by step, with help when something is wrong: [setup guide](docs/SETUP.md).

It shows which packages it needs and asks before installing them. Your old settings are kept first.

Then open **Glassbar Settings** from the start menu: your picture (from a web link or a file), colour, glass, wallpaper, start button, icons, dock, widgets, login and lock screen.

Tested on Kali Linux with XFCE 4.20, and on Ubuntu 24.04 with Cinnamon 6.0. **GNOME, KDE Plasma, MATE, LXQt and Budgie are new and not tested on a real desktop yet.** Your old panels and shortcuts are kept first, `bash ~/.local/share/glassbar/restore.sh` brings them back. The installer also knows the packages for Debian, Ubuntu, Fedora and Arch, but nobody has tried those yet. Reports are welcome.

## Needs

- X11, not Wayland, with XFCE, Cinnamon, GNOME, KDE Plasma, MATE, LXQt or Budgie. Python 3.9 or newer
- GNOME 50 and Budgie 10.10 have no X11 session any more. There, install XFCE, Cinnamon or MATE beside it
- Login screen: SDDM with Qt 6. With another login manager everything else still works
- Lock screen: on XFCE, xfce4-screensaver, with the same look as the login screen. It is left alone when its version does not match
- Outside XFCE some things stay the desktop's own: see the [setup guide](docs/SETUP.md#your-desktop)

## Keys

Super: Start. Super+Space: search. Super+A: quick settings. Super+M: memory. Super+Shift+M: heat. Super+U: screen time and data. Super+C: timetable and exams. Super+H, held: speak instead of typing. Super+Shift+V: text shortcuts. Super+Shift+S: study mode. Super+V: clipboard. Super+. : emoji. Super+N: notifications. Super+1 to 9: apps on the dock. Super+B: backgrounds. Super+Z: window tiles, or drag a window to the top edge. Alt+Tab: windows. Super+Tab: all windows. Super+S: saved layouts. Print: picture of the screen. Super+Shift+R: record it. Super+Shift+F: focus timer. Space on a file in Thunar, or a right-click in Nemo: quick look. Super+/ shows them all.

## Screen, study and everyday tools

- **Screen (Print):** picture, video or GIF, copy the words out of anything you see, copy a colour, pin a picture on top.
- **Heat (Super+Shift+M):** the busiest apps, "Slow down" holds one to a single core, cool mode calms the whole PC.
- **Exams and deadlines:** type `Exam MTH 201 14 Jan 9:00 LT1` into the timetable. Countdown on the desktop, a word a week and a day before.
- **Study mode (Super+Shift+S):** quiet notifications, focus timer, your saved layout named Study, and your music.
- **Screen time and data (Super+U):** per app, today, 7 days, this month.
- **Text shortcuts (Super+Shift+V):** type `;mail` and your address appears.
- **Voice typing (hold Super+H):** English, works without internet after the first setup.
- **Currency:** `50 usd to ngn` in the search. Rates by [ExchangeRate-API](https://www.exchangerate-api.com).

Copying words needs `tesseract-ocr`, voice typing needs `whisper.cpp`. Glassbar offers to install both the first time you use them.

## Phone

The phone card has two links. Use one or both.

- **[KDE Connect](https://kdeconnect.kde.org), Android and iPhone, over Wi-Fi.** Glassbar offers to install it on the PC. Files, text, links and the clipboard go across, and you can ring the phone. If you allow it in the card's menu, the phone can lock, sleep, mute or play music on the PC. Android also gives battery, signal, notifications with replies, music control, its files and text messages.
- **Bluetooth, iPhone only.** Notifications, calls to answer or decline, battery and music control. Nothing to install on the phone. The link comes back by itself when the phone is near.

An iPhone pauses the KDE Connect app when you leave it, so files need the app open. The Bluetooth link does not need any app. Your notifications stay in memory and are never written to disk.

## Remove

Glassbar Settings, "This desktop", "Put it back". Or: `bash ~/.local/share/glassbar/restore.sh`

If the lock screen ever makes trouble: Ctrl+Alt+F3, log in, `loginctl unlock-sessions`, then `sh ~/.local/share/glassbar/lock/install.sh --undo`.

## Privacy

Clipboard and notifications stay in memory only. The weather widget sends the city you type to open-meteo.com. A picture link is fetched from that site. Screen time, data use, text shortcuts and exams are kept in `~/.config/glassbar` on this PC and never sent. Text shortcuts listen to the keyboard only while you have at least one; they remember the letters since the last `;` and write nothing down. Voice typing works on this PC, the recording is deleted right after; the speech model comes once from huggingface.co. A sum like `50 usd to ngn` gets the rates of the day from open.er-api.com, not your sum. Lyrics are off at first; when on, song and artist go to lrclib.net. Search reads your documents into a list that stays in `~/.cache/glassbar`; switch it off under Extras. Once a day glassbar asks GitHub for the newest version number; switch it off under "This desktop". Nothing else leaves the PC.

## License

GNU GPL version 3, see `LICENSE`. The clock font `lock/clock.ttf` is made from Open Sans Light, Copyright 2020 The Open Sans Project Authors, under the [SIL Open Font License 1.1](https://openfontlicense.org). The window frames are GPL version 2, see below.

## Credits

The window frames in `theme/xfwm4` are changed from the Blacklight theme, which is based on Materia. They stay under the GNU GPL version 2, see `theme/COPYING`. The window buttons are new.
