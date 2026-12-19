"""Tabela GDK (nome da tecla) -> código USB HID."""
from .i18n import tr

_T = {}
for i, c in enumerate("abcdefghijklmnopqrstuvwxyz"):
    _T[c] = 0x04 + i
for i, c in enumerate("1234567890"):
    _T[c] = 0x1E + i
_T.update({"Return": 0x28, "KP_Enter": 0x58, "Escape": 0x29, "BackSpace": 0x2A, "Tab": 0x2B, "ISO_Left_Tab": 0x2B,
           "space": 0x2C, "minus": 0x2D, "equal": 0x2E, "bracketleft": 0x2F, "bracketright": 0x30,
           "backslash": 0x31, "semicolon": 0x33, "apostrophe": 0x34, "grave": 0x35, "comma": 0x36,
           "period": 0x37, "slash": 0x38, "Caps_Lock": 0x39, "Print": 0x46, "Scroll_Lock": 0x47, "Pause": 0x48,
           "Insert": 0x49, "Home": 0x4A, "Prior": 0x4B, "Delete": 0x4C, "End": 0x4D, "Next": 0x4E,
           "Right": 0x4F, "Left": 0x50, "Down": 0x51, "Up": 0x52, "Num_Lock": 0x53})
for i in range(12):
    _T[f"F{i + 1}"] = 0x3A + i
# modificadores: também podem ser gravados em macros
_MOD = {"Control_L": 0xE0, "Shift_L": 0xE1, "Alt_L": 0xE2, "Super_L": 0xE3,
        "Control_R": 0xE4, "Shift_R": 0xE5, "Alt_R": 0xE6, "Super_R": 0xE7}
_T_ALL = dict(_T, **_MOD)
from .i18n import tr  # noqa: E402

NAME_BY_USB = {v: k for k, v in _T_ALL.items()}
PRETTY = {"Return": "Enter", "Prior": "PgUp", "Next": "PgDn", "BackSpace": "Backspace", "space": tr("Espaço"),
          "Escape": "Esc", "Print": "PrtSc", "Control_L": "Ctrl", "Control_R": "Ctrl", "Shift_L": "Shift",
          "Shift_R": "Shift", "Alt_L": "Alt", "Alt_R": "AltGr", "Super_L": "Win", "Super_R": "Win",
          "grave": "`", "comma": ",", "period": ".", "slash": "/", "minus": "-", "equal": "="}


def usb_from_name(name, allow_mods=False):
    if name is None:
        return None
    n = name if name in _T_ALL else name.lower()
    if n in _MOD and not allow_mods:
        return None
    return _T_ALL.get(n)


MOUSE_KEYS = {0xF1: tr("Clique esq."), 0xF2: tr("Clique dir."), 0xF3: tr("Clique meio"), 0xF4: "Voltar", 0xF5: tr("Avançar")}


def label(usb):
    if usb in MOUSE_KEYS:
        return MOUSE_KEYS[usb]
    n = NAME_BY_USB.get(usb, f"0x{usb:02X}")
    n = PRETTY.get(n, n)
    return n.upper() if len(n) == 1 else n


def mods_label(mods, usb):
    parts = [n for bit, n in ((1, "Ctrl"), (2, "Shift"), (4, "Alt"), (8, "Win")) if mods & bit]
    return "+".join(parts + [label(usb)])
