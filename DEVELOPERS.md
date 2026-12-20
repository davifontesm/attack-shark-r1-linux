# Developer guide

How the Attack Shark R1 protocol was reverse-engineered, everything that was mapped, and what is still unknown.
If you own a different Attack Shark mouse, section 9 explains how to repeat this for your model.

> **Safety first.** Everything below was done with feature reports on the vendor interface only. Nothing here touches
> firmware. Still: you are writing to real hardware. Always read the config first, change only what you mean to change,
> read it back, and keep a copy of the original 128-byte dump so you can restore it.

Status legend used below: **[HW]** verified on a real mouse (write + read back, or physical button press),
**[APP]** decoded from the official app (its code/tables/UI) but not independently exercised on hardware.

Three ways to talk to the mouse, all carrying the same configuration packets: the 2.4 GHz receiver and the USB cable
(HID feature reports on `hidraw`, sections 1–5) and Bluetooth LE (GATT characteristics through BlueZ, section 7b).

---

## 1. Hardware map

| | |
|---|---|
| 2.4 GHz receiver | USB `1d57:fa60` (`lsusb` says "Xenta 2.4G Wireless Device", the kernel names it "LXDDZ 2.4G Wireless Device") |
| Mouse over USB cable | USB `1d57:fa61` ("Xenta R1mouse") — a separate device, shows up when you plug the cable |
| Bluetooth LE (two slots) | shows up as `R1mouse1` / `R1mouse2`; the HID side is a `HID_ID=0005:…` hidraw node (root-only, not needed), the configuration channel is GATT — see section 7b |
| Keyboard-like interface (seen in some setups) | `320f:5016` — unrelated, **never touch it** |

Both `fa60` and `fa61` expose 4 HID interfaces:

| Interface | Purpose |
|---|---|
| 0 | keyboard (macros/shortcuts are typed through here) |
| 1 | mouse (pointer + buttons) |
| **2** | **vendor interface: all configuration + status** (this is `/dev/hidrawN` you want) |
| 3 | extra keyboard |

Find the right node by walking `/sys/class/hidraw/hidraw*/device`, matching `HID_ID=0003:00001D57:0000FA60` (or `FA61`)
in `uevent` and `bInterfaceNumber == 02` (see `find_hidraw()` in `r1/hid.py`).

The udev rule in `data/70-attack-shark.rules` grants the logged-in user access to **interface 2 only** (`KERNELS=="*:1.2"`).

### Interface 2 report descriptor (receiver)

Report IDs as declared by the descriptor (sizes include the ID byte). Everything is a **feature** report except 01-03,
which are input reports (parsed from the real descriptors of `fa60` and `fa61`):

| ID | Dir | Size | Use |
|---|---|---|---|
| 01 | in | 2 | system-control bits |
| 02 | in | 3 | consumer-control (media keys) |
| **03** | **in** | **5** | **status/battery** (section 7) |
| **04** | feature | 56 | DPI stages / active stage / ripple / angle snap |
| **05** | feature | 15 | power (sleep timers) + debounce |
| **06** | feature | 9 | polling rate |
| 07 | feature | 8 | unused so far |
| **08** | feature | 59 | button table |
| **09** | feature | 64 | macro upload |
| **0a** | feature | 8 (declared) / **128 (real)** | configuration dump (read) |
| 0b | feature | 8 | version (`0b 08 01 07` on my unit) |
| 0c, 10 | feature | 10 (6 on cable) / 8 | not used |
| **a0** | feature | 8 | command + ack channel |
| 22 | feature | 64 (132 on cable) | not used |

Gotcha: report `0a` is declared as 8 bytes but the device really returns 128 when you ask for 128
(`HIDIOCGFEATURE(128)` passes the length through). The official app does exactly that.

### Interface 2 over the cable (`fa61`)

Same command protocol (verified: `a0 0a 80 …` dump read, and writes of reports 04/05/06/08 with read-back **[HW]**).
The cable descriptor declares slightly different sizes for 04 (52 instead of 56), 05 (13 instead of 15) and 0c (6), and adds
feature reports `23`-`2e`; the device still accepted our 56/15-byte packets. It also sends the status input report
(report 03) by itself with state `3` while charging.

---

## 2. Method — how this was done

You can redo all of it with a Linux box, the official Windows app and the mouse.

### 2.1 Run the official app under Wine, against the real mouse

The vendor app (`AttackShark.exe`, a 32-bit Duilib app; I used version 1.0.0.2, sha256
`e0d78c3a…879daa`, 1,725,656 bytes) talks to the mouse through `hid*.dll` wrappers → `HidD_SetFeature/GetFeature`.
Under Wine (I used Proton-GE's `wine`) it runs and, with the right permissions on `/dev/hidraw*`, even talks to the real device —
but two Wine problems break it, which is why `tools/wine-hid-shim/shim.c` exists:

1. **The vendor feature collection of interface 2 is not understood by Wine as-is**: the descriptor has feature items with a
   `Report Count` but no `Logical Min/Max`/`Report Size` in front of them, and usage ranges whose maximum does not match the
   count. The shim intercepts `HIDIOCGRDESCSIZE/HIDIOCGRDESC`, inserts `15 00 26 FF 00 75 08` (logical 0..255, 8-bit) after the
   `05 0B 09 00 A1 01` collection header and fixes the usage maxima, so Wine reports the right sizes.
2. **Wine truncates `SET_FEATURE` buffers** to the length of the data written. The shim pads every `HIDIOCSFEATURE`
   to the full report size (04→56, 05→15, 06→9, 08→59, 09→64, a0→8 …).

The same shim **logs every ioctl** (`SET`/`GET` with hex) — that is your capture. Build and use:

```bash
gcc -shared -fPIC -O2 -o shim.so tools/wine-hid-shim/shim.c -ldl
export WINEPREFIX=$PWD/prefix WINEDLLOVERRIDES="winemenubuilder.exe=d;mscoree,mshtml="
# copy the vendor app folder to ./app (download it from the manufacturer), then:
cd app && R1_HID_LOG=$PWD/../hid.log LD_PRELOAD=$PWD/../shim.so wine AttackShark.exe
```

`GETID=0a` in the log means the app read the 128-byte configuration. Every *Apply* click in the official app shows the `SET` packets.
(The wrapper DLLs for each model are `hiddriver_N.dll`; the R1 is **MS_3 / `hiddriver_3.dll`**.)

### 2.2 Drive the GUI to generate captures

The official GUI is Duilib (custom-drawn), so there are no accessibility widgets. I automated it from Python with
XTEST (`ctypes` + `libXtst`) under XWayland: move the pointer inside the Wine window, click, type. Tips:

* Capture **only the Wine window** (`magick x:<window-id> out.png`) — never the root window.
* Duilib popup menus close on some synthetic events; for those I wrote codes straight to the mouse and let the app
  *display* the name it decodes (the app is an oracle: unknown codes show "Button Off").
* The app keeps stale labels for unknown codes in `Data/ms_3/pro.data` — zero it before each run.

### 2.3 Static analysis of the executable (this is the shortcut — start here)

Honest note: I mapped many things by trial and error before realising the exe contains the tables. Do this first:

```bash
objdump -d -M intel AttackShark.exe > exe.asm
```

* UTF-16 strings give you the UI element names (`ms_3_fire_button`, `ms_3_browser_forward`, …). `res/MS/MS_3/ms_3_menu.xml`
  lists the menu entries of the R1 and `res/lan/EN.xml` their labels.
* A function compares each menu name and maps it to an **internal action id** (e.g. `ms_3_browser_forward` → `0x52`).
* The packet builder for the R1 button report (look for `mov WORD PTR [ebp-0xcc],0x3b08`, i.e. the `08 3b` header; it appears
  at `0x4234a3` and `0x42fca3` in 1.0.0.2) loops over 18 entries and looks each internal id up in a table of 0x14-byte records
  `{id, b0, b1, b2, flag}` (five little-endian dwords) → the **three wire bytes**. In `AttackShark.exe 1.0.0.2` that table lives
  in `.rdata` at VA `0x4eba08` (65 rows; section 5.2 and the appendix list it).
* The same builder shows that id `0x10` (shortcut) copies mods/key from the per-button record, and id `0x11` (macro)
  writes the **entry index + 1** as the macro slot.
* The macro window's mouse buttons (`ms_3_macro_key1_btn` … `key5_btn`) call one function that maps them to
  `0xF1…0xF5`; the recorder maps `WM_LBUTTONDOWN` etc. to the same codes.
* The status handler: device class `0x10` = R1, message type `0x4000` = battery, payload `(state, percent)`.

### 2.4 Confirm on hardware

* **Write + read back.** Every write the app makes is followed by a read of report `0a` and a comparison.
* **Physical test harness.** For macros/shortcuts/buttons: program the mouse, then press the real buttons while a tiny
  window logs `key-pressed`/`button-pressed` events (GTK `EventControllerKey` + `GestureClick`). That is how the
  hold-mode macro, mouse-click macro, shortcut and Browser-Forward findings were confirmed.
* The mouse is **asleep most of the time** (section 8). Move it before concluding that "it does not answer".

---

## 3. Transport

All traffic is HID feature reports on interface 2 through `hidraw` ioctls
(`HIDIOCSFEATURE(len)` / `HIDIOCGFEATURE(len)`; first byte = report ID).

**Read** something (the dongle fetches it from the mouse):

```
SET  a0 <cmd> <arg> 00 <flag> 00 00 00        # report a0, 8 bytes
GET  a0 …                                      # poll until byte[1] == 01 (ack)
GET  <cmd> (size bytes)                        # the data, in the report whose ID equals <cmd>
```

* Configuration dump: `a0 0a 80 00 01 …` → report `0a`, 128 bytes.
* Version: `a0 0b 08 …` → `0b 08 01 07`.
* If the mouse is asleep the receiver answers zeros (or an `a0 00 …` ack that never turns to `01`).

**Write** = a plain `SET` of the whole packet (04/05/06/08/09). No ack. Verify by reading the dump again; the mouse can stay
silent for a few seconds right after a write, so retry the read a few times with a pause before declaring failure.

---

## 4. Configuration dump (report `0a`, 128 bytes) and the write packets

The dump is *the same data* as the write packets. So the safe recipe is: **read → patch the bytes you understand →
recompute checksums → write the affected packets**, leaving everything else untouched.

| Offset | Meaning |
|---|---|
| 0 | `0a` |
| 3, 4 | polling code and its bitwise complement (`08`=125 Hz, `04`=250, `02`=500, `01`=1000) |
| 5 | angle snap (0/1) |
| 6 | ripple control (0/1) |
| 7 | stage mask (`3f` = 6 stages) |
| 8, 9 | "double step" flags, bit *i* = stage *i+1* uses 85-DPI units (both bytes written equal) |
| 10–15 | DPI code per stage |
| 26 | active stage, **1-based** |
| 27–44 | six RGB triples (one per DPI stage; preserved, not exposed by this app — the official app hides its LED options for the R1) |
| 53–54 | checksum of the 04 block (stored little-endian in the dump) |
| 55–62 | power block: 56-57 deep sleep, 61 sleep, 62 debounce |
| 63–64 | checksum of the 05 block |
| 65–118 | button table: 18 entries × 3 bytes |
| 119–120 | checksum of the button table (little-endian in the dump) |

A real dump (read over the cable). Decoded: 1000 Hz, ripple on, angle snap off, DPI 18000/2500/18000/1600/18000/1600,
active stage 2, sleep 30 min, deep sleep 60 min, debounce 4 ms, button 4 = Next track (`17`), button 5 = Previous track
(`16`), button 6 = Off (`01`):

```
0a 80 01 01 fe 00 01 3f 15 15 d3 3a d3 25 d3 25 01 01 00 00 00 00 00 00 00 00 02 ff 00 00 00 ff
00 00 00 ff ff ff 00 00 ff ff ff 00 ff ff 40 00 ff ff ff 02 00 a0 10 00 33 c8 00 ff 00 3c 02 38
02 02 00 00 03 00 00 04 00 00 01 00 00 3c 00 00 0f 00 00 17 00 00 16 00 00 01 00 00 01 00 00 01
00 00 01 00 00 01 00 00 01 00 00 01 00 00 01 00 00 09 00 00 0a 00 00 9d 00 00 00 00 00 00 00 00
```

### Write packets (all multi-byte checksums are **big-endian** in the packets)

| Report | Layout |
|---|---|
| `04` (56 B) | `04 38 01` + `dump[5:52]` + `ck16(sum(p[3:50]))` + `00 00 00 00` |
| `05` (15 B) | `05 0f 01` + `dump[55:63]` + `ck16(sum(p[3:11]))` + `00 00` |
| `06` (9 B) | `06 09 01 c ~c 00 00 00 00` with `c` = polling code |
| `08` (59 B) | `08 3b 01` + `dump[65:119]` + `ck16(sum(p[3:57]))` |

### Field encodings

* **DPI** — `code = floor(dpi / 42.5)`; if that is > 255 use `code = floor(dpi / 85)` and set the stage's "double" bit.
  Decode: `int((code+1) * step // 50) * 50`, `step = 85` if the bit is set else `42.5`.
  Range 50-18000. (So above ~10,800 you only get steps of 85 — a requested 17950 reads back as 18000.) **[HW]**
* **Polling** — `08/04/02/01` ↔ 125/250/500/1000 Hz, complement in the next byte, plus report `06`. **[HW]**
* **Sleep** — `dump[61] = minutes × 2` (0.5 … 30 min). **[HW]**
* **Deep sleep** — `n` minutes (1…60): `byte[56] = (n & 0xF0) | 0x03`, `byte[57] = ((n & 0x0F) << 4) | 0x08`. **[HW]**
* **Debounce** — `dump[62] = ms / 2` (the official UI offers 2…25 → 4…50 ms). **[HW]**
* Ripple / angle snap — plain booleans, both live in the `04` block. **[HW]**

---

## 5. Buttons

### 5.1 The button table

18 entries × 3 bytes at `dump[65:119]`. Order in the table (not the physical order):

| Entry | Button |
|---|---|
| 0 | 1 left |
| 1 | 2 right |
| 2 | 3 wheel click |
| 3 | **6** (small button under the wheel) |
| 4, 5 | fixed (`3c`, `0f` — firmware internal) |
| 6 | **4** (upper side) |
| 7 | **5** (lower side) |
| 8–15 | `01` (disabled; unused) |
| 16, 17 | `09`, `0a` (scroll up/down, firmware) |

The official app only lets you remap 4, 5 and 6; buttons 1-3 are locked in its UI and so in ours.

### 5.2 Action codes (first byte of the entry; remaining two bytes mostly `00 00`)

Names are what the official app shows. **[HW]** = confirmed by writing it and/or pressing the physical button.

| Wire bytes | Action | |
|---|---|---|
| `01 00 00` | Disabled | HW |
| `02 00 00` / `03 00 00` / `04 00 00` | Left / Right / Middle click | HW (default config) |
| `05 00 00` / `06 00 00` | Back / Forward (mouse buttons 4/5) | APP |
| `07 00 00` | Double click | APP |
| `08 00 00` | Fire key — behaves as a left click while held, no auto-repeat observed | HW |
| `09` / `0a` | Scroll up / down | APP |
| `0b` / `0c` | Scroll left / right (tilt) | APP |
| `0d` / `0e` / `0f` | DPI cycle / DPI + / DPI − | APP |
| `10 00 03` | Easy Aim (sniper). Bytes are fixed in the app's table. Effect not measured. | APP |
| `11 <mods> <key>` | Keyboard shortcut (5.3) | HW |
| `12 00 <slot>` | Macro (5.4) | HW |
| `15` Media player · `16` Previous · `17` Next · `18` Play/Pause · `19` Stop · `1a` Mute · `1b` Vol+ · `1c` Vol− | Media | `16`,`17` HW; rest APP |
| `1d` Calculator · `1e` E-mail · `23` My Computer | Launchers | APP |
| `20` Browser forward | **HW** (produces the `XF86Forward` key; the official app *displays* this code as "Button Off") |
| `21` Browser back · `22` Stop · `24` Refresh · `25` Home · `26` Search | Browser | APP |
| `29 00 03` | `led_loop` item of the official app (hidden in the R1 menu) | APP, untested |
| `34`/`35`/`36` | Profile cycle/+/− (other models; the R1 menu does not offer them) | APP |

The official app's table also contains presets that are all plain shortcuts (names inferred from the key combination):
Cut `11 01 1b` (Ctrl+X), Copy `11 01 06`, Paste `11 01 19`, Open `11 01 12`, New `11 01 11`, Save `11 01 16`, Print `11 01 13`,
Find `11 01 09`, Redo `11 01 1c` (Ctrl+Y), Undo `11 01 1d`, Zoom in `11 01 2e`, Zoom out `11 01 2d`, Select all `11 01 04`,
Alt+Tab `11 04 2b`, Close window `11 04 3d` (Alt+F4), Show desktop `11 08 07` (Win+D), Run `11 08 15` (Win+R),
Lock `11 08 0f` (Win+L), Screen capture `11 0a 16` (Win+Shift+S), Browser favorites `11 03 12` (Ctrl+Shift+O).

### 5.3 Keyboard shortcut

`11 <modifiers> <usb-hid-key>`; modifiers: Ctrl=1, Shift=2, Alt=4, Win=8 (OR them). The key is a USB HID *keyboard usage*
(`04`=A … `1d`=Z, `3a`-`45`=F1-F12, …). Examples: Ctrl+C = `11 01 06`, F5 = `11 00 3e`. **[HW]** (Ctrl+Shift+K arrives as
`Control_L, Shift_L, K` on the host.)

### 5.4 Macros

An entry `12 00 <slot>` plays macro `<slot>`; **slot = table entry index + 1** → button 6 → 4, button 4 → 7, button 5 → 8.
(Slot 4 is the one used for button 6; every slot was verified to store and play. **[HW]**)

A macro is a 128-byte payload `P`, uploaded as **three feature reports** (report `09`, 64 bytes each):

```
09 40 <slot> 00  P[0:60]
09 40 <slot> 01  P[60:120]
09 0c <slot> 02  P[120:128]  (zero-padded to 64)
```

| Bytes | Meaning |
|---|---|
| `P[0]` | mode: `0` repeat N times, `1` repeat until any key is pressed, `2` repeat while the button is held |
| `P[4]` | repeat count (1-255) for mode 0 |
| `P[25]` | number of events (max 48) |
| `P[26+2i]` | `delay_units` (1-127 → 10-1270 ms, 10 ms steps); **bit 7 set = key/button release**, clear = press |
| `P[27+2i]` | USB HID keyboard usage, **or a mouse button: `F1` left, `F2` right, `F3` middle, `F4` back, `F5` forward** |
| `P[126..127]` | big-endian `sum(P[0:126]) & 0xFFFF` |

The delay stored on an event is the time until the *next* event (the official recorder does this; the minimum is one unit).
Verified byte-for-byte against the packets the official app sends for keyboard macros; hold mode, repeat-N, and
mouse-click events confirmed by pressing the physical button **[HW]**. The mouse wheel cannot be recorded (not even in
the official app).

---

## 6. Profiles and storage

The mouse stores **one** configuration; "profiles" in this app are JSON files in `~/.config/attack-shark-r1/`
(`perfis.json`, `macros.json`, `settings.json` for the language). A profile is a snapshot of DPI, stage, polling, debounce,
ripple, angle snap, sleep timers and the three editable buttons (raw 3-byte entries).

---

## 7. Status / battery (input report 03)

The receiver pushes this input report by itself every ~2 s (read it with a plain `read()` on the hidraw fd):

```
03 10 40 <state> <level>
```

| Byte | Meaning |
|---|---|
| `10` | device class (R1) |
| `40` | message type "battery" |
| `<state>` | `01` normal · `03` charging (cable) · `02` also handled by the official app as a charging variant |
| `<level>` | **0-10, 10 = full** (see the note below). Older versions of this app treated it as a percentage. |

Note on the scale: with the mouse fully charged, the receiver sent `0a` while the same mouse reported 100 % over Bluetooth
(BlueZ/UPower battery service) at the same moment, and the official app drew its battery bar full. Values 1-9 have not been
observed yet, so the mapping `level × 10 %` is an inference; if you see another value, please compare it with the Bluetooth
battery percentage and open an issue.

With the cable plugged in, the **mouse itself** (`fa61`, interface 2) sends the same report with state `03`; the receiver is silent
then. The receiver is also silent while the mouse is in Bluetooth mode (0 reports in 6 s). **[HW]** So a reading older than a few
seconds must be discarded rather than shown (the app expires it after 15 s). Over Bluetooth the same 4 bytes (without the `03` ID)
arrive on GATT characteristic `FEE4` about every 5 s, and the standard Battery Service reports the real percentage.
Nothing has to be polled: just read the hidraw fd (or listen to the notifications).

---

## 7b. Bluetooth mode (what is known so far)

The R1 has two Bluetooth slots; they show up as `R1mouse1` and `R1mouse2` (different addresses, `HID_ID=0005:…`).
Observations from a real unit, both slots, read from sysfs / BlueZ without writing anything:

* **HID:** the report descriptor is byte-identical in both slots (266 bytes): keyboard (id 01, with LED output), mouse (id 02),
  consumer (id 06), system control (id 08) and two vendor collections (usage page `0xFF12`): id `04` input (19 bytes) and id `05`
  input (19 bytes) + 1 output byte. **There are no feature reports**, so the `a0`/`0a`/`04`/`08` protocol of this document does
  *not* exist over the HID interface in Bluetooth mode. (`/dev/hidraw*` of a Bluetooth HID device is root-only; the udev rule in
  this repository does not cover it.)
* **GATT services** (BlueZ `GetManagedObjects`):

| Service | Contents |
|---|---|
| `1800`, `1801`, `180a`, `180f`, `1812` | standard: Generic Access/Attribute, Device Information (manufacturer `RivieraWaves SAS`, model `RW-BLE-1.0`), **Battery**, HID |
| **`0xFEE0`** | vendor service: `FEE1` read (`fee1_only_read`, returns 10 zero bytes), `FEE2` write-without-response, `FEE3` write, `FEE4` notify, `FEE5` indicate. Likely the configuration channel — **not decoded** |
| `f000ffc0-0451-4000-b000-000000000000` | `FFC1` "Img Identify" and `FFC2` "Img Block": the TI **OAD (over-the-air firmware download)** service. **Do not write to it.** |

* **Battery:** the standard Battery Level characteristic returned `0x64` (100 %) while the receiver reported level byte `0x0a` for the
  same mouse (see section 7), which is how the 0–10 scale was identified.
* **What the official app does over BLE** (static analysis of `AttackShark.exe 1.0.0.2`, module at `0x40ac30`–`0x40c0c0`;
  nothing here was exercised on hardware yet):
  * It imports the Windows `BluetoothGATT*` functions and walks the device's services/characteristics.
  * **Commands go to characteristic `0xFEE3`** (it looks for short UUID `0xFEE3` with the *writable* flag, `cmp [..],0xfee3` at
    `0x40b300`) using `BluetoothGATTBeginReliableWrite` + `BluetoothGATTSetCharacteristicValue` (a reliable, with-response write).
  * **Replies come as notifications on `0xFEE4`**: it finds `0xFEE4` (`0x40bbb0`), writes its Client Characteristic Configuration
    descriptor with "notifications on" and registers a callback (`0x423d40`).
  * The generic "send a packet" wrapper (`0x42263x`) is shared with USB. When the BLE flag (`this+0x404`) is set it forwards the **same
    buffer, report ID in the first byte**, to the BLE writer, **except report `06` (polling rate), which is not sent at all in BLE mode**.
    So the `04`/`05`/`08`/`09` packets of sections 4 and 5 are, as far as the code shows, the same over BLE.
  * The notification handler (`0x423d90`) dispatches on the first byte of the notified data: `0xA0` carries the configuration
    (polling code, DPI, …) and `0xA1`… other message types. The BLE `0xA0` layout is **not** identical to the USB dump (for example
    the polling code is read from byte 9 of the notification, versus byte 3 of the USB dump), so it needs to be decoded.
  * Some routines send small BLE-only packets that start with `a1 08 …` / `a2 08 …` (8 bytes); their meaning is unknown.
  * **Confirmed on hardware (read path):** subscribing to `FEE4` (and `FEE5`) with BlueZ `StartNotify`, then writing the USB read
    command `a0 0a 80 00 01 00 00 00` to `FEE3` (write with response) makes the mouse answer with **one 118-byte notification on `FEE4`**:
    `a0` followed by `dump[3:120]` of the USB configuration dump (so `dump = 0a 80 01 + notification[1:]`, padded with zeros to 128 bytes).
    The content was identical to the dump read over the cable from the same mouse (DPI, buttons, checksums). Every ~5 s the mouse also
    notifies the 4-byte status `10 40 <state> <level>` on `FEE4` (the USB report 03 payload without the report ID; level 0x0a = full).
  * **Confirmed on hardware (write path):** writing the `05` packet (debounce / sleep timers, 15 bytes) to `FEE3` over BLE changed the
    debounce 4 → 6 ms, the next read-back showed the new value, and writing the original packet restored it (rest of the
    configuration byte-identical).
  * **Also confirmed:** the `04` (DPI stage 6, 1600 → 1650 → restored) and `08` (button 6 Off → Play/Pause → restored) packets, 56 and 59
    bytes, written as plain ATT write requests (the connection negotiated MTU 517, exposed by BlueZ as the characteristic's `MTU`
    property); read-back matched each time and the original configuration was restored byte for byte.
  * **Not verified:** `09` macros over BLE (the slot content cannot be read back to restore it), the `a1`/`a2` messages, and what `FEE5`
    (indicate) carries. Polling (`06`) does not exist over BLE. The app writes `04`/`05`/`08` over Bluetooth (`BLE_WRITE_SECTIONS`).
  Wine has no GATT implementation, so the vendor app cannot be captured under Wine here; use a Windows BLE sniffer, or talk to the
  characteristics directly with BlueZ (D-Bus `org.bluez.GattCharacteristic1`) to test the hypotheses above.

---

## 8. Behaviour and gotchas

* **Sleep.** After the sleep timer the mouse stops answering config commands; the receiver replies with zeros.
  Wake it (move/click) and retry. The app shows a "mouse asleep" state and locks the controls; a write that was
  already sent and not confirmed is retried when it wakes. Edits are never queued while the mouse is away.
* **Post-write silence.** After a write the mouse may not answer for a few seconds (see section 3).
* **Unknown bytes.** Never rebuild a packet from scratch; patch the dump (there are firmware-owned bytes, e.g. `ff`
  runs, the six RGB triples, the fixed button entries).
* **Cable vs Bluetooth vs receiver.** Prefer the cable device when present, then Bluetooth, then the receiver. The receiver's
  config channel is silent while the mouse is on the cable or on Bluetooth.
* **Bluetooth specifics.** Only one mode is active at a time (the mouse has a mode switch). The BLE connection drops when the
  mouse sleeps; there is no polling-rate setting over BLE; BlueZ must be running and the mouse paired and connected in the system
  Bluetooth settings (no udev rule is needed, BlueZ talks to the characteristics over D-Bus).
* **`hidraw` numbers change** between plugs; always look them up by `HID_ID` + interface number.
* **Permissions.** `TAG+="uaccess"` gives the active session user access; the app shows a banner when it cannot open the node.

---

## 9. Other Attack Shark mice (the official app supports ~18 models)

The official app is generic: `res/MS/MS_1 … MS_18` hold the UI of each model and `hiddriver_N.dll` the matching HID
wrapper. All strings are namespaced `ms_<N>_…`. To map another model:

1. Find its `MS_<N>` folder (the app picks it from the VID/PID list) and read its `*_menu.xml` / `*_page.xml`.
2. Locate the function that compares those names (search for the `ms_<N>_…` UTF-16 strings); it yields the internal ids.
3. Find the packet builder for that model (it contains the `08 xx` header move) and the id→bytes table next to it.
4. Compare report descriptors (`/sys/class/hidraw/*/device/report_descriptor`) — the report IDs/sizes differ per model.
5. In the status handler, the first byte of the pushed message is the device class (R1 = `0x10`); other models use other values.

Expect the same architecture (a0 command channel, dump = write packets, checksums), with different offsets.

---

## 10. Known unknowns

* **Easy Aim** (`10 00 03`): the third byte is fixed in the app's table and the sniper effect was not measured.
* **LED loop** (`29 00 03`), internal ids `0x13/0x73/0x15` (→ wire `13`/`14`/`2b`) and `0x34` (→ wire `3c`): present in the table, not in the R1 menu.
* **RGB triples** at `dump[27:45]` are preserved but unused on the R1.
* Reports `07`, `0c`, `10`, `22` (and `23…2e` on the cable descriptor) are declared but nothing in the official app writes them.
* **Fire key:** the official app exposes no parameters; on hardware it acted as a held left click.
* **Bluetooth** (section 7b): reading and the `04`/`05`/`08` packets work over GATT `0xFEE0`; `09` (macros) is untested; the `a1 08` / `a2 08`
  messages and the `FEE5` indications are not decoded.
* **Battery scale:** only level `0x0a` (full) has been observed; the `level × 10 %` mapping for 1–9 is an inference (section 7).
* Macros cannot contain wheel events. 48 events is a hard limit (payload size).
* The cable descriptor sizes for 04/05 differ by a few bytes; writes with the receiver-sized packets worked, but sizes
  were not tuned.

---

## 11. Code map and contributing

| Path | What |
|---|---|
| `r1/hid.py` | `hidraw` lookup + ioctls (`command()` implements the a0 read protocol, `drain_input()` the status reports), `bluetooth_mouse_present()` |
| `r1/ble.py` | Bluetooth LE transport over BlueZ/D-Bus with the same interface as `Hidraw` (`command()`, `set_feature()`, `drain_input()`) |
| `r1/protocol.py` | the protocol above: `Config` (dump ↔ fields ↔ packets), macros, shortcuts, `parse_status()` |
| `r1/device.py` | worker thread: picks the transport (cable > Bluetooth > receiver), periodic read, merged pending writes, read-back verification, battery with expiry; `BLE_WRITE_SECTIONS` says which packets may be written over Bluetooth |
| `r1/profiles.py` | JSON profiles and macros |
| `r1/keys.py` | GDK key name → USB HID usage |
| `r1/ui.py`, `r1/mouse_widget.py`, `r1/style.css` | GTK4 + libadwaita UI |
| `r1/i18n.py`, `r1/lang_en.py` | translations |
| `tools/wine-hid-shim/` | `LD_PRELOAD` shim for the Wine capture workflow |

**Translations.** Source strings in the code are Portuguese (the original UI language) and are the *keys*:
`tr("Botões")` returns `EN["Botões"]` unless the language is `pt`. To add a language, add `r1/lang_<code>.py` with a dict of the
same keys, register the code in `i18n.LANGS` and extend `tr()`. Missing keys fall back to the Portuguese text.

**Mouse picture.** The app draws a transparent top-view PNG at `r1/assets/r1_preto.png` (636×1196; the numbered badges are
placed at fixed coordinates in `BADGES` in `mouse_widget.py`). It is derived from the render in the official app (see README).
If the file is missing, a vector silhouette is drawn instead, so you can swap in your own image or none at all.

**Quick checks.**

```bash
python3 -c "import sys; sys.path.insert(0,'.'); import r1.protocol"      # no hardware needed
R1_PAGE=macros ./attack-shark-r1                                        # open a given tab: botoes, macros, dpi, desempenho, energia, perfis
```

Pull requests with new findings (especially other models) are very welcome — please include the raw hex you saw and
whether it was confirmed on hardware.

---

## Appendix — the official action table (AttackShark.exe 1.0.0.2, VA 0x4eba08)

`internal id → wire bytes (flag)`, as extracted from the executable. Internal ids are what the UI code works with; the wire bytes
are what goes into the button table (section 5).

```
0x00→01 00 00   0x01→02 00 00   0x02→03 00 00   0x03→04 00 00   0x04→06 00 00   0x05→05 00 00
0x09→07 00 00   0x0a→08 00 00   0x0b→09   0x0c→0a   0x0d→0b   0x0e→0c   0x06→0d   0x07→0e   0x08→0f
0x10→11 00 00 (shortcut)  0x11→12 00 00 (macro)  0x13→13  0x73→14  0x15→2b  0x16→10 00 03 (Easy Aim)  0x17→29 00 03
0x36→34  0x37→35  0x38→36  0x34→3c
0x40→15  0x43→16  0x44→17  0x41→18  0x42→19  0x47→1a  0x45→1b  0x46→1c  0x58→1d  0x57→1e
0x51→11 03 12   0x52→20 (flag 2)   0x53→21  0x54→22  0x59→23  0x55→24  0x50→25  0x56→26
0x20→11 01 1b  0x21→11 01 06  0x22→11 01 19  0x23→11 01 12  0x2f→11 01 11  0x24→11 01 16  0x29→11 01 13
0x25→11 01 09  0x26→11 01 1c  0x27→11 01 1d  0x30→11 01 2e  0x31→11 01 2d  0x28→11 01 04
0x2b→11 04 2b  0x2c→11 08 07  0x2a→11 04 3d  0x2d→11 08 15  0x2e→11 08 0f  0x32→11 0a 16
```

Unlisted wire bytes (`3c 00 00` and `0f 00 00` in the default table) are used internally by the firmware for the fixed entries.
