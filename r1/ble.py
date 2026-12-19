"""Transporte Bluetooth LE do R1 (BlueZ via D-Bus), com a mesma interface do `Hidraw`.

Protocolo (decifrado do app oficial e confirmado no mouse real):
  * comandos  -> característica 0xFEE3 do serviço 0xFEE0 (os mesmos pacotes do USB, ID do relatório no 1º byte;
                 o relatório 06 (polling) não existe no modo Bluetooth)
  * respostas -> notificações da característica 0xFEE4
        `10 40 <estado> <nível>`   status/bateria (o relatório de entrada 03 do USB, sem o ID)
        `a0 <dump[3:120]>`         resposta do comando de leitura `a0 0a 80 00 01 ...`
Nunca escreve no serviço f000ffc0 (atualização de firmware).
"""
import time

from gi.repository import Gio, GLib

SERVICE_BASE = "-0000-1000-8000-00805f9b34fb"
GATT_CHAR = "org.bluez.GattCharacteristic1"


class BleUnavailable(Exception):
    pass


def _uuid(short):
    return "0000%s%s" % (short, SERVICE_BASE)


class BleDevice:
    def __init__(self):
        try:
            self.bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
            objs = self._call("/", "org.freedesktop.DBus.ObjectManager", "GetManagedObjects").unpack()[0]
        except GLib.Error as e:
            raise BleUnavailable(str(e))
        dev = next((p for p, i in objs.items() if "org.bluez.Device1" in i
                    and i["org.bluez.Device1"].get("Name", "").startswith("R1mouse")
                    and i["org.bluez.Device1"].get("Connected")), None)
        if not dev:
            raise BleUnavailable("mouse Bluetooth não conectado")
        self.path = "ble:" + dev.rsplit("/", 1)[-1]
        self.fd = True                      # só para compatibilidade com quem testa `dev.fd`
        self.char = {}
        self.mtu = 23                       # MTU padrão do ATT; o BlueZ informa o negociado na característica
        for p, i in objs.items():
            c = i.get(GATT_CHAR)
            if c and p.startswith(dev + "/"):
                for short in ("fee3", "fee4", "fee5"):
                    if c["UUID"] == _uuid(short):
                        self.char[short] = p
                        if short == "fee3":
                            self.mtu = int(c.get("MTU", 23))
        if "fee3" not in self.char or "fee4" not in self.char:
            raise BleUnavailable("serviço de configuração (0xFEE0) não encontrado")
        self._status = []                   # relatórios `03 10 40 st nível`
        self._replies = []                  # notificações `a0 ...`
        self._ctx = GLib.MainContext.new()  # a thread que usa o dispositivo itera este contexto
        self._ctx.push_thread_default()
        self._sub = self.bus.signal_subscribe("org.bluez", "org.freedesktop.DBus.Properties", "PropertiesChanged",
                                              None, GATT_CHAR, Gio.DBusSignalFlags.NONE, self._on_props, None)
        try:
            for short in ("fee4", "fee5"):
                if short in self.char:
                    self._call(self.char[short], GATT_CHAR, "StartNotify")
        except GLib.Error as e:
            self.close()
            raise BleUnavailable(str(e))

    # ------------------------------------------------------------------ D-Bus
    def _call(self, path, iface, method, args=None, timeout=5000):
        return self.bus.call_sync("org.bluez", path, iface, method, args, None, Gio.DBusCallFlags.NONE, timeout, None)

    def _on_props(self, conn, sender, path, iface, signal, params, _ud):
        ifc, changed, _ = params.unpack()
        if ifc != GATT_CHAR or "Value" not in changed:
            return
        v = bytes(changed["Value"])
        if len(v) == 4 and v[0] == 0x10 and v[1] == 0x40:
            self._status.append(bytes([0x03]) + v)
        elif v and v[0] == 0xA0:
            self._replies.append(v)

    def _pump(self, seconds):
        end = time.monotonic() + seconds
        while True:
            while self._ctx.iteration(False):
                pass
            if time.monotonic() >= end:
                return
            time.sleep(0.02)

    # ------------------------------------------------------------------ interface igual à do Hidraw
    def close(self):
        if getattr(self, "_sub", None) is not None:
            for short in ("fee4", "fee5"):
                if short in self.char:
                    try:
                        self._call(self.char[short], GATT_CHAR, "StopNotify")
                    except GLib.Error:
                        pass
            self.bus.signal_unsubscribe(self._sub)
            self._sub = None
            self._ctx.pop_thread_default()

    def drain_input(self):
        self._pump(0)
        out, self._status = self._status, []
        return out

    def set_feature(self, data: bytes):
        data = bytes(data)
        if data[0] == 0x06:                 # polling não existe no modo Bluetooth (o app oficial também não envia)
            return
        kind = "request" if len(data) <= self.mtu - 3 else "reliable"
        try:
            self._call(self.char["fee3"], GATT_CHAR, "WriteValue",
                       GLib.Variant("(aya{sv})", (list(data), {"type": GLib.Variant("s", kind)})), timeout=8000)
        except GLib.Error as e:
            raise OSError(str(e))

    def command(self, cmd: int, arg: int = 0, flag: int = 0, size: int = 8, tries: int = 10):
        """Equivalente ao `Hidraw.command`; só o dump de configuração (cmd 0x0A) existe por Bluetooth."""
        if cmd != 0x0A:
            return None
        self._pump(0)
        self._replies.clear()
        self.set_feature(bytes([0xA0, cmd, arg, 0x00, flag, 0, 0, 0]))
        end = time.monotonic() + 3.0
        while time.monotonic() < end:
            self._pump(0.05)
            for r in self._replies:
                if len(r) >= 100:           # `a0` + dump[3:120]
                    dump = bytes([0x0A, 0x80, 0x01]) + r[1:]
                    return dump.ljust(size, b"\0")[:size]
        return None
