"""Interface do app (GTK4 + libadwaita), toda em português do Brasil."""
import os
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gio, GLib, Gtk  # noqa: E402

from . import profiles as prof
from .device import BLUETOOTH, CONECTADO, DORMINDO, SEM_DONGLE, SEM_PERMISSAO, Worker
from . import i18n
from .i18n import LANGS, set_language, tr
from .mouse_widget import MouseView
from . import keys as K
from .protocol import (ACTION_MACRO, ACTION_SHORTCUT, DPI_MAX, DPI_MIN, DPI_STEP, LOCKED_BUTTONS, MACRO_ANYKEY,
                       MACRO_COUNT, MACRO_HOLD, MACRO_MAX_EVENTS, N_STAGES, Config, Macro, button_raw,
                       macro_slot_for, set_button_raw, set_macro_action, set_shortcut)

APP_ID = "io.github.attacksharkr1"

# Ações que o usuário pode escolher (código, rótulo). Todas reconhecidas pelo app oficial lendo o mouse.
CHOICES = [
    (0x01, tr("Desativado")), (0x02, tr("Clique esquerdo")), (0x03, tr("Clique direito")), (0x04, tr("Botão do meio")),
    (0x05, tr("Voltar")), (0x06, tr("Avançar")), (0x07, tr("Clique duplo")), (0x08, tr("Botão de disparo")),
    (0x09, tr("Rolar para cima")), (0x0A, tr("Rolar para baixo")),
    (0x0B, tr("Rolar para a esquerda")), (0x0C, tr("Rolar para a direita")),
    (0x0D, tr("DPI: alternar estágio")), (0x0E, tr("DPI: aumentar")), (0x0F, tr("DPI: diminuir")),
    (0x15, tr("Mídia: abrir player")), (0x16, tr("Mídia: faixa anterior")), (0x17, tr("Mídia: próxima faixa")),
    (0x18, tr("Mídia: tocar/pausar")), (0x19, tr("Mídia: parar")), (0x1A, tr("Mídia: mudo")),
    (0x1B, tr("Mídia: volume +")), (0x1C, tr("Mídia: volume −")),
    (0x25, tr("Navegador: página inicial")), (0x26, tr("Navegador: pesquisar")), (0x21, tr("Navegador: voltar página")),
    (0x22, tr("Navegador: parar carregamento")), (0x24, tr("Navegador: atualizar")),
    (0x20, tr("Navegador: avançar página")), (0x10, tr("Easy Aim (tecla de mira)")),
    (0x1E, tr("Abrir e-mail")), (0x1D, tr("Abrir calculadora")), (0x23, tr("Abrir Meu Computador")),
]
PARAMS = {0x10: (0x00, 0x03)}   # Easy Aim = `10 00 03` (bytes fixos na tabela do app oficial)
BUTTON_NAMES = {1: tr("Botão esquerdo"), 2: tr("Botão direito"), 3: tr("Botão da roda (clique)"),
                4: tr("Lateral de cima"), 5: tr("Lateral de baixo"), 6: tr("Botão sob a roda")}
POLL_LIST = [125, 250, 500, 1000]
POLL_HINT = {125: tr("economia de energia"), 250: "equilibrado", 500: tr("rápido"), 1000: "e-sports"}


def fmt_min(m):
    if m < 1:
        return tr("30 segundos")
    return tr("{} min").format(f"{m:g}".replace(".", "," if i18n.LANG == "pt" else "."))


class Window(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Attack Shark R1", default_width=1120, default_height=740)
        self.add_css_class("r1")
        self.set_icon_name(APP_ID)
        self.cfg = Config()
        self.connected = False
        self._lockable = []        # controls that change the mouse: usable only while it is connected
        self._ble_locked = []      # also locked over Bluetooth (polling rate and macros cannot be written there)
        self._apply_btns = []
        self._loading = False
        self._dirty = set()
        self._timer = 0
        self._profiles = prof.load_all()
        self.macros, self.assigned = prof.load_macros()
        self._macro_up = {}
        self.cabo = False
        self._last_state = SEM_DONGLE

        self.worker = Worker(lambda *a: GLib.idle_add(self._on_state, *a),
                             lambda ok, msg: GLib.idle_add(self._on_write, ok, msg),
                             lambda st, pct: GLib.idle_add(self._on_battery, st, pct))
        self._build()
        self._update_status(SEM_DONGLE, None)
        if os.environ.get('R1_PAGE'):
            self.stack.set_visible_child_name(os.environ['R1_PAGE'])
        self.connect("close-request", self._close)
        self.worker.start()

    # ------------------------------------------------------------------ construção
    def _build(self):
        self.toasts = Adw.ToastOverlay()
        self.set_content(self.toasts)
        root = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        self.toasts.set_child(root)

        # ----- painel esquerdo: mouse
        side = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        side.add_css_class("r1-side")
        side.set_size_request(330, -1)
        side.set_margin_start(0)
        brand = Gtk.Box(spacing=12, margin_top=24, margin_start=24, margin_end=24)
        bar = Gtk.Box()
        bar.add_css_class("r1-accent")
        bar.set_size_request(4, -1)
        names = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        t1 = Gtk.Label(label="ATTACK SHARK", xalign=0)
        t1.add_css_class("r1-brand")
        t2 = Gtk.Label(label="R1", xalign=0)
        t2.add_css_class("r1-model")
        names.append(t1)
        names.append(t2)
        brand.append(bar)
        brand.append(names)
        sub = Gtk.Label(label=tr("Configurador para Linux"), xalign=0, margin_start=24, margin_top=2)
        sub.add_css_class("r1-sub")
        self.status = Gtk.Label(label="", xalign=0, halign=Gtk.Align.START, margin_start=24, margin_top=10)
        self.status.add_css_class("pill")
        # bloco da bateria: % grande + barra
        self.battery = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin_start=24, margin_end=24, margin_top=8)
        top = Gtk.Box(spacing=8)
        self.bat_pct = Gtk.Label(label="", xalign=0)
        self.bat_pct.add_css_class("r1-bat-pct")
        self.bat_txt = Gtk.Label(label="", xalign=0, hexpand=True, valign=Gtk.Align.END)
        self.bat_txt.add_css_class("r1-sub")
        top.append(self.bat_pct)
        top.append(self.bat_txt)
        self.bat_bar = Gtk.LevelBar(min_value=0, max_value=100, mode=Gtk.LevelBarMode.CONTINUOUS)
        self.bat_bar.add_css_class("r1-bat")
        self.battery.append(top)
        self.battery.append(self.bat_bar)
        self.battery.set_visible(False)
        self.mouse = MouseView()
        self.mouse.set_vexpand(True)
        self.mouse.set_margin_top(6)
        self.mouse.set_margin_bottom(12)
        self.mouse.connect("botao-clicado", self._on_badge)
        self.mouse_hint = Gtk.Label(label=tr("Clique num número para configurar o botão"), margin_bottom=18)
        self.mouse_hint.add_css_class("r1-sub")
        for w in (brand, sub, self.status, self.battery, self.mouse, self.mouse_hint):
            side.append(w)
        root.append(side)

        # ----- painel direito: páginas
        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True)
        root.append(right)
        header = Adw.HeaderBar()
        header.add_css_class("flat")
        self.stack = Adw.ViewStack()
        self.tabs = Gtk.Box(spacing=4)
        self.tabs.add_css_class("r1-tabs")
        header.set_title_widget(self.tabs)
        menu = Gio.Menu()
        lang_menu = Gio.Menu()
        for code, name in LANGS.items():
            lang_menu.append(name, f"app.idioma('{code}')")
        menu.append_submenu(tr("Idioma"), lang_menu)
        menu.append(tr("Sobre"), "app.sobre")
        mb = Gtk.MenuButton(icon_name="open-menu-symbolic", menu_model=menu, tooltip_text=tr("Menu"))
        header.pack_end(mb)
        right.append(header)
        self.banner = Adw.Banner(revealed=False)
        self.banner.connect("button-clicked", self._banner_clicked)
        right.append(self.banner)
        right.append(self.stack)
        self.stack.set_vexpand(True)

        self._page_buttons()
        self._page_macros()
        self._page_dpi()
        self._page_perf()
        self._page_power()
        self._page_profiles()
        self._build_tabs()

    def _build_tabs(self):
        self.tab_btns = {}
        first = None
        pages = self.stack.get_pages()
        for i in range(pages.get_n_items()):
            pg = pages.get_item(i)
            btn = Gtk.ToggleButton()
            box = Gtk.Box(spacing=6)
            box.append(Gtk.Image.new_from_icon_name(pg.get_icon_name()))
            box.append(Gtk.Label(label=pg.get_title()))
            btn.set_child(box)
            btn.add_css_class("r1-tab")
            if first:
                btn.set_group(first)
            else:
                first = btn
            btn.connect("toggled", lambda b, n=pg.get_name(): b.get_active() and self.stack.set_visible_child_name(n))
            self.tabs.append(btn)
            self.tab_btns[pg.get_name()] = btn
        self.stack.connect("notify::visible-child-name", self._sync_tabs)
        self._sync_tabs()

    def _sync_tabs(self, *_):
        n = self.stack.get_visible_child_name()
        if n in self.tab_btns:
            self.tab_btns[n].set_active(True)

    def _page(self, name, title, icon, content):
        scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        clamp = Adw.Clamp(maximum_size=640, margin_top=12, margin_bottom=24, margin_start=18, margin_end=18)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)
        for c in content:
            box.append(c)
        clamp.set_child(box)
        scroll.set_child(clamp)
        p = self.stack.add_titled(scroll, name, title)
        p.set_icon_name(icon)

    @staticmethod
    def _note(text):
        l = Gtk.Label(label=text, wrap=True, xalign=0)
        l.add_css_class("card-note")
        return l

    # --- Botões
    def _page_buttons(self):
        g = Adw.PreferencesGroup(title=tr("Função de cada botão"),
                                 description=tr("Os botões 1 a 3 são fixos (o app oficial também os trava). Os botões 4, 5 e 6 podem ser trocados."))
        self.btn_rows = {}
        self.N_CH = len(CHOICES)
        names = [label for _, label in CHOICES] + [tr("Atalho de teclado…"), tr("Macro…")]
        for b in range(1, 7):
            row = Adw.ComboRow(title=f"{b}. {BUTTON_NAMES[b]}", model=Gtk.StringList.new(names))
            row.set_sensitive(b not in LOCKED_BUTTONS)
            row.connect("notify::selected", self._on_button_row, b)
            g.add(row)
            self.btn_rows[b] = row
        note = self._note(tr("Atalhos, macros (teclas e cliques) e as ações da lista foram testados no mouse real. O botão de disparo "
                          "age como um clique esquerdo enquanto você segura."))
        self._lockable.append(g)
        self._page("botoes", tr("Botões"), "input-mouse-symbolic", [g, note])

    # --- Macros
    MODES = [tr("Repetir N vezes"), tr("Repetir até apertar qualquer tecla"), tr("Repetir enquanto segurar o botão")]

    def _page_macros(self):
        self.macro_group = Adw.PreferencesGroup(title=tr("Seus macros"),
                                                description=tr("Grave uma sequência de teclas com os atrasos reais e atribua a um botão (aba Botões)."))
        self.macro_rows = []
        new = Gtk.Button(label=tr("Novo macro…"), halign=Gtk.Align.START)
        new.add_css_class("suggested-action")
        new.connect("clicked", lambda _b: self._macro_editor(None))
        note = self._note(tr("Cada botão guarda um macro de até 48 eventos (tecla apertada ou solta). Os atrasos vão em passos de 10 ms (10 a 1270 ms). "
                          "Use “Inserir clique” para pôr cliques do mouse no macro."))
        self._ble_locked += [new, self.macro_group]
        self._page("macros", tr("Macros"), "media-record-symbolic", [new, self.macro_group, note])
        self._render_macros()

    def _macro_summary(self, m):
        keys = " ".join(f"{'↓' if dn else '↑'}{K.label(k)}" for k, dn, _ in m.events[:8])
        more = " …" if len(m.events) > 8 else ""
        return f"{self.MODES[m.mode]}" + (f" ({m.loops}×)" if m.mode == MACRO_COUNT else "") + " · " + tr("{} eventos: {}{}").format(len(m.events), keys, more)

    def _render_macros(self):
        for r in self.macro_rows:
            self.macro_group.remove(r)
        self.macro_rows = []
        if not self.macros:
            r = Adw.ActionRow(title=tr("Nenhum macro ainda"), subtitle=tr("Clique em “Novo macro…” e grave suas teclas."))
            self.macro_group.add(r)
            self.macro_rows.append(r)
        for name in sorted(self.macros):
            m = self.macros[name]
            r = Adw.ActionRow(title=GLib.markup_escape_text(name), subtitle=GLib.markup_escape_text(self._macro_summary(m)))
            edit = Gtk.Button(icon_name="document-edit-symbolic", valign=Gtk.Align.CENTER, tooltip_text=tr("Editar"))
            edit.add_css_class("flat")
            edit.connect("clicked", lambda _b, n=name: self._macro_editor(n))
            rm = Gtk.Button(icon_name="user-trash-symbolic", valign=Gtk.Align.CENTER, tooltip_text=tr("Excluir"))
            rm.add_css_class("flat")
            rm.connect("clicked", lambda _b, n=name: self._macro_delete(n))
            r.add_suffix(edit)
            r.add_suffix(rm)
            self.macro_group.add(r)
            self.macro_rows.append(r)

    def _macro_delete(self, name):
        self.macros.pop(name, None)
        self.assigned = {b: n for b, n in self.assigned.items() if n != name}
        prof.save_macros(self.macros, self.assigned)
        self._render_macros()

    def _macro_editor(self, name):
        from gi.repository import Gdk
        m = Macro.from_dict(self.macros[name].to_dict()) if name else Macro(name=tr("Macro {}").format(len(self.macros) + 1))
        rec = {"on": False, "pressed": set(), "last": 0, "raw": []}   # raw: [t_ms, usb, down]

        dlg = Adw.Dialog(title=tr("Editar macro") if name else tr("Novo macro"), content_width=520, content_height=620)
        tv = Adw.ToolbarView()
        tv.add_top_bar(Adw.HeaderBar())
        dlg.set_child(tv)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14, margin_top=12, margin_bottom=16, margin_start=16, margin_end=16)
        tv.set_content(box)

        g = Adw.PreferencesGroup()
        name_row = Adw.EntryRow(title=tr("Nome"), text=m.name)
        mode_row = Adw.ComboRow(title=tr("Reprodução"), model=Gtk.StringList.new(self.MODES))
        mode_row.set_selected(m.mode)
        loops_row = Adw.SpinRow.new_with_range(1, 255, 1)
        loops_row.set_title(tr("Repetições"))
        loops_row.set_value(m.loops)
        loops_row.set_sensitive(m.mode == MACRO_COUNT)
        mode_row.connect("notify::selected", lambda r, _p: loops_row.set_sensitive(r.get_selected() == MACRO_COUNT))
        for r in (name_row, mode_row, loops_row):
            g.add(r)
        box.append(g)

        rec_btn = Gtk.ToggleButton(label=tr("●  Gravar teclas"))
        rec_btn.add_css_class("destructive-action")
        hint = Gtk.Label(label=tr("Clique em Gravar e digite. O tempo entre as teclas é gravado."), xalign=0, wrap=True)
        hint.add_css_class("r1-sub")
        box.append(rec_btn)
        box.append(hint)

        mrow = Gtk.Box(spacing=6)
        mrow.append(Gtk.Label(label=tr("Inserir clique:"), xalign=0))
        for code, txt in ((0xF1, tr("Esq.")), (0xF2, tr("Dir.")), (0xF3, tr("Meio")), (0xF4, tr("Voltar")), (0xF5, tr("Avançar"))):
            bt = Gtk.Button(label=txt)
            bt.add_css_class("flat")
            bt.connect("clicked", lambda _b, c=code: ins_click(c))
            mrow.append(bt)
        box.append(mrow)

        evl = Gtk.Label(xalign=0, yalign=0, wrap=True, selectable=False)
        evl.add_css_class("monospace")
        sc = Gtk.ScrolledWindow(vexpand=True, min_content_height=160)
        sc.set_child(evl)
        box.append(sc)

        def redraw():
            if not m.events:
                evl.set_label(tr("(nenhum evento)"))
                return
            evl.set_label("\n".join(f"{i + 1:>2}. {tr('apertar') if dn else tr('soltar'):<8}  {K.label(k):<12} +{dl} ms"
                                     for i, (k, dn, dl) in enumerate(m.events)))
        redraw()

        row = Gtk.Box(spacing=8)
        undo = Gtk.Button(label=tr("Apagar último"))
        clear = Gtk.Button(label=tr("Limpar"))
        save = Gtk.Button(label=tr("Salvar macro"))
        save.add_css_class("suggested-action")
        save.set_hexpand(True)
        for w in (undo, clear, save):
            row.append(w)
        box.append(row)

        def finish_recording():
            raw = rec["raw"]
            ev = []
            for i, (t, k, dn) in enumerate(raw):
                nxt = raw[i + 1][0] if i + 1 < len(raw) else t + 10
                ev.append((k, dn, max(10, min(1270, int(round((nxt - t) / 10.0) * 10)))))
            m.events = (m.events + ev)[:MACRO_MAX_EVENTS]
            rec["raw"] = []
            redraw()

        def ins_click(code):
            if len(m.events) + 2 > MACRO_MAX_EVENTS:
                return
            m.events += [(code, True, 50), (code, False, 50)]
            redraw()

        def toggled(btn):
            rec["on"] = btn.get_active()
            btn.set_label(tr("■  Parar gravação") if rec["on"] else tr("●  Gravar teclas"))
            if rec["on"]:
                rec["raw"], rec["pressed"] = [], set()
                m.events = []
                redraw()
                dlg.grab_focus()
            else:
                finish_recording()
        rec_btn.connect("toggled", toggled)

        kc = Gtk.EventControllerKey()
        kc.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)

        def now():
            return GLib.get_monotonic_time() / 1000.0

        def kp(_c, keyval, _code, _st):
            if not rec["on"]:
                return False
            usb = K.usb_from_name(Gdk.keyval_name(keyval), allow_mods=True)
            if usb is None or usb in rec["pressed"] or len(rec["raw"]) >= MACRO_MAX_EVENTS:
                return True
            rec["pressed"].add(usb)
            rec["raw"].append((now(), usb, True))
            return True

        def kr(_c, keyval, _code, _st):
            if not rec["on"]:
                return
            usb = K.usb_from_name(Gdk.keyval_name(keyval), allow_mods=True)
            if usb is None or usb not in rec["pressed"] or len(rec["raw"]) >= MACRO_MAX_EVENTS:
                return
            rec["pressed"].discard(usb)
            rec["raw"].append((now(), usb, False))
        kc.connect("key-pressed", kp)
        kc.connect("key-released", kr)
        dlg.add_controller(kc)

        def do_undo(_b):
            if m.events:
                m.events.pop()
                redraw()

        def do_clear(_b):
            m.events = []
            redraw()

        def do_save(_b):
            if rec["on"]:
                rec_btn.set_active(False)
            nm = name_row.get_text().strip() or "Macro"
            if not m.events:
                self.toasts.add_toast(Adw.Toast.new(tr("Grave ao menos uma tecla")))
                return
            m.name, m.mode, m.loops = nm, mode_row.get_selected(), int(loops_row.get_value())
            if name and name != nm:
                self.macros.pop(name, None)
                self.assigned = {b: (nm if n == name else n) for b, n in self.assigned.items()}
            self.macros[nm] = m
            prof.save_macros(self.macros, self.assigned)
            # se o macro está num botão, reenviar ao mouse
            for b, n in self.assigned.items():
                if n == nm and button_raw(self.cfg, b)[0] == ACTION_MACRO:
                    self._macro_up[macro_slot_for(b)] = m
                    self._touch("08")
            self._render_macros()
            self._load_ui()
            dlg.close()
        undo.connect("clicked", do_undo)
        clear.connect("clicked", do_clear)
        save.connect("clicked", do_save)
        dlg.present(self)

    # --- DPI
    def _page_dpi(self):
        g = Adw.PreferencesGroup(title=tr("Estágios de DPI"),
                                 description=tr("O botão de rádio marca o estágio ativo. Acima de ~10.800 a sensibilidade anda em passos de 85."))
        self.dpi_scales, self.dpi_labels, self.dpi_radios = [], [], []
        first = None
        for i in range(N_STAGES):
            row = Adw.ActionRow(title=tr("Estágio {}").format(i + 1))
            radio = Gtk.CheckButton(valign=Gtk.Align.CENTER, tooltip_text=tr("Usar este estágio agora"))
            if first:
                radio.set_group(first)
            else:
                first = radio
            radio.connect("toggled", self._on_stage_radio, i)
            row.add_prefix(radio)
            scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, DPI_MIN, DPI_MAX, DPI_STEP)
            scale.set_size_request(240, -1)
            scale.set_valign(Gtk.Align.CENTER)
            scale.set_draw_value(False)
            lab = Gtk.Label(label="1000")
            lab.add_css_class("dpi-val")
            lab.set_xalign(1)
            scale.connect("value-changed", self._on_dpi_scale, i)
            row.add_suffix(scale)
            row.add_suffix(lab)
            g.add(row)
            self.dpi_scales.append(scale)
            self.dpi_labels.append(lab)
            self.dpi_radios.append(radio)
        self._lockable.append(g)
        self._page("dpi", "DPI", "speedometer-symbolic", [g])

    # --- Desempenho
    def _page_perf(self):
        g1 = Adw.PreferencesGroup(title=tr("Taxa de relatório (polling)"))
        self.poll_row = Adw.ComboRow(title=tr("Taxa"), subtitle=tr("Quantas vezes por segundo o mouse informa a posição"),
                                     model=Gtk.StringList.new([f"{hz} Hz — {POLL_HINT[hz]}" for hz in POLL_LIST]))
        self.poll_row.connect("notify::selected", self._on_poll)
        g1.add(self.poll_row)
        g2 = Adw.PreferencesGroup(title=tr("Sensor e botões"))
        self.deb_row = Adw.SpinRow.new_with_range(4, 50, 2)
        self.deb_row.set_title(tr("Tempo de resposta dos botões"))
        self.deb_row.set_subtitle(tr("Debounce em milissegundos — menor é mais rápido, maior evita duplo-clique indesejado"))
        self.deb_row.connect("notify::value", self._on_debounce)
        self.ripple_row = Adw.SwitchRow(title=tr("Controle de ondulação (Ripple)"), subtitle=tr("Suaviza o movimento em DPI alto"))
        self.ripple_row.connect("notify::active", self._on_ripple)
        self.angle_row = Adw.SwitchRow(title=tr("Alinhamento de ângulo (Angle Snap)"), subtitle=tr("Endireita linhas retas — ruim para jogos"))
        self.angle_row.connect("notify::active", self._on_angle)
        for r in (self.deb_row, self.ripple_row, self.angle_row):
            g2.add(r)
        self._lockable.append(g2)
        self._ble_locked.append(g1)
        self._page("desempenho", tr("Ajustes"), "applications-games-symbolic", [g1, g2])

    # --- Energia
    def _page_power(self):
        g = Adw.PreferencesGroup(title=tr("Economia de energia"),
                                 description=tr("Quanto tempo parado até o mouse dormir. Depois de dormir, é preciso mexer nele para voltar."))
        self.sleep_row = Adw.SpinRow.new_with_range(0.5, 30, 0.5)
        self.sleep_row.set_title(tr("Suspensão"))
        self.sleep_row.set_digits(1)
        self.sleep_row.set_subtitle(tr("Tempo parado até entrar em suspensão (minutos)"))
        self.sleep_row.connect("notify::value", self._on_sleep)
        self.deep_row = Adw.SpinRow.new_with_range(1, 60, 1)
        self.deep_row.set_title(tr("Suspensão profunda"))
        self.deep_row.set_subtitle(tr("Tempo até desligar quase tudo para poupar a bateria (minutos)"))
        self.deep_row.connect("notify::value", self._on_deep)
        g.add(self.sleep_row)
        g.add(self.deep_row)
        gb = Adw.PreferencesGroup(title=tr("Bateria"))
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        card.add_css_class("r1-card")
        top = Gtk.Box(spacing=14)
        self.en_pct = Gtk.Label(label="—", xalign=0)
        self.en_pct.add_css_class("r1-bat-pct")
        self.en_pct.add_css_class("big")
        info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER)
        self.en_state = Gtk.Label(label=tr("Aguardando o mouse informar…"), xalign=0)
        self.en_state.add_css_class("heading")
        hint = Gtk.Label(label=tr("O receptor envia o nível sozinho, a cada poucos segundos."), xalign=0, wrap=True)
        hint.add_css_class("r1-sub")
        info.append(self.en_state)
        info.append(hint)
        top.append(self.en_pct)
        top.append(info)
        self.en_bar = Gtk.LevelBar(min_value=0, max_value=100, mode=Gtk.LevelBarMode.CONTINUOUS)
        self.en_bar.add_css_class("r1-bat")
        card.append(top)
        card.append(self.en_bar)
        gb.add(card)
        self._lockable.append(g)
        self._page("energia", tr("Energia"), "battery-symbolic", [gb, g])

    # --- Perfis
    def _page_profiles(self):
        self.prof_group = Adw.PreferencesGroup(title=tr("Perfis salvos neste computador"),
                                               description=tr("O mouse não guarda perfis; eles ficam em ~/.config/attack-shark-r1."))
        self.prof_rows = []
        btns = Gtk.Box(spacing=8, halign=Gtk.Align.START)
        save = Gtk.Button(label=tr("Salvar configuração atual…"))
        save.add_css_class("suggested-action")
        save.connect("clicked", self._save_profile_dialog)
        imp = Gtk.Button(label=tr("Importar arquivo…"))
        imp.connect("clicked", self._import_profile)
        btns.append(save)
        btns.append(imp)
        self._page("perfis", tr("Perfis"), "document-save-symbolic", [btns, self.prof_group])
        self._render_profiles()

    def _render_profiles(self):
        for r in self.prof_rows:
            self.prof_group.remove(r)
        self.prof_rows = []
        self._apply_btns = []
        if not self._profiles:
            r = Adw.ActionRow(title=tr("Nenhum perfil salvo ainda"), subtitle=tr("Ajuste o mouse e use “Salvar configuração atual”."))
            self.prof_group.add(r)
            self.prof_rows.append(r)
        for name in sorted(self._profiles):
            r = Adw.ActionRow(title=GLib.markup_escape_text(name), subtitle=self._summary(self._profiles[name]))
            apply = Gtk.Button(label=tr("Carregar"), valign=Gtk.Align.CENTER, sensitive=self.connected,
                               tooltip_text=tr("Grava este perfil no mouse"))
            apply.connect("clicked", lambda _b, n=name: self._apply_profile(n))
            self._apply_btns.append(apply)
            exp = Gtk.Button(icon_name="document-send-symbolic", valign=Gtk.Align.CENTER, tooltip_text=tr("Exportar"))
            exp.add_css_class("flat")
            exp.connect("clicked", lambda _b, n=name: self._export_profile(n))
            rm = Gtk.Button(icon_name="user-trash-symbolic", valign=Gtk.Align.CENTER, tooltip_text=tr("Excluir"))
            rm.add_css_class("flat")
            rm.connect("clicked", lambda _b, n=name: self._delete_profile(n))
            for b in (rm, exp, apply):
                r.add_suffix(b)
            self.prof_group.add(r)
            self.prof_rows.append(r)

    @staticmethod
    def _summary(d):
        dpi = d.get("dpi", [])
        return f"DPI {'/'.join(str(x) for x in dpi)} · {d.get('polling', '?')} Hz"

    # ------------------------------------------------------------------ estado do mouse
    def _on_state(self, state, cfg, path):
        self._update_status(state, path)
        if state == CONECTADO and cfg and not self._dirty and not self._timer:
            self.cfg = cfg
            self._load_ui()
        return False

    def _on_battery(self, estado, pct):
        if pct is None:        # sem leitura recente: não mostra um valor velho
            if self.cabo:
                self.cabo = False
                self._update_status(self._last_state, None)
            self.battery.set_visible(False)
            self.en_pct.set_label("—")
            self.en_state.set_label(tr("Sem leitura da bateria"))
            self.en_bar.set_value(0)
            for c in ("ok", "warn", "bad"):
                self.en_bar.remove_css_class(c)
                self.en_pct.remove_css_class(c)
            return False
        # estado 1 = normal; 2 e 3 = carregando/cabo (confirmar no hardware)
        carregando = estado in (2, 3)
        if carregando != self.cabo:
            self.cabo = carregando
            self._update_status(self._last_state, None)
        self.bat_pct.set_label(f"{pct}%")
        self.bat_txt.set_label(tr("⚡ carregando") if carregando else "")
        self.bat_bar.set_value(pct)
        cls = "ok" if carregando or pct > 30 else ("warn" if pct > 15 else "bad")
        for c in ("ok", "warn", "bad"):
            self.bat_bar.remove_css_class(c)
            self.bat_pct.remove_css_class(c)
        self.bat_bar.add_css_class(cls)
        self.bat_pct.add_css_class(cls)
        self.battery.set_visible(True)
        self.en_pct.set_label(f"{pct}%")
        self.en_state.set_label(tr("Carregando pelo cabo") if carregando else tr("Usando a bateria"))
        self.en_bar.set_value(pct)
        for c in ("ok", "warn", "bad"):
            self.en_bar.remove_css_class(c)
            self.en_pct.remove_css_class(c)
        self.en_bar.add_css_class(cls)
        self.en_pct.add_css_class(cls)
        return False

    def _update_status(self, state, path):
        self._last_state = state
        self.connected = state == CONECTADO
        ble = (path or "").startswith("ble:")
        for w in self._lockable + self._apply_btns:
            w.set_sensitive(self.connected)
        for w in self._ble_locked:
            w.set_sensitive(self.connected and not ble)
        txt, css = {
            CONECTADO: ((tr("● Conectado por Bluetooth"), "ok") if (path or "").startswith("ble:")
                        else (tr("● Conectado pelo cabo"), "ok") if self.cabo else (tr("● Conectado"), "ok")),
            DORMINDO: ((tr("● Cabo — aguardando o mouse"), "warn") if self.cabo else (tr("● Mouse dormindo — mexa nele"), "warn")),
            BLUETOOTH: (tr("● Bluetooth (sem configuração)"), "warn"),
            SEM_DONGLE: (tr("● Receptor não encontrado"), "bad"),
            SEM_PERMISSAO: (tr("● Sem permissão de acesso"), "bad"),
        }[state]
        self.status.set_label(txt)
        for c in ("ok", "warn", "bad"):
            self.status.remove_css_class(c)
        self.status.add_css_class(css)
        self.mouse.dim = state in (SEM_DONGLE, SEM_PERMISSAO, BLUETOOTH)
        self.mouse.queue_draw()
        if state == SEM_PERMISSAO:
            self.banner.set_title(tr("O sistema não deixou o app acessar o mouse. Instale a regra de acesso (udev) e reconecte o receptor."))
            self.banner.set_button_label(tr("Como instalar"))
            self.banner.set_revealed(True)
        elif state == SEM_DONGLE:
            self.banner.set_title(tr("Receptor 2.4G do R1 não encontrado. Conecte o receptor USB e ligue o mouse."))
            self.banner.set_button_label("")
            self.banner.set_revealed(True)
        elif state == BLUETOOTH:
            self.banner.set_title(tr("O mouse está em modo Bluetooth. As configurações só podem ser lidas e alteradas pelo receptor 2.4G ou pelo cabo USB: troque o modo do mouse ou plugue o cabo."))
            self.banner.set_button_label("")
            self.banner.set_revealed(True)
        elif state == DORMINDO and self.cabo:
            self.banner.set_title(tr("Mouse no cabo: aguardando resposta dele. Se não responder, desplugue e use o modo receptor."))
            self.banner.set_button_label("")
            self.banner.set_revealed(True)
        elif state == DORMINDO:
            self.banner.set_title(tr("O mouse está dormindo. Mova-o ou clique para acordá-lo e poder mudar as configurações."))
            self.banner.set_button_label("")
            self.banner.set_revealed(True)
        elif state == CONECTADO and (path or "").startswith("ble:"):
            self.banner.set_title(tr("Bluetooth: dá para ver e gravar DPI, botões e tempos. Macros e taxa de polling só pelo receptor 2.4G ou pelo cabo."))
            self.banner.set_button_label("")
            self.banner.set_revealed(True)
        else:
            self.banner.set_revealed(False)

    def _banner_clicked(self, _b):
        d = Adw.AlertDialog(heading=tr("Regra de acesso ao mouse"),
                            body=tr("Rode no terminal, dentro da pasta onde você baixou o repositório:\n\n    ./install.sh\n\nEle pede sua senha uma vez para copiar a regra udev. Depois desconecte e reconecte o receptor USB."))
        d.add_response("ok", tr("Entendi"))
        d.present(self)

    def _on_write(self, ok, msg):
        if ok:
            self.toasts.add_toast(Adw.Toast.new(msg))
        else:
            t = Adw.Toast.new(msg)
            t.set_timeout(4)
            self.toasts.add_toast(t)
        return False

    def _load_ui(self):
        self._loading = True
        c = self.cfg
        dpis = c.dpi
        for i in range(N_STAGES):
            self.dpi_scales[i].set_value(dpis[i])
            self.dpi_labels[i].set_label(str(dpis[i]))
        self.dpi_radios[c.active_stage].set_active(True)
        self._mark_active_label()
        self.poll_row.set_selected(POLL_LIST.index(c.polling) if c.polling in POLL_LIST else 3)
        self.deb_row.set_value(c.debounce_ms)
        self.ripple_row.set_active(c.ripple)
        self.angle_row.set_active(c.angle_snap)
        self.sleep_row.set_value(c.sleep_minutes)
        self.deep_row.set_value(c.deep_sleep_minutes)
        codes = [code for code, _ in CHOICES]
        for b in range(1, 7):
            raw = button_raw(c, b)
            row = self.btn_rows[b]
            model = row.get_model()
            sc_text, mc_text = tr("Atalho de teclado…"), tr("Macro…")
            if raw[0] == ACTION_SHORTCUT:
                sc_text = tr("Atalho: ") + K.mods_label(raw[1], raw[2])
                sel = self.N_CH
            elif raw[0] == ACTION_MACRO:
                mc_text = tr("Macro: ") + (self.assigned.get(b) or tr("gravado no mouse"))
                sel = self.N_CH + 1
            else:
                sel = codes.index(raw[0]) if raw[0] in codes else 0
            model.splice(self.N_CH, 2, [sc_text, mc_text])
            row.set_selected(sel)
            self.mouse.labels[b] = model.get_string(sel)
        self.mouse.queue_draw()
        self._loading = False

    def _mark_active_label(self):
        a = self.cfg.active_stage
        for i, l in enumerate(self.dpi_labels):
            (l.add_css_class if i == a else l.remove_css_class)("dpi-active")

    # ------------------------------------------------------------------ edições -> mouse
    def _touch(self, *sections):
        if self._loading or not self.connected:   # controls are locked then; never keep changes for later
            return
        self._dirty.update(sections)
        if self._timer:
            GLib.source_remove(self._timer)
        self._timer = GLib.timeout_add(450, self._flush)

    def _flush(self):
        self._timer = 0
        secs = sorted(self._dirty)
        self._dirty.clear()
        self.worker.apply(self.cfg, secs, self._macro_up)
        self._macro_up = {}
        return False

    def _on_dpi_scale(self, sc, i):
        v = int(round(sc.get_value() / DPI_STEP) * DPI_STEP)
        self.dpi_labels[i].set_label(str(v))
        if self._loading:
            return
        d = list(self.cfg.dpi)
        d[i] = v
        self.cfg.set_dpi(d)
        self._touch("04")

    def _on_stage_radio(self, radio, i):
        if self._loading or not radio.get_active():
            return
        self.cfg.active_stage = i
        self._mark_active_label()
        self._touch("04")

    def _on_poll(self, row, _p):
        if self._loading:
            return
        self.cfg.polling = POLL_LIST[row.get_selected()]
        self._touch("06")

    def _on_debounce(self, row, _p):
        if self._loading:
            return
        self.cfg.debounce_ms = int(row.get_value())
        self._touch("05")

    def _on_ripple(self, row, _p):
        if self._loading:
            return
        self.cfg.ripple = row.get_active()
        self._touch("04")

    def _on_angle(self, row, _p):
        if self._loading:
            return
        self.cfg.angle_snap = row.get_active()
        self._touch("04")

    def _on_sleep(self, row, _p):
        if self._loading:
            return
        self.cfg.sleep_minutes = row.get_value()
        self._touch("05")

    def _on_deep(self, row, _p):
        if self._loading:
            return
        self.cfg.deep_sleep_minutes = int(row.get_value())
        self._touch("05")

    def _on_button_row(self, row, _p, b):
        it = row.get_selected_item()
        if it is not None:
            self.mouse.labels[b] = it.get_string()
            self.mouse.queue_draw()
        if self._loading or b in LOCKED_BUTTONS:
            return
        sel = row.get_selected()
        if sel < self.N_CH:
            set_button_raw(self.cfg, b, CHOICES[sel][0], *PARAMS.get(CHOICES[sel][0], (0, 0)))
            self.assigned.pop(b, None)
            self._touch("08")
        elif sel == self.N_CH:
            self._shortcut_dialog(b)
        else:
            self._macro_pick_dialog(b)

    # ---- atalho de teclado
    def _shortcut_dialog(self, b):
        state = {"mods": 0, "key": None}
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin_top=6)
        lab = Gtk.Label(label=tr("Pressione a combinação de teclas…"))
        lab.add_css_class("title-2")
        box.append(lab)
        box.append(Gtk.Label(label=tr("Ex.: Ctrl+C, Alt+Tab, F5. Teclas isoladas também valem."), wrap=True))
        d = Adw.AlertDialog(heading=tr("Atalho para o botão {}").format(b), body=tr("O botão vai digitar essa combinação quando pressionado."))
        d.set_extra_child(box)
        d.add_response("cancel", tr("Cancelar"))
        d.add_response("ok", tr("Aplicar"))
        d.set_response_enabled("ok", False)
        d.set_response_appearance("ok", Adw.ResponseAppearance.SUGGESTED)
        from gi.repository import Gdk
        kc = Gtk.EventControllerKey()
        kc.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)

        def pressed(_c, keyval, _code, st):
            name = Gdk.keyval_name(keyval)
            if name in ("Control_L", "Control_R", "Shift_L", "Shift_R", "Alt_L", "Alt_R", "Super_L", "Super_R", "ISO_Level3_Shift", "Meta_L", "Meta_R"):
                return True
            usb = K.usb_from_name(name)
            if usb is None:
                lab.set_label(tr("Tecla não suportada — tente outra"))
                return True
            mods = ((1 if st & Gdk.ModifierType.CONTROL_MASK else 0) | (2 if st & Gdk.ModifierType.SHIFT_MASK else 0)
                    | (4 if st & Gdk.ModifierType.ALT_MASK else 0) | (8 if st & Gdk.ModifierType.SUPER_MASK else 0))
            state["mods"], state["key"] = mods, usb
            lab.set_label(K.mods_label(mods, usb))
            d.set_response_enabled("ok", True)
            return True
        kc.connect("key-pressed", pressed)
        d.add_controller(kc)

        def done(dlg, res):
            if dlg.choose_finish(res) == "ok" and state["key"]:
                set_shortcut(self.cfg, b, state["mods"], state["key"])
                self.assigned.pop(b, None)
                self._touch("08")
            self._load_ui()
        d.choose(self, None, done)

    # ---- macros: escolher qual macro vai no botão
    def _macro_pick_dialog(self, b):
        if not self.macros:
            self.toasts.add_toast(Adw.Toast.new(tr("Crie um macro primeiro, na aba Macros")))
            self._load_ui()
            self.stack.set_visible_child_name("macros")
            return
        names = sorted(self.macros)
        dd = Gtk.DropDown.new_from_strings(names)
        d = Adw.AlertDialog(heading=tr("Macro para o botão {}").format(b), body=tr("Escolha o macro que será gravado no mouse."))
        d.set_extra_child(dd)
        d.add_response("cancel", tr("Cancelar"))
        d.add_response("ok", tr("Gravar no mouse"))
        d.set_response_appearance("ok", Adw.ResponseAppearance.SUGGESTED)

        def done(dlg, res):
            if dlg.choose_finish(res) == "ok":
                name = names[dd.get_selected()]
                set_macro_action(self.cfg, b)
                self.assigned[b] = name
                prof.save_macros(self.macros, self.assigned)
                self._macro_up[macro_slot_for(b)] = self.macros[name]
                self._touch("08")
            self._load_ui()
        d.choose(self, None, done)

    def _on_badge(self, _w, n):
        self.stack.set_visible_child_name("botoes")
        self.btn_rows[n].grab_focus()

    # ------------------------------------------------------------------ perfis
    def _save_profile_dialog(self, _b):
        entry = Gtk.Entry(placeholder_text=tr("Nome do perfil (ex.: FPS, Trabalho)"), activates_default=True)
        d = Adw.AlertDialog(heading=tr("Salvar perfil"), body=tr("Guarda DPI, polling, energia e botões atuais."))
        d.set_extra_child(entry)
        d.add_response("cancel", tr("Cancelar"))
        d.add_response("save", tr("Salvar"))
        d.set_response_appearance("save", Adw.ResponseAppearance.SUGGESTED)
        d.set_default_response("save")

        def done(dlg, res):
            if dlg.choose_finish(res) == "save" and entry.get_text().strip():
                snap = prof.snapshot(self.cfg)
                snap["macros"] = {str(b): self.macros[n].to_dict() for b, n in self.assigned.items()
                                  if n in self.macros and button_raw(self.cfg, b)[0] == ACTION_MACRO}
                self._profiles[entry.get_text().strip()] = snap
                prof.save_all(self._profiles)
                self._render_profiles()
                self.toasts.add_toast(Adw.Toast.new(tr("Perfil salvo")))
        d.choose(self, None, done)

    def _apply_profile(self, name):
        snap = self._profiles[name]
        self.cfg = prof.apply_snapshot(self.cfg, snap)
        for b, md in snap.get("macros", {}).items():
            mc = Macro.from_dict(md)
            self.macros[mc.name] = mc
            self.assigned[int(b)] = mc.name
            self._macro_up[macro_slot_for(int(b))] = mc
        prof.save_macros(self.macros, self.assigned)
        self._render_macros()
        self._load_ui()
        self._dirty.update(["04", "05", "06", "08"])
        self._touch("04", "05", "06", "08")
        self.toasts.add_toast(Adw.Toast.new(tr("Perfil “{}” aplicado").format(name)))

    def _delete_profile(self, name):
        self._profiles.pop(name, None)
        prof.save_all(self._profiles)
        self._render_profiles()

    def _export_profile(self, name):
        import json
        dlg = Gtk.FileDialog(title=tr("Exportar perfil"), initial_name=f"{name}.json")

        def done(d, res):
            try:
                f = d.save_finish(res)
            except GLib.Error:
                return
            f.replace_contents(json.dumps({"nome": name, **self._profiles[name]}, indent=2, ensure_ascii=False).encode(),
                               None, False, Gio.FileCreateFlags.NONE, None)
            self.toasts.add_toast(Adw.Toast.new(tr("Perfil exportado")))
        dlg.save(self, None, done)

    def _import_profile(self, _b):
        import json
        dlg = Gtk.FileDialog(title=tr("Importar perfil"))

        def done(d, res):
            try:
                f = d.open_finish(res)
                ok, data, _ = f.load_contents(None)
                obj = json.loads(data.decode())
                name = str(obj.pop("nome", os.path.splitext(f.get_basename())[0]))
                prof.apply_snapshot(Config(bytearray(self.cfg.raw)), obj)  # valida
            except (GLib.Error, ValueError, KeyError, TypeError):
                self.toasts.add_toast(Adw.Toast.new(tr("Arquivo de perfil inválido")))
                return
            self._profiles[name] = obj
            prof.save_all(self._profiles)
            self._render_profiles()
            self.toasts.add_toast(Adw.Toast.new(tr("Perfil “{}” importado").format(name)))
        dlg.open(self, None, done)

    def _close(self, *_):
        if self._timer:
            GLib.source_remove(self._timer)
            self._flush()
            import time
            time.sleep(1.2)
        self.worker.shutdown()
        return False


class App(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.DEFAULT_FLAGS)

    def do_startup(self):
        Adw.Application.do_startup(self)
        Adw.StyleManager.get_default().set_color_scheme(Adw.ColorScheme.FORCE_DARK)
        css = Gtk.CssProvider()
        css.load_from_path(os.path.join(os.path.dirname(__file__), "style.css"))
        from gi.repository import Gdk
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        a = Gio.SimpleAction.new("sobre", None)
        a.connect("activate", self._about)
        self.add_action(a)
        la = Gio.SimpleAction.new_stateful("idioma", GLib.VariantType.new("s"), GLib.Variant.new_string(i18n.LANG))
        la.connect("activate", self._change_lang)
        self.add_action(la)

    def _change_lang(self, action, value):
        code = value.get_string()
        if code == i18n.LANG:
            return
        action.set_state(value)
        set_language(code)
        win = self.props.active_window
        d = Adw.AlertDialog(heading=tr("Reiniciar para aplicar o idioma"),
                            body=tr("O app precisa reabrir para trocar o idioma. Suas configurações no mouse não mudam."))
        d.add_response("later", tr("Depois"))
        d.add_response("now", tr("Reiniciar agora"))
        d.set_response_appearance("now", Adw.ResponseAppearance.SUGGESTED)

        def done(dlg, res):
            if dlg.choose_finish(res) == "now":
                import sys
                if win:
                    win.worker.shutdown()
                os.execv(sys.executable, [sys.executable] + sys.argv)
        d.choose(win, None, done)

    def do_activate(self):
        w = self.props.active_window or Window(self)
        w.present()

    def _about(self, *_):
        d = Adw.AboutDialog(application_name="Attack Shark R1", application_icon=APP_ID, version="0.1.0",
                            comments=tr("Configurador não oficial para o mouse Attack Shark R1 no Linux, feito por engenharia reversa do protocolo."),
                            developer_name=tr("Projeto da comunidade"), license_type=Gtk.License.GPL_3_0)
        d.present(self.props.active_window)


def main():
    return App().run(None)
