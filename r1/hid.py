"""Acesso de baixo nível ao canal de configuração (hidraw) da dongle 2.4G do R1."""
import fcntl
import glob
import os
import time

VID, PID = 0x1D57, 0xFA60
CONFIG_INTERFACE = "02"  # interface vendor (feature reports); as outras são teclado/mouse


def _ioc(direction, nr, size):
    return (direction << 30) | (size << 16) | (ord("H") << 8) | nr


def HIDIOCSFEATURE(n):
    return _ioc(3, 0x06, n)


def HIDIOCGFEATURE(n):
    return _ioc(3, 0x07, n)


WIRED_PID = 0xFA61   # o mouse com o cabo USB plugado aparece com este PID


def bluetooth_mouse_present():
    """True se o R1 está conectado por Bluetooth (aparece como hidraw com HID_ID 0005 e nome R1mouse*)."""
    for node in glob.glob("/sys/class/hidraw/hidraw*"):
        try:
            ue = open(os.path.join(node, "device", "uevent")).read()
        except OSError:
            continue
        if "HID_ID=0005:" in ue and "HID_NAME=R1MOUSE" in ue.upper():
            return True
    return False


class DeviceNotFound(Exception):
    pass


class NoPermission(Exception):
    def __init__(self, path):
        super().__init__(path)
        self.path = path


def find_hidraw(pid=None):
    """Devolve o caminho /dev/hidrawN da interface de configuração do R1."""
    for node in sorted(glob.glob("/sys/class/hidraw/hidraw*")):
        dev = os.path.realpath(os.path.join(node, "device"))
        try:
            uevent = open(os.path.join(dev, "uevent")).read().upper()
            iface = open(os.path.join(dev, "..", "bInterfaceNumber")).read().strip()
        except OSError:
            continue
        if f"HID_ID=0003:{VID:08X}:{(pid or PID):08X}" in uevent and iface == CONFIG_INTERFACE:
            return "/dev/" + os.path.basename(node)
    raise DeviceNotFound("dongle do R1 não encontrada")


class Hidraw:
    def __init__(self, path=None):
        self.path = path or find_hidraw()
        try:
            self.fd = os.open(self.path, os.O_RDWR)
        except PermissionError as e:
            raise NoPermission(self.path) from e

    def close(self):
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None

    def drain_input(self):
        """Lê (sem bloquear) todos os relatórios de entrada pendentes; devolve a lista."""
        import select
        out = []
        while True:
            r, _, _ = select.select([self.fd], [], [], 0)
            if not r:
                return out
            out.append(os.read(self.fd, 64))

    def set_feature(self, data: bytes):
        buf = bytearray(data)
        fcntl.ioctl(self.fd, HIDIOCSFEATURE(len(buf)), buf)

    def get_feature(self, report_id: int, size: int) -> bytes:
        buf = bytearray(size)
        buf[0] = report_id
        n = fcntl.ioctl(self.fd, HIDIOCGFEATURE(size), buf)
        return bytes(buf[: n if isinstance(n, int) and n > 0 else size])

    # --- protocolo da dongle: comando no report 0xA0, resposta no report de mesmo número ---
    def command(self, cmd: int, arg: int = 0, flag: int = 0, size: int = 8, tries: int = 10):
        self.set_feature(bytes([0xA0, cmd, arg, 0x00, flag, 0, 0, 0]))
        for _ in range(tries):
            time.sleep(0.08)
            ack = self.get_feature(0xA0, 8)
            if ack[1] == 0x01:
                time.sleep(0.05)
                return self.get_feature(cmd, size)
        return None
