"""Thread que conversa com o mouse: leitura periódica e gravação com confirmação."""
import queue
import threading
import time

from .i18n import tr
from .ble import BleDevice, BleUnavailable
from .hid import WIRED_PID, DeviceNotFound, Hidraw, NoPermission, bluetooth_mouse_present, find_hidraw
from .protocol import Config, battery_percent, parse_status, read_config, write_macro, write_sections

# estados informados para a interface
SEM_DONGLE, SEM_PERMISSAO, DORMINDO, CONECTADO = "sem_dongle", "sem_permissao", "dormindo", "conectado"
BLUETOOTH = "bluetooth"   # mouse em Bluetooth, mas o canal de configuração (GATT 0xFEE0) não está acessível
BLE_WRITE_SECTIONS = {"05"}  # pacotes já validados por Bluetooth no mouse real (05 = tempos/debounce); 04, 08 e macros ainda não
BATTERY_STALE_S = 15      # o receptor/cabo repetem o estado a cada ~2 s; sem relatório por isso tempo = sem leitura


class Worker(threading.Thread):
    def __init__(self, on_state, on_write_result, on_battery=None):
        super().__init__(daemon=True)
        self.on_state = on_state              # (estado, cfg|None, caminho|None)
        self.on_write_result = on_write_result  # (ok: bool, mensagem: str)
        self.on_battery = on_battery            # (estado:int, porcentagem:int)
        self.jobs = queue.Queue()
        self.pending = None
        self._halt = threading.Event()
        self.dev = None
        self.paused = False
        self._st = None
        self._st_time = 0.0
        self.dev_wired = False
        self.kind = None          # "wired" | "ble" | "dongle"

    def apply(self, cfg: Config, sections, macros=None):
        self.jobs.put((cfg.copy(), tuple(sections), dict(macros or {})))

    def shutdown(self):
        self._halt.set()
        self.jobs.put(None)

    def _pick_transport(self):
        """Cabo USB (mesmo protocolo, o mouse não dorme) > Bluetooth > receptor 2.4G."""
        try:
            return "wired", find_hidraw(WIRED_PID)
        except DeviceNotFound:
            pass
        if bluetooth_mouse_present():
            return "ble", None
        return "dongle", None

    def _close_dev(self):
        if self.dev:
            try:
                self.dev.close()
            except Exception:
                pass
        self.dev = None
        self._st = None

    def _open(self):
        kind, want = self._pick_transport()
        if self.dev and (self.kind != kind or (kind == "wired" and self.dev.path != want)):
            self._close_dev()
        if self.dev:
            return True
        if kind == "ble":
            try:
                self.dev, self.kind, self.dev_wired = BleDevice(), "ble", False
                return True
            except BleUnavailable:
                self.on_state(BLUETOOTH, None, None)
                return False
        try:
            self.dev = Hidraw(want) if want else Hidraw()
            self.kind, self.dev_wired = kind, bool(want)
            return True
        except DeviceNotFound:
            self.on_state(SEM_DONGLE, None, None)
        except NoPermission as e:
            if want:        # cabo sem permissão: tenta o receptor
                try:
                    self.dev, self.kind, self.dev_wired = Hidraw(), "dongle", False
                    return True
                except (DeviceNotFound, NoPermission):
                    pass
            self.on_state(SEM_PERMISSAO, None, e.path)
        return False

    def _read(self, tries=3, pause=0.4):
        for _ in range(tries):
            try:
                cfg = read_config(self.dev)
            except OSError:
                self.dev.close()
                self.dev = None
                return None
            if cfg:
                return cfg
            time.sleep(pause)
        return None

    def _poll_battery(self):
        """Relatório de entrada `03 10 40 <estado> <%>`: estado 1 = normal, 3 = carregando (cabo).
        O receptor repete a cada ~2 s; no cabo o próprio mouse manda."""
        try:
            st = parse_status(self.dev.drain_input())
        except OSError:
            self.dev.close()
            self.dev = None
            return
        now = time.monotonic()
        if st:
            self._st, self._st_time = st, now
        elif self._st and now - self._st_time > BATTERY_STALE_S:
            self._st = None          # leitura velha: o mouse não está falando com este canal
        if self.on_battery:
            self.on_battery(*((self._st[0], battery_percent(self._st[1])) if self._st else (None, None)))

    def _do_write(self, cfg, sections, macros):
        cur = self._read(tries=4)
        if not cur:
            return False, "dormindo"
        for slot, m in macros.items():
            write_macro(self.dev, slot, m)
        for attempt in range(3):
            write_sections(self.dev, cfg, sections)
            time.sleep(1.0)
            back = self._read(tries=8, pause=0.7)
            if back and all(getattr(back, "packet_" + s)() == getattr(cfg, "packet_" + s)() for s in sections):
                return True, "ok"
        return False, "não confirmado"

    def run(self):
        while not self._halt.is_set():
            try:
                job = self.jobs.get(timeout=3.0)
            except queue.Empty:
                job = None
            if self._halt.is_set():
                break
            if job:
                # junta gravações pendentes (a mais nova vence; seções acumulam)
                if self.pending:
                    secs = tuple(dict.fromkeys(self.pending[1] + job[1]))
                    job = (job[0], secs, {**self.pending[2], **job[2]})
                self.pending = job
            if not self._open():
                continue
            self._poll_battery()
            if self.pending and self.kind == "ble" and (
                    not set(self.pending[1]) <= BLE_WRITE_SECTIONS or self.pending[2]):
                self.pending = None
                self.on_write_result(False, tr("Por Bluetooth só dá para gravar os tempos (suspensão e resposta dos botões): use o receptor 2.4G ou o cabo para o resto"))
            if self.pending:
                cfg, secs, macros = self.pending
                try:
                    ok, msg = self._do_write(cfg, secs, macros)
                except OSError:
                    self.dev.close()
                    self.dev = None
                    ok, msg = False, "erro de comunicação"
                if ok:
                    self.pending = None
                    self.on_write_result(True, tr("Alterações aplicadas no mouse"))
                else:
                    self.on_write_result(False, tr("Mouse dormindo — mexa nele para aplicar") if msg == "dormindo" else tr("Não consegui confirmar a gravação — tentando de novo"))
                    self.on_state(DORMINDO, None, self.dev.path if self.dev else None)
                    continue
            cfg = self._read()
            if cfg:
                self.on_state(CONECTADO, cfg, self.dev.path)
            elif self.dev:
                self.on_state(DORMINDO, None, self.dev.path)
