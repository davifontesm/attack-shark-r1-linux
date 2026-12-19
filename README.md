# Attack Shark R1 for Linux

An unofficial desktop configurator for the **Attack Shark R1** wireless mouse on Linux — GTK 4 / libadwaita, dark theme,
English and Portuguese (BR). There is no official Linux app, so the protocol was reverse-engineered by running the
official Windows app under Wine against a real mouse and by reading the app itself. Everything the official app can
do for the R1 is here, and it was tested on real hardware.

> Not affiliated with Attack Shark. Use at your own risk: this writes to your mouse (it only uses the same configuration
> reports the official app uses, nothing touches the firmware).

## Features

* **Buttons** 4, 5, 6 (1–3 are locked, as in the official app): clicks, back/forward, double click, Fire key, Easy Aim,
  scroll (including sideways), DPI cycle/+/−, media keys, browser keys, calculator, e-mail, **keyboard shortcuts**, **macros**
* **Macros:** record keys *and* mouse clicks with real timing; repeat N times / until a key is pressed / while held
* **DPI:** 6 stages, 50–18000 in steps of 50, pick the active stage
* **Polling rate** 125 / 250 / 500 / 1000 Hz, **button debounce** 4–50 ms, **Ripple Control**, **Angle Snap**
* **Power:** sleep (0.5–30 min) and deep sleep (1–60 min) timers, **battery level and charging state**
* **Profiles** saved on your computer, with import/export (JSON)
* Works over the **2.4 GHz receiver** *and* over the **USB cable** (switches automatically)
* English (default) / Português (menu ⋮ → Language)

## Install

Requirements: Python 3, GTK 4, libadwaita and PyGObject.

```bash
# Fedora
sudo dnf install python3-gobject python3-cairo gtk4 libadwaita
# Debian / Ubuntu
sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-4.0 gir1.2-adw-1
# Arch
sudo pacman -S python-gobject python-cairo gtk4 libadwaita

git clone https://github.com/davifontesm/attack-shark-r1-linux
cd attack-shark-r1-linux
./install.sh
```

`install.sh` installs the app for your user (`~/.local/share/attack-shark-r1`, a menu entry and the `attack-shark-r1` command)
and, once, with `sudo`, the udev rule `data/70-attack-shark.rules`. That rule gives the logged-in user access to the
mouse's **configuration interface only** (interface 2 of `1d57:fa60` and `1d57:fa61`); the mouse and keyboard
interfaces are not touched. Replug the receiver if the app says it has no permission.

To try it without installing, run `./attack-shark-r1` from the repository. Remove everything with `./uninstall.sh`.

### Notes

* **The mouse sleeps.** The receiver can only talk to the mouse while it is awake. Move the mouse; pending changes are
  applied when it wakes up.
* **KDE and others:** it is a GTK/libadwaita app, so it keeps its own dark look anywhere. Not tested outside GNOME.
* Profiles, macros and the language are stored in `~/.config/attack-shark-r1/`.
* **Mouse picture:** `r1/assets/r1_preto.png` is a darkened version of the R1 render that ships with the official Attack Shark
  app (badges removed). The artwork belongs to Attack Shark; it is included only to show the mouse in this unofficial
  tool. If you are the rights holder and want it removed, open an issue. Delete or replace the file and the app falls back
  to a vector silhouette.

## Tested on real hardware

Config read/write with read-back verification (receiver and cable), DPI, polling, debounce, ripple, angle snap, sleep
timers, button actions, shortcuts, macros (repeat-N, hold, mouse-click events), browser-forward, media keys, battery and
charging status. Known gaps: the effect of **Easy Aim** was not measured (the official app accepts the code), and the
**Fire** key behaved as a held left click with no auto-repeat.

Only the R1 (`1d57:fa60` receiver / `1d57:fa61` cable) was tested. Other Attack Shark models use the same architecture
but different offsets — see `DEVELOPERS.md`.

## For developers

[`DEVELOPERS.md`](DEVELOPERS.md) documents the whole protocol (reports, the 128-byte config dump, checksums, button action
codes, macro format, battery/status report), the Wine + `LD_PRELOAD` workflow used to capture the official app, how to read the
action tables straight from its executable, and what is still unknown. Contributions with captures from other models are welcome.

## License

GPL-3.0-or-later — see [LICENSE](LICENSE). *(The file is the standard GPL v3 text.)*
