"""Protocolo de configuração do Attack Shark R1 (obtido por engenharia reversa do app oficial).

A dongle expõe "feature reports" na interface vendor (hidraw):
  * ler a configuração:  SET 0xA0 [A0 0A 80 00 01 00 00 00]  ->  GET 0xA0 (ack = byte1==1)  ->  GET 0x0A (128 bytes)
  * escrever:            SET <report 04/05/06/08> com o pacote completo (sem ack)
O estado lido (dump) tem exatamente o mesmo conteúdo dos pacotes de escrita, então o app faz
"ler -> alterar só o necessário -> recalcular checksum -> gravar", preservando bytes desconhecidos.
"""
from dataclasses import dataclass, field
from math import ceil

POLLING_CODE = {125: 8, 250: 4, 500: 2, 1000: 1}
POLLING_BY_CODE = {v: k for k, v in POLLING_CODE.items()}

N_STAGES = 6
DPI_MIN, DPI_MAX, DPI_STEP = 50, 18000, 50

# Ações dos botões (código na tabela de 3 bytes por botão). Confirmadas na captura do app oficial.
ACTIONS = {
    0x01: "Desativado", 0x02: "Clique esquerdo", 0x03: "Clique direito", 0x04: "Botão do meio",
    0x05: "Voltar", 0x06: "Avançar", 0x07: "Clique duplo", 0x08: "Botão de disparo",
    0x09: "Rolar para cima", 0x0A: "Rolar para baixo", 0x0B: "Rolar para a esquerda", 0x0C: "Rolar para a direita",
    0x0D: "DPI: alternar", 0x0E: "DPI: aumentar", 0x0F: "DPI: diminuir",
    0x15: "Abrir player", 0x16: "Faixa anterior", 0x17: "Próxima faixa", 0x18: "Tocar/pausar", 0x19: "Parar",
    0x1A: "Mudo", 0x1B: "Volume +", 0x1C: "Volume −", 0x1D: "Calculadora", 0x1E: "E-mail",
    0x21: "Voltar página", 0x22: "Parar carregamento", 0x23: "Meu Computador", 0x24: "Atualizar",
    0x25: "Página inicial", 0x26: "Pesquisar",
}
# slot do botão físico (numeração do app oficial, 1..6) -> índice da entrada na tabela
BUTTON_SLOT = {1: 0, 2: 1, 3: 2, 4: 6, 5: 7, 6: 3}
LOCKED_BUTTONS = {1, 2, 3}  # o app oficial também não deixa remapear esses

# ---------- offsets dentro do dump de 128 bytes ----------
O_POLL, O_POLL_INV = 3, 4
O_ANGLE, O_RIPPLE, O_MASK = 5, 6, 7
O_FLAGX, O_FLAGY = 8, 9
O_CODES = 10                   # 6 bytes
O_ACTIVE = 26                  # estágio ativo, 1..6
O_COLORS = 27                  # 6 x RGB
O_04_END = 52                  # 04: dump[5:52]
O_04_CK = 53                   # (little endian)
O_05_START, O_05_END = 55, 63  # dump[55:63]
O_05_CKLO, O_05_CKHI = 63, 64
O_BTN_START, O_BTN_END = 65, 119
O_BTN_CK = 119                 # (little endian)


def dpi_encode(dpi: int):
    """-> (código de 8 bits, bit de 'dobro')."""
    code = int(dpi / 42.5)
    if code > 255:
        return int(dpi / 85), 1
    return code, 0


def dpi_decode(code: int, double: int) -> int:
    step = 85 if double else 42.5
    return int((code + 1) * step // 50) * 50


def deep_encode(minutes: int):
    n = max(1, min(60, int(minutes)))
    return (n & 0xF0) | 0x03, ((n & 0x0F) << 4) | 0x08


def deep_decode(a: int, b: int) -> int:
    return (a & 0xF0) | (b >> 4)


@dataclass
class Config:
    raw: bytearray = field(default_factory=lambda: bytearray(128))

    # ---- leitura ----
    @property
    def valid(self):
        return self.raw[0] == 0x0A and any(self.raw[3:20])

    @property
    def polling(self):
        return POLLING_BY_CODE.get(self.raw[O_POLL], 1000)

    @polling.setter
    def polling(self, hz):
        self.raw[O_POLL] = POLLING_CODE[hz]
        self.raw[O_POLL_INV] = (~POLLING_CODE[hz]) & 0xFF

    @property
    def angle_snap(self):
        return bool(self.raw[O_ANGLE])

    @angle_snap.setter
    def angle_snap(self, v):
        self.raw[O_ANGLE] = 1 if v else 0

    @property
    def ripple(self):
        return bool(self.raw[O_RIPPLE])

    @ripple.setter
    def ripple(self, v):
        self.raw[O_RIPPLE] = 1 if v else 0

    @property
    def dpi(self):
        out = []
        for i in range(N_STAGES):
            dbl = (self.raw[O_FLAGX] >> i) & 1
            out.append(dpi_decode(self.raw[O_CODES + i], dbl))
        return out

    def set_dpi(self, values):
        fx = 0
        for i, v in enumerate(values[:N_STAGES]):
            v = max(DPI_MIN, min(DPI_MAX, int(round(v / DPI_STEP) * DPI_STEP)))
            code, dbl = dpi_encode(v)
            self.raw[O_CODES + i] = code
            fx |= dbl << i
        self.raw[O_FLAGX] = self.raw[O_FLAGY] = fx

    @property
    def active_stage(self):
        return max(0, min(self.raw[O_ACTIVE] - 1, N_STAGES - 1))

    @active_stage.setter
    def active_stage(self, i):
        self.raw[O_ACTIVE] = max(0, min(i, N_STAGES - 1)) + 1

    @property
    def colors(self):
        return [tuple(self.raw[O_COLORS + 3 * i: O_COLORS + 3 * i + 3]) for i in range(N_STAGES)]

    def set_color(self, i, rgb):
        self.raw[O_COLORS + 3 * i: O_COLORS + 3 * i + 3] = bytes(rgb)

    @property
    def sleep_minutes(self):
        return self.raw[61] / 2.0

    @sleep_minutes.setter
    def sleep_minutes(self, m):
        self.raw[61] = max(1, min(60, int(round(m * 2))))

    @property
    def deep_sleep_minutes(self):
        return deep_decode(self.raw[56], self.raw[57])

    @deep_sleep_minutes.setter
    def deep_sleep_minutes(self, m):
        self.raw[56], self.raw[57] = deep_encode(m)

    @property
    def debounce_ms(self):
        return self.raw[62] * 2

    @debounce_ms.setter
    def debounce_ms(self, ms):
        self.raw[62] = max(2, min(25, int(round(ms / 2))))

    def button(self, slot):
        i = O_BTN_START + 3 * BUTTON_SLOT[slot]
        return self.raw[i]

    def set_button(self, slot, code):
        i = O_BTN_START + 3 * BUTTON_SLOT[slot]
        self.raw[i], self.raw[i + 1], self.raw[i + 2] = code, 0, 0

    # ---- pacotes de escrita ----
    def packet_04(self):
        p = bytearray([0x04, 0x38, 0x01]) + self.raw[5:O_04_END]
        ck = sum(p[3:50]) & 0xFFFF
        p += bytes([ck >> 8, ck & 0xFF]) + bytes(4)
        assert len(p) == 56
        return bytes(p)

    def packet_05(self):
        p = bytearray([0x05, 0x0F, 0x01]) + self.raw[O_05_START:O_05_END]
        ck = sum(p[3:11]) & 0xFFFF
        p += bytes([ck >> 8, ck & 0xFF, 0, 0])
        assert len(p) == 15
        return bytes(p)

    def packet_06(self):
        c = POLLING_CODE[self.polling]
        return bytes([0x06, 0x09, 0x01, c, (~c) & 0xFF, 0, 0, 0, 0])

    def packet_08(self):
        p = bytearray([0x08, 0x3B, 0x01]) + self.raw[O_BTN_START:O_BTN_END]
        ck = sum(p[3:57]) & 0xFFFF
        p += bytes([ck >> 8, ck & 0xFF])
        assert len(p) == 59
        return bytes(p)

    def copy(self):
        return Config(bytearray(self.raw))


def read_config(dev):
    """Lê a configuração atual do mouse (None se o mouse está dormindo/desconectado)."""
    data = dev.command(0x0A, 0x80, 0x01, size=128)
    if not data or data[0] != 0x0A:
        return None
    cfg = Config(bytearray(data))
    return cfg if cfg.valid else None


def parse_status(reports):
    """Relatórios de entrada `03 <id 10=R1> 40 <estado> <bateria%>` que a dongle manda sozinha.
    Devolve (estado, porcentagem) do mais recente ou None."""
    last = None
    for r in reports:
        if len(r) >= 5 and r[0] == 0x03 and r[1] == 0x10 and r[2] == 0x40:
            last = (r[3], r[4])
    return last


def battery_percent(raw):
    """O byte de bateria do relatório 03 parece ser um nível de 0 a 10 (10 = cheia): com o mouse cheio o receptor
    manda 0x0a enquanto o Bluetooth do mesmo mouse informa 100 %. Valores acima de 10 são tratados como já em %."""
    return raw * 10 if raw <= 10 else min(raw, 100)


def write_sections(dev, cfg, sections=("04", "05", "06", "08")):
    import time
    for s in sections:
        dev.set_feature(getattr(cfg, "packet_" + s)())
        time.sleep(0.3)


# ======================================================================================
# Atalhos de teclado e macros (decifrados por captura do app oficial)
# ======================================================================================
ACTION_SHORTCUT = 0x11   # entrada do botão: 11 <modificadores> <tecla USB>
ACTION_MACRO = 0x12      # entrada do botão: 12 00 <slot do macro>
MOD_CTRL, MOD_SHIFT, MOD_ALT, MOD_WIN = 1, 2, 4, 8

MACRO_COUNT, MACRO_ANYKEY, MACRO_HOLD = 0, 1, 2   # modos de reprodução
MACRO_MAX_EVENTS = 48
MACRO_DELAY_STEP = 10      # ms por unidade
MACRO_DELAY_MAX = 127 * MACRO_DELAY_STEP


def button_raw(cfg, slot):
    i = O_BTN_START + 3 * BUTTON_SLOT[slot]
    return bytes(cfg.raw[i:i + 3])


def set_button_raw(cfg, slot, a, b=0, c=0):
    i = O_BTN_START + 3 * BUTTON_SLOT[slot]
    cfg.raw[i:i + 3] = bytes([a, b, c])


def macro_slot_for(slot):
    """Slot de macro usado pelo botão: índice da entrada + 1 (botão 4 -> 7, botão 5 -> 8, botão 6 -> 4)."""
    return BUTTON_SLOT[slot] + 1


def set_shortcut(cfg, slot, mods, usb_key):
    set_button_raw(cfg, slot, ACTION_SHORTCUT, mods & 0x0F, usb_key)


def set_macro_action(cfg, slot):
    set_button_raw(cfg, slot, ACTION_MACRO, 0, macro_slot_for(slot))


@dataclass
class Macro:
    name: str = "Macro"
    mode: int = MACRO_COUNT
    loops: int = 1
    # cada evento: (tecla USB, pressionada?, atraso em ms DEPOIS do evento)
    events: list = field(default_factory=list)

    def payload(self):
        p = bytearray(128)
        p[0] = self.mode
        p[4] = max(1, min(255, int(self.loops)))
        ev = self.events[:MACRO_MAX_EVENTS]
        p[25] = len(ev)
        for i, (key, down, delay) in enumerate(ev):
            units = max(1, min(127, int(round(delay / MACRO_DELAY_STEP))))
            p[26 + 2 * i] = units | (0 if down else 0x80)
            p[27 + 2 * i] = key
        ck = sum(p[:126]) & 0xFFFF
        p[126], p[127] = ck >> 8, ck & 0xFF
        return bytes(p)

    def packets(self, slot):
        p = self.payload()
        return [bytes([9, 0x40, slot, 0]) + p[:60] + b"",
                bytes([9, 0x40, slot, 1]) + p[60:120],
                (bytes([9, 0x0C, slot, 2]) + p[120:128]).ljust(64, b"\0")]

    def to_dict(self):
        return {"nome": self.name, "modo": self.mode, "repeticoes": self.loops,
                "eventos": [list(e) for e in self.events]}

    @staticmethod
    def from_dict(d):
        return Macro(str(d.get("nome", "Macro")), int(d.get("modo", 0)), int(d.get("repeticoes", 1)),
                     [(int(k), bool(dn), int(dl)) for k, dn, dl in d.get("eventos", [])])


def write_macro(dev, slot, macro):
    import time
    for pkt in macro.packets(slot):
        dev.set_feature(pkt)
        time.sleep(0.3)
