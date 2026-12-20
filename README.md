# Attack Shark R1 for Linux

An unofficial desktop configurator for the **Attack Shark R1** wireless mouse on Linux — GTK 4 / libadwaita, dark theme,
English and Portuguese (BR). There is no official Linux app, so the protocol was reverse-engineered by running the
official Windows app under Wine against a real mouse and by reading the app itself. It covers what the official app offers for
the R1 (except the LED options, which the official app hides for this model), and it was tested on real hardware.

<p align="center">
  <img src="docs/screenshots/buttons.png" width="49%" alt="Button assignment">
  <img src="docs/screenshots/dpi.png" width="49%" alt="DPI stages">
</p>

> Not affiliated with Attack Shark; "Attack Shark" and "R1" are their names. Use at your own risk: the app writes to your
> mouse, using only the same configuration packets the official app sends (it never touches the firmware).

## Features

* **Buttons** 4, 5, 6 (1–3 are locked, as in the official app): clicks, back/forward, double click, Fire key, Easy Aim,
  scroll (including sideways), DPI cycle/+/−, media keys, browser keys, calculator, e-mail, **keyboard shortcuts**, **macros**
* **Macros:** record keys *and* mouse clicks with real timing; repeat N times / until a key is pressed / while held
* **DPI:** 6 stages, 50–18000 in steps of 50, pick the active stage
* **Polling rate** 125 / 250 / 500 / 1000 Hz, **button debounce** 4–50 ms, **Ripple Control**, **Angle Snap**
* **Power:** sleep (0.5–30 min) and deep sleep (1–60 min) timers, **battery level and charging state**
* **Profiles** saved on your computer, with import/export (JSON)
* **Changes are written by themselves**, about half a second after you make them (no Apply button), and only while the
  mouse is connected and awake: otherwise the controls are locked, so nothing is kept to be written later
* Works over the **2.4 GHz receiver**, the **USB cable** and **Bluetooth** (it switches automatically)
* English (default) / Português (menu ⋮ → Language)

### What works in each connection mode

| | 2.4 GHz receiver | USB cable | Bluetooth |
|---|---|---|---|
| Read the current settings | ✔ | ✔ | ✔ |
| Buttons, DPI, debounce, ripple, angle snap, sleep timers | ✔ | ✔ | ✔ |
| Polling rate | ✔ | ✔ | ✘ (does not exist in this mode, also in the official app) |
| Macros | ✔ | ✔ | ✘ (not tested yet) |
| Battery | ✔ | ✔ (+ charging state) | ✔ |

The app picks the cable first, then Bluetooth, then the receiver. The mouse has a mode switch; only one mode is active at a time.

## Install

Requirements: Python 3, GTK 4, libadwaita and PyGObject. For Bluetooth you also need BlueZ (the normal Linux Bluetooth
stack) with the mouse paired and connected in your system's Bluetooth settings.

```bash
# Fedora
sudo dnf install python3-gobject python3-cairo gtk4 libadwaita
# Debian / Ubuntu  (package names given from memory, not tested)
sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-4.0 gir1.2-adw-1
# Arch             (package names given from memory, not tested)
sudo pacman -S python-gobject python-cairo gtk4 libadwaita

git clone https://github.com/davifontesm/attack-shark-r1-linux
cd attack-shark-r1-linux
./install.sh
```

`install.sh` installs the app for your user (`~/.local/share/attack-shark-r1`, a menu entry and the `attack-shark-r1` command)
and, once, with `sudo`, the udev rule `data/70-attack-shark.rules`. That rule gives the logged-in user access to the
mouse's **configuration interface only** (interface 2 of `1d57:fa60` and `1d57:fa61`); the mouse and keyboard
interfaces are not touched. Replug the receiver if the app says it has no permission. Bluetooth does **not** need the rule.

To try it without installing, run `./attack-shark-r1` from the repository. Remove everything with `./uninstall.sh`
(it keeps your profiles and macros in `~/.config/attack-shark-r1/`).

Tested on Fedora (GNOME, Wayland) with Python 3.15 and BlueZ. It is a GTK/libadwaita app, so it keeps its own dark look on
other desktops (for example KDE); other desktops and distributions have not been tested.

### Notes

* **The mouse sleeps.** The receiver can only talk to the mouse while it is awake, so the settings are locked while it
  sleeps. Move the mouse and they unlock, showing the settings read from the mouse. Over Bluetooth the connection drops
  when the mouse sleeps, and the polling rate and macros stay locked (they cannot be written in that mode).
* **Battery.** The receiver reports the level as a number from 0 to 10 and the app shows it as a percentage. Only "full"
  (10 = 100 %) has been observed so far, so intermediate values are an inference; over Bluetooth the system's own percentage is exact.
* Profiles, macros and the language are stored in `~/.config/attack-shark-r1/`.
* **Mouse picture:** `r1/assets/r1_preto.png` is a darkened version of the R1 render that ships with the official Attack Shark
  app (badges removed). The artwork belongs to Attack Shark; it is included only to show the mouse in this unofficial
  tool. If you are the rights holder and want it removed, open an issue. Delete or replace the file and the app falls back
  to a vector silhouette.

## Troubleshooting

| Symptom | What to check |
|---|---|
| "● No access permission" | Run `./install.sh` again (it installs the udev rule) and unplug/replug the receiver. The rule uses `uaccess`, so it needs a local desktop login (not SSH). |
| "● Receiver not found" | `lsusb \| grep 1d57` should list `1d57:fa60`. Plug the receiver in and turn the mouse to 2.4G. |
| "● Mouse asleep — move it" | Move or click the mouse; the settings unlock when it wakes. |
| Everything is greyed out | The mouse is not connected or is asleep: settings can only be changed with it connected and awake. |
| Status says Bluetooth but nothing loads | The mouse must be *connected* (not only paired) in your Bluetooth settings, and `bluetoothd` must be running. Its name is `R1mouse1` or `R1mouse2`. |
| Battery shows "—" | The app got no status report in the last 15 s (for example the receiver while the mouse is on Bluetooth or on the cable). |
| Changes do not stick | The app reads the settings back after writing; if it cannot confirm, it says so. Wake the mouse and change the setting again. |
| Wrong language | Menu ⋮ → Language. English is the default. |

## Tested on real hardware

Config read/write with read-back verification (receiver, cable and Bluetooth), DPI, polling, debounce, ripple, angle snap,
sleep timers, button actions, shortcuts, macros (repeat-N, hold, mouse-click events; receiver/cable), browser-forward, media
keys, battery and charging status. Known gaps: the effect of **Easy Aim** was not measured (the official app accepts the code),
the **Fire** key behaved as a held left click with no auto-repeat, and **macros over Bluetooth** were not tested.

Only the R1 (`1d57:fa60` receiver / `1d57:fa61` cable / Bluetooth `R1mouse*`) was tested. Other Attack Shark models use the
same architecture but different offsets — see `DEVELOPERS.md`.

## Reporting problems

Please open an issue with: what you did, what the app showed, the connection mode, and the output of
`lsusb | grep -i 1d57` and `bluetoothctl devices Connected`. For protocol findings include the raw hex you saw and whether it
was confirmed on hardware.

## For developers

[`DEVELOPERS.md`](DEVELOPERS.md) documents the whole protocol (reports, the 128-byte config dump, checksums, button action
codes, macro format, battery/status report, the Bluetooth GATT channel), the Wine + `LD_PRELOAD` workflow used to capture the
official app, how to read the action tables straight from its executable, and what is still unknown. Contributions with
captures from other models are welcome.

## License

GPL-3.0-or-later — see [LICENSE](LICENSE).
