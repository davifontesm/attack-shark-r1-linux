"""Desenho do Attack Shark R1 (preto) com os 6 botões numerados."""
import math
import os

import cairo
import gi

gi.require_version("Gtk", "4.0")
from gi.repository import GObject, Gtk  # noqa: E402

# Optional picture of the mouse (transparent PNG, ~636x1196, top view). It is NOT shipped with the repository;
# drop your own at r1/assets/r1_preto.png. Without it a vector silhouette is drawn instead.
IMG_PATH = os.path.join(os.path.dirname(__file__), "assets", "r1_preto.png")
try:
    _IMG = cairo.ImageSurface.create_from_png(IMG_PATH)
    IW, IH = _IMG.get_width(), _IMG.get_height()
except (OSError, cairo.Error):
    _IMG = None
    IW, IH = 636, 1196
PAD = 40
W, H = IW + 2 * PAD, IH + 2 * PAD
# centros dos selos no espaço da imagem (posições dos botões físicos do R1)
BADGES = {1: (150, 270), 2: (480, 270), 3: (315, 220), 6: (315, 450), 4: (52, 450), 5: (54, 650)}
BADGES = {n: (x + PAD, y + PAD) for n, (x, y) in BADGES.items()}


class MouseView(Gtk.DrawingArea):
    __gsignals__ = {"botao-clicado": (GObject.SignalFlags.RUN_FIRST, None, (int,))}

    def __init__(self):
        super().__init__()
        self.set_content_width(int(W * 0.42))
        self.set_content_height(int(H * 0.42))
        self.set_draw_func(self._draw)
        self.selected = 0
        self.hover = 0
        self.dim = False
        self.dpi_text = ""
        self.labels = {}
        click = Gtk.GestureClick()
        click.connect("pressed", self._pressed)
        self.add_controller(click)
        motion = Gtk.EventControllerMotion()
        motion.connect("motion", self._motion)
        motion.connect("leave", lambda *a: self._set_hover(0))
        self.add_controller(motion)

    # --- geometria ---
    def _xf(self):
        w, h = self.get_width(), self.get_height()
        s = min(w / W, h / H)
        return s, (w - W * s) / 2, (h - H * s) / 2

    def _hit(self, x, y):
        s, ox, oy = self._xf()
        for n, (bx, by) in BADGES.items():
            if math.hypot((x - ox) / s - bx, (y - oy) / s - by) <= 34:
                return n
        return 0

    def _set_hover(self, n):
        if n != self.hover:
            self.hover = n
            self.queue_draw()

    def _motion(self, _c, x, y):
        self._set_hover(self._hit(x, y))

    def _pressed(self, _g, _n, x, y):
        n = self._hit(x, y)
        if n:
            self.selected = n
            self.queue_draw()
            self.emit("botao-clicado", n)

    def select(self, n):
        self.selected = n
        self.queue_draw()

    # --- desenho ---
    def _draw(self, _a, cr, w, h):
        s, ox, oy = self._xf()
        cr.translate(ox, oy)
        cr.scale(s, s)
        if self.dim:
            cr.push_group()

        # brilho laranja ao fundo + sombra suave sob o mouse
        glow = cairo.RadialGradient(W / 2, H * 0.62, 10, W / 2, H * 0.62, W * 0.62)
        glow.add_color_stop_rgba(0, 1.0, 0.42, 0.10, 0.22)
        glow.add_color_stop_rgba(0.55, 1.0, 0.42, 0.10, 0.06)
        glow.add_color_stop_rgba(1, 1.0, 0.42, 0.10, 0.0)
        cr.set_source(glow)
        cr.paint()
        sh = cairo.RadialGradient(W / 2, H * 0.58, 20, W / 2, H * 0.58, W * 0.45)
        sh.add_color_stop_rgba(0, 0, 0, 0, 0.55)
        sh.add_color_stop_rgba(1, 0, 0, 0, 0.0)
        cr.set_source(sh)
        cr.paint()

        # picture of the mouse (transparent PNG) or the vector silhouette
        if _IMG is not None:
            cr.set_source_surface(_IMG, PAD, PAD)
            cr.get_source().set_filter(cairo.FILTER_BEST)
            cr.paint()
        else:
            self._silhouette(cr)

        # selos numerados
        for n, (bx, by) in BADGES.items():
            sel = n == self.selected
            hov = n == self.hover
            r = 31 if (sel or hov) else 27
            cr.new_path()
            cr.arc(bx, by, r, 0, 2 * math.pi)
            if sel:
                cr.set_source_rgb(1.0, 0.36, 0.1)
            elif hov:
                cr.set_source_rgb(0.9, 0.3, 0.12)
            else:
                cr.set_source_rgba(0.85, 0.14, 0.12, 0.92)
            cr.fill_preserve()
            cr.set_source_rgba(1, 1, 1, 0.9 if sel else 0.45)
            cr.set_line_width(4 if sel else 2.5)
            cr.stroke()
            cr.set_source_rgb(1, 1, 1)
            cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
            cr.set_font_size(30)
            e = cr.text_extents(str(n))
            cr.move_to(bx - e.width / 2 - e.x_bearing, by - e.height / 2 - e.y_bearing)
            cr.show_text(str(n))
            cr.new_path()

        # rótulo com a função do botão (ao passar o mouse ou selecionado)
        for n in {self.hover, self.selected} - {0}:
            txt = self.labels.get(n)
            if not txt:
                continue
            bx, by = BADGES[n]
            cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
            cr.set_font_size(26)
            e = cr.text_extents(txt)
            bw, bh = e.width + 36, 48
            if bx < W * 0.2:
                lx, ly = min(bx + 44, W - bw - 8), by + 34
            else:
                lx, ly = min(max(bx - bw / 2, 8), W - bw - 8), by + 40
            self._rrect(cr, lx, ly, bw, bh, 24)
            cr.set_source_rgba(0.05, 0.05, 0.07, 0.92)
            cr.fill_preserve()
            cr.set_source_rgba(1.0, 0.42, 0.10, 0.9)
            cr.set_line_width(2.5)
            cr.stroke()
            cr.set_source_rgb(1, 1, 1)
            cr.move_to(lx + 18, ly + bh / 2 - e.height / 2 - e.y_bearing)
            cr.show_text(txt)
            cr.new_path()

        if self.dim:
            cr.pop_group_to_source()
            cr.paint_with_alpha(0.45)

    @staticmethod
    def _silhouette(cr):
        """Generic right-handed ergonomic mouse, in the same coordinate space as the picture."""
        cr.save()
        cr.translate(PAD, PAD)
        cr.new_path()
        cr.move_to(318, 90)
        cr.curve_to(470, 90, 560, 170, 585, 330)
        cr.curve_to(610, 520, 604, 760, 586, 900)
        cr.curve_to(570, 1080, 470, 1160, 330, 1160)
        cr.curve_to(190, 1160, 90, 1080, 72, 920)
        cr.curve_to(58, 800, 44, 700, 46, 600)
        cr.curve_to(40, 480, 30, 340, 62, 250)
        cr.curve_to(92, 150, 190, 90, 318, 90)
        cr.close_path()
        body = cairo.LinearGradient(60, 90, 590, 1160)
        body.add_color_stop_rgb(0, 0.27, 0.28, 0.31)
        body.add_color_stop_rgb(0.45, 0.13, 0.13, 0.15)
        body.add_color_stop_rgb(1, 0.05, 0.05, 0.06)
        cr.set_source(body)
        cr.fill_preserve()
        cr.set_source_rgba(1.0, 0.42, 0.10, 0.55)
        cr.set_line_width(5)
        cr.stroke()
        # button split, palm line and wheel
        cr.set_source_rgba(0, 0, 0, 0.7)
        cr.set_line_width(6)
        cr.move_to(318, 96)
        cr.line_to(318, 330)
        cr.stroke()
        cr.move_to(64, 330)
        cr.curve_to(200, 400, 440, 400, 584, 330)
        cr.stroke()
        MouseView._rrect(cr, 286, 150, 64, 130, 30)
        wheel = cairo.LinearGradient(0, 150, 0, 280)
        wheel.add_color_stop_rgb(0, 1.0, 0.69, 0.44)
        wheel.add_color_stop_rgb(1, 1.0, 0.35, 0.06)
        cr.set_source(wheel)
        cr.fill()
        cr.restore()

    @staticmethod
    def _rrect(cr, x, y, w, h, r):
        cr.new_sub_path()
        cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
        cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
        cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
        cr.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
        cr.close_path()
