"""Perfis salvos no computador (o R1 não guarda perfis internamente)."""
import json
import os

from .protocol import (ACTION_MACRO, Config, Macro, N_STAGES, button_raw, macro_slot_for, set_button_raw)

DIR = os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config")), "attack-shark-r1")
FILE = os.path.join(DIR, "perfis.json")
EDITABLE_BUTTONS = (4, 5, 6)


def snapshot(cfg: Config) -> dict:
    return {
        "dpi": cfg.dpi,
        "estagio_ativo": cfg.active_stage,
        "polling": cfg.polling,
        "debounce_ms": cfg.debounce_ms,
        "ripple": cfg.ripple,
        "angle_snap": cfg.angle_snap,
        "suspensao_min": cfg.sleep_minutes,
        "suspensao_profunda_min": cfg.deep_sleep_minutes,
        "botoes": {str(b): list(button_raw(cfg, b)) for b in EDITABLE_BUTTONS},
    }


def apply_snapshot(cfg: Config, d: dict) -> Config:
    c = cfg.copy()
    if "dpi" in d:
        c.set_dpi(list(d["dpi"])[:N_STAGES])
    if "estagio_ativo" in d:
        c.active_stage = int(d["estagio_ativo"])
    if "polling" in d:
        c.polling = int(d["polling"])
    if "debounce_ms" in d:
        c.debounce_ms = int(d["debounce_ms"])
    if "ripple" in d:
        c.ripple = bool(d["ripple"])
    if "angle_snap" in d:
        c.angle_snap = bool(d["angle_snap"])
    if "suspensao_min" in d:
        c.sleep_minutes = float(d["suspensao_min"])
    if "suspensao_profunda_min" in d:
        c.deep_sleep_minutes = int(d["suspensao_profunda_min"])
    for b, code in d.get("botoes", {}).items():
        if int(b) in EDITABLE_BUTTONS:
            raw = code if isinstance(code, (list, tuple)) else [code, 0, 0]
            set_button_raw(c, int(b), *[int(x) & 0xFF for x in raw[:3]])
    return c


# ---------- macros ----------
MACROS_FILE = os.path.join(DIR, "macros.json")


def load_macros():
    """-> (dict nome->Macro, dict botão->nome atribuído)"""
    try:
        with open(MACROS_FILE) as f:
            d = json.load(f)
        return ({n: Macro.from_dict(m) for n, m in d.get("macros", {}).items()},
                {int(k): v for k, v in d.get("atribuicoes", {}).items()})
    except (OSError, ValueError, TypeError):
        return {}, {}


def save_macros(macros, assigned):
    os.makedirs(DIR, exist_ok=True)
    tmp = MACROS_FILE + ".tmp"
    with open(tmp, "w") as f:
        json.dump({"macros": {n: m.to_dict() for n, m in macros.items()},
                   "atribuicoes": {str(k): v for k, v in assigned.items()}}, f, indent=2, ensure_ascii=False)
    os.replace(tmp, MACROS_FILE)


def load_all() -> dict:
    try:
        with open(FILE) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_all(profiles: dict):
    os.makedirs(DIR, exist_ok=True)
    tmp = FILE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(profiles, f, indent=2, ensure_ascii=False)
    os.replace(tmp, FILE)
