import tkinter as tk
from tkinter import ttk
import customtkinter as ctk
from typing import Optional, Callable
from erp_frontend import theme

# Mapa central de ícones/glifos usados em telas, cards e navegação
ICONS = {
    "search": "🔍",
    "add": "➕",
    "plus": "➕",
    "edit": "✏️",
    "delete": "🗑️",
    "save": "💾",
    "close": "❌",
    "back": "⬅️",
    "forward": "➡️",
    "check": "✅",
    "warning": "⚠️",
    "info": "ℹ️",
    "filter": "🎛️",
    "print": "🖨️",
    "export": "📤",
    "refresh": "🔄",
    "settings": "⚙️",
    "user": "👤",
    "users": "👥",
    "vehicle": "🚘",
    "money": "💵",
    "cart": "🛒",
    "box": "📦",
    "wrench": "🔧",
    "calendar": "📅",
    "trending-up": "📈",
    "bar-chart": "📊",
    "file": "📄",
    "dashboard": "📊",
    "board": "📋",
    "quote": "📝",
    "bell": "🔔",
    "book": "📚",
    "history": "🕒",
    "wallet": "💳",
    "receipt": "🧾",
    "logout": "⏻",
    "menu": "☰",
    "chevron-left": "‹",
    "chevron-right": "›",
    "tag": "🏷️",
}


def icon_font(size=14):
    return ("Segoe UI Emoji", size)


def icon_glyph(icon_name: str) -> str:
    return ICONS.get(icon_name, icon_name if icon_name and len(icon_name) <= 2 else "")


class Card(ctk.CTkFrame):
    """Container arredondado padronizado para agrupamento de informações."""
    def __init__(self, master, border_color=None, **kwargs):
        cfg = theme.card_frame_kwargs(border_color=border_color, **kwargs)
        super().__init__(master, **cfg)


class PageHeader(ctk.CTkFrame):
    """Cabeçalho padronizado para as telas de lista e painéis."""
    def __init__(self, master, title: str, subtitle: Optional[str] = None, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)

        self.left_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.left_frame.pack(side="left", fill="y")

        self.lbl_title = ctk.CTkLabel(
            self.left_frame,
            text=title,
            font=theme.font_title(24),
            text_color=theme.TEXT,
        )
        self.lbl_title.pack(anchor="w")

        self.lbl_subtitle = None
        if subtitle:
            self.lbl_subtitle = ctk.CTkLabel(
                self.left_frame,
                text=subtitle,
                font=theme.font_body(13),
                text_color=theme.TEXT_MUTED,
            )
            self.lbl_subtitle.pack(anchor="w", pady=(2, 0))

        self.actions_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.actions_frame.pack(side="right", anchor="center")


class StatCard(Card):
    """Card de métrica com borda colorida opcional e chip arredondado de ícone."""
    def __init__(
        self,
        master,
        title: str,
        value: str,
        icon: str = "",
        subtitle: Optional[str] = None,
        accent_color: Optional[str] = None,
        value_color: Optional[str] = None,
        border_color: Optional[str] = None,
        **kwargs,
    ):
        effective_border = border_color or accent_color or theme.BORDER_SUBTLE
        effective_accent = accent_color or border_color
        card_height = kwargs.pop("height", 118 if subtitle is not None else 100)

        super().__init__(master, border_color=effective_border, height=card_height, **kwargs)
        self.pack_propagate(False)

        content = ctk.CTkFrame(self, fg_color="transparent")
        content.pack(fill="both", expand=True, padx=theme.SP_4, pady=(theme.SP_3, 10))

        left = ctk.CTkFrame(content, fg_color="transparent")
        left.pack(side="left", fill="both", expand=True)

        self.lbl_title = ctk.CTkLabel(
            left,
            text=title.upper(),
            font=theme.font_bold(11),
            text_color=theme.TEXT_MUTED,
            anchor="w",
        )
        self.lbl_title.pack(anchor="w")

        val_fg = value_color or effective_accent or theme.TEXT
        self.lbl_value = ctk.CTkLabel(
            left,
            text=value,
            font=theme.font_title(22),
            text_color=val_fg,
            anchor="w",
        )
        self.lbl_value.pack(anchor="w", pady=(theme.SP_1, 0))

        self.lbl_subtitle = None
        if subtitle is not None:
            self.lbl_subtitle = ctk.CTkLabel(
                left,
                text=subtitle,
                font=theme.font_body(11),
                text_color=theme.TEXT_MUTED,
                anchor="w",
            )
            self.lbl_subtitle.pack(anchor="w", pady=(2, 0))

        if icon:
            chip_bg, chip_fg = theme.chip_colors(effective_accent)
            chip = ctk.CTkFrame(
                content,
                width=42,
                height=42,
                corner_radius=theme.RADIUS_CHIP,
                fg_color=chip_bg,
                border_width=0,
            )
            chip.pack(side="right", anchor="n", padx=(theme.SP_2, 0))
            chip.pack_propagate(False)

            lbl_icon = ctk.CTkLabel(
                chip,
                text=icon_glyph(icon),
                font=icon_font(16),
                text_color=chip_fg,
            )
            lbl_icon.place(relx=0.5, rely=0.5, anchor="center")


class Badge(ctk.CTkFrame):
    """Badge em pílula colorida para status."""
    def __init__(self, master, text: str, kind: str = "pending", **kwargs):
        bg, fg = theme.badge_colors(kind)
        corner_radius = kwargs.pop("corner_radius", theme.RADIUS_BADGE)
        super().__init__(master, fg_color=bg, corner_radius=corner_radius, border_width=0, **kwargs)
        self.lbl = ctk.CTkLabel(
            self,
            text=str(text).upper(),
            font=theme.font_bold(10),
            text_color=fg,
        )
        self.lbl.pack(padx=10, pady=2)


class EmptyState(ctk.CTkFrame):
    """Estado vazio padronizado para listas/tabelas."""
    def __init__(
        self,
        master,
        icon: str = "box",
        title: str = "Nenhum registro encontrado",
        subtitle: str = "Tente ajustar sua busca ou criar um novo item.",
        compact: bool = False,
        **kwargs,
    ):
        super().__init__(master, fg_color="transparent", **kwargs)

        inner = ctk.CTkFrame(self, fg_color="transparent")
        inner.place(relx=0.5, rely=0.5, anchor="center") if compact else inner.pack(expand=True)

        icon_sz = 26 if compact else 42
        title_sz = 13 if compact else 16
        sub_sz = 11 if compact else 13
        top_pad = theme.SP_2 if compact else theme.SP_6

        lbl_icon = ctk.CTkLabel(inner, text=icon_glyph(icon), font=icon_font(icon_sz), text_color=theme.SECONDARY)
        lbl_icon.pack(pady=(top_pad, theme.SP_1 if compact else theme.SP_3))

        lbl_title = ctk.CTkLabel(inner, text=title, font=theme.font_heading(title_sz), text_color=theme.TEXT)
        lbl_title.pack(pady=(0, 2))

        if subtitle:
            lbl_subtitle = ctk.CTkLabel(inner, text=subtitle, font=theme.font_body(sub_sz), text_color=theme.TEXT_MUTED)
            lbl_subtitle.pack()


class SearchEntry(ctk.CTkEntry):
    """Barra de busca em formato pílula com debounce integrado."""
    def __init__(
        self,
        master,
        on_search: Callable[[str], None],
        delay_ms: int = 300,
        placeholder_text: str = "Buscar...",
        **kwargs,
    ):
        defaults = theme.entry_kwargs(
            fg_color=theme.CARD_ALT,
            border_color=theme.BORDER_SUBTLE,
            border_width=1,
            corner_radius=theme.RADIUS_PILL,
            height=40,
        )
        defaults.update(kwargs)
        super().__init__(master, placeholder_text=placeholder_text, **defaults)
        self.on_search = on_search
        self.delay_ms = delay_ms
        self._timer = None
        self.bind("<KeyRelease>", self._schedule_search)

    def _schedule_search(self, event=None):
        if self._timer:
            try:
                self.after_cancel(self._timer)
            except Exception:
                pass
        self._timer = self.after(self.delay_ms, self._execute_search)

    def _execute_search(self):
        if not self.winfo_exists():
            return
        val = self.get().strip()
        self.on_search(val)


class FastScrollFrame(tk.Frame):
    """Container rolável leve em tk.Canvas + ttk.Scrollbar escura/fina (sem CTkScrollbar._draw recursivo)."""
    def __init__(self, master, bg: Optional[str] = None, **kwargs):
        bg_color = bg or theme.BG
        super().__init__(master, bg=bg_color, bd=0, highlightthickness=0, **kwargs)
        self._bg_color = bg_color

        from erp_frontend.components.table import configure_dark_scrollbars
        configure_dark_scrollbars()

        self._canvas = tk.Canvas(self, bg=bg_color, bd=0, highlightthickness=0)
        self._scrollbar = ttk.Scrollbar(self, orient="vertical", command=self._canvas.yview)
        self._canvas.configure(yscrollcommand=self._scrollbar.set)

        self._scrollbar.pack(side="right", fill="y")
        self._canvas.pack(side="left", fill="both", expand=True)

        self.inner = tk.Frame(self._canvas, bg=bg_color, bd=0, highlightthickness=0)
        self._window_id = self._canvas.create_window((0, 0), window=self.inner, anchor="nw")

        self.inner.bind("<Configure>", self._on_inner_configure)
        self._canvas.bind("<Configure>", self._on_canvas_configure)
        self._canvas.bind("<Enter>", self._bind_wheel)
        self._canvas.bind("<Leave>", self._unbind_wheel)
        self.inner.bind("<Enter>", self._bind_wheel)

    def _on_inner_configure(self, _e=None):
        self._canvas.configure(scrollregion=self._canvas.bbox("all"))

    def _on_canvas_configure(self, event):
        self._canvas.itemconfigure(self._window_id, width=event.width)

    def _on_mousewheel(self, event):
        if not self._canvas.winfo_exists():
            return
        bbox = self._canvas.bbox("all")
        if not bbox or (bbox[3] - bbox[1]) <= self._canvas.winfo_height():
            return
        delta = -1 if event.delta > 0 else 1
        self._canvas.yview_scroll(delta * 3, "units")

    def _bind_wheel(self, _e=None):
        self._canvas.bind_all("<MouseWheel>", self._on_mousewheel)

    def _unbind_wheel(self, _e=None):
        try:
            px, py = self.winfo_pointerx(), self.winfo_pointery()
            rx, ry = self.winfo_rootx(), self.winfo_rooty()
            if rx <= px < rx + self.winfo_width() and ry <= py < ry + self.winfo_height():
                return
            self._canvas.unbind_all("<MouseWheel>")
        except Exception:
            pass

    def scroll_to_top(self):
        try:
            self._canvas.yview_moveto(0.0)
        except Exception:
            pass

    def destroy(self):
        try:
            self._canvas.unbind_all("<MouseWheel>")
        except Exception:
            pass
        super().destroy()


class NavItem(ctk.CTkFrame):
    """Item de navegação lateral leve (tk.Label dentro de pílula CTkFrame, coluna fixa de ícone)."""
    ICON_COL_W = 28

    def __init__(
        self,
        master,
        text: str,
        command,
        icon: str = "",
        active: bool = False,
        collapsed: bool = False,
        parent_bg: str = None,
        **kwargs,
    ):
        self._label_text = text
        self._icon_name = icon
        self._command = command
        self._active = active
        self._collapsed = collapsed
        self._hovered = False
        self._idle_bg = parent_bg or theme.SIDEBAR_BG

        height = kwargs.pop("height", 36)
        corner_radius = kwargs.pop("corner_radius", theme.RADIUS_PILL)
        fg_color = theme.PRIMARY if active else self._idle_bg

        super().__init__(
            master,
            fg_color=fg_color,
            corner_radius=corner_radius,
            border_width=0,
            height=height,
            **kwargs,
        )
        self.pack_propagate(False)
        self.configure(cursor="hand2")

        text_color = theme.PRIMARY_FOREGROUND if active else theme.TEXT_MUTED
        glyph = icon_glyph(self._icon_name) or self._label_text[:1]

        self._icon_lbl = tk.Label(
            self,
            text=glyph,
            width=3,
            font=icon_font(11),
            bg=fg_color,
            fg=text_color,
            anchor="center",
            bd=0,
            highlightthickness=0,
            cursor="hand2",
        )
        self._text_lbl = tk.Label(
            self,
            text=self._label_text,
            font=theme.font_bold(11) if active else theme.font_body(11),
            bg=fg_color,
            fg=text_color,
            anchor="w",
            bd=0,
            highlightthickness=0,
            cursor="hand2",
        )

        self._layout_children()

        for w in (self, self._icon_lbl, self._text_lbl):
            w.bind("<Button-1>", self._on_click)
            w.bind("<Enter>", self._on_enter)
            w.bind("<Leave>", self._on_leave)

    def _layout_children(self):
        self._icon_lbl.pack_forget()
        self._text_lbl.pack_forget()
        if self._collapsed:
            self._icon_lbl.pack(fill="both", expand=True, padx=4, pady=2)
        else:
            self._icon_lbl.pack(side="left", padx=(10, 4), pady=2, fill="y")
            self._text_lbl.pack(side="left", fill="both", expand=True, padx=(0, 8), pady=2)

    def _apply_colors(self):
        if self._active:
            bg = theme.PRIMARY_HOVER if self._hovered else theme.PRIMARY
            fg = theme.PRIMARY_FOREGROUND
            font = theme.font_bold(11)
        else:
            bg = theme.CARD if self._hovered else self._idle_bg
            fg = theme.TEXT if self._hovered else theme.TEXT_MUTED
            font = theme.font_body(11)
        self.configure(fg_color=bg)
        self._icon_lbl.configure(bg=bg, fg=fg)
        self._text_lbl.configure(bg=bg, fg=fg, font=font)

    def _on_click(self, _e=None):
        if callable(self._command):
            self._command()

    def _on_enter(self, _e=None):
        if not self._hovered and self.winfo_exists():
            self._hovered = True
            self._apply_colors()

    def _on_leave(self, _e=None):
        if not self._hovered or not self.winfo_exists():
            return
        try:
            px, py = self.winfo_pointerx(), self.winfo_pointery()
            rx, ry = self.winfo_rootx(), self.winfo_rooty()
            rw, rh = self.winfo_width(), self.winfo_height()
            if rx <= px < rx + rw and ry <= py < ry + rh:
                return
        except Exception:
            pass
        self._hovered = False
        self._apply_colors()

    def set_active(self, active: bool):
        if self._active == active:
            return
        self._active = active
        self._apply_colors()

    def set_collapsed(self, collapsed: bool):
        if self._collapsed == collapsed:
            return
        self._collapsed = collapsed
        self._layout_children()


def _draw_rounded_bar(canvas: tk.Canvas, x1: float, y1: float, x2: float, y2: float, r: float, fill: str, round_top=True, round_bottom=False):
    """Desenha um retângulo com cantos superiores (ou inferiores) arredondados no Canvas."""
    w = max(0.0, x2 - x1)
    h = max(0.0, y2 - y1)
    if w < 1 or h < 1:
        return
    r = min(r, w / 2.0, h / 2.0)
    if r < 1.5:
        canvas.create_rectangle(x1, y1, x2, y2, fill=fill, outline="")
        return

    rt = r if round_top else 0.0
    rb = r if round_bottom else 0.0

    # Polígono suavizado com pontos duplicados nos cantos retos
    points = [
        x1 + rt, y1,
        x2 - rt, y1,
        x2, y1,
        x2, y1 + rt,
        x2, y2 - rb,
        x2, y2,
        x2 - rb, y2,
        x1 + rb, y2,
        x1, y2,
        x1, y2 - rb,
        x1, y1 + rt,
        x1, y1,
    ]
    canvas.create_polygon(points, smooth=True, splinesteps=12, fill=fill, outline="")


class BarChart(ctk.CTkFrame):
    """Gráfico de barras verticais em Canvas puro com topo arredondado e suporte a valores negativos."""
    def __init__(
        self,
        master,
        data,
        bar_color: Optional[str] = None,
        last_bar_color: Optional[str] = None,
        negative_color: Optional[str] = None,
        bg_color: Optional[str] = None,
        height: int = 170,
        **kwargs,
    ):
        canvas_bg = bg_color or theme.CARD
        super().__init__(master, fg_color=canvas_bg, corner_radius=0, height=height, **kwargs)
        self._items = list(data.items()) if isinstance(data, dict) else list(data or [])
        self._bar_color = bar_color or theme.BAR_MUTED
        self._last_bar_color = last_bar_color or theme.PRIMARY
        self._negative_color = negative_color or theme.DANGER
        self._canvas_bg = canvas_bg

        if not self._items:
            EmptyState(self, icon="bar-chart", title="Sem dados", subtitle="Nenhum dado para o período").pack(expand=True)
            return

        self._canvas = tk.Canvas(
            self,
            bg=self._canvas_bg,
            highlightthickness=0,
            bd=0,
            height=height,
        )
        self._canvas.pack(fill="both", expand=True)
        self._canvas.bind("<Configure>", self._redraw)

    def _format_short(self, val: float) -> str:
        av = abs(val)
        sign = "-" if val < 0 else ""
        if av >= 1000:
            return f"{sign}{av / 1000:.1f}k"
        if av == int(av):
            return f"{sign}{int(av)}"
        return f"{sign}{av:.0f}"

    def _redraw(self, event=None):
        c = self._canvas
        c.delete("all")
        w = c.winfo_width()
        h = c.winfo_height()
        if w < 40 or h < 40 or not self._items:
            return

        pad_x = 10
        pad_top = 20
        pad_bottom = 24
        plot_w = max(1, w - 2 * pad_x)
        plot_h = max(1, h - pad_top - pad_bottom)

        values = []
        for _, v in self._items:
            try:
                values.append(float(v))
            except (TypeError, ValueError):
                values.append(0.0)

        max_v = max(0.0, max(values))
        min_v = min(0.0, min(values))
        span = max_v - min_v
        if span == 0:
            span = 1.0

        # Posição Y da linha de base (zero)
        zero_y = pad_top + (max_v / span) * plot_h

        # Linha de base discreta (sempre visível quando há valores negativos ou tudo zerado)
        all_zero = all(v == 0.0 for v in values)
        if min_v < 0 or all_zero:
            c.create_line(pad_x, zero_y, w - pad_x, zero_y, fill=theme.BORDER_SUBTLE, width=1)

        if all_zero:
            c.create_text(
                w / 2.0,
                max(pad_top + 16, (pad_top + zero_y) / 2.0 - 8),
                text="Sem movimento no período",
                fill=theme.TEXT_MUTED,
                font=(theme.FONT_FAMILY, 11),
            )

        n = len(self._items)
        slot_w = plot_w / n
        gap = max(6.0, min(14.0, slot_w * 0.22))
        bar_w = max(8.0, slot_w - gap)

        for i, ((label, _), val) in enumerate(zip(self._items, values)):
            cx = pad_x + i * slot_w + slot_w / 2.0
            x1 = cx - bar_w / 2.0
            x2 = cx + bar_w / 2.0

            is_last = i == n - 1
            if val < 0:
                bar_h = max(4.0, (abs(val) / span) * plot_h)
                y1 = zero_y
                y2 = min(pad_top + plot_h, zero_y + bar_h)
                _draw_rounded_bar(c, x1, y1, x2, y2, r=7.0, fill=self._negative_color, round_top=False, round_bottom=True)
                if bar_w >= 26:
                    c.create_text(
                        cx,
                        min(h - pad_bottom + 2, y2 + 9),
                        text=self._format_short(val),
                        fill=theme.BADGE_DANGER_FG,
                        font=(theme.FONT_FAMILY, 8, "bold"),
                    )
            elif val > 0:
                bar_h = max(6.0, (val / span) * plot_h)
                y2 = zero_y
                y1 = max(pad_top, zero_y - bar_h)
                fill = self._last_bar_color if is_last else self._bar_color
                _draw_rounded_bar(c, x1, y1, x2, y2, r=7.0, fill=fill, round_top=True, round_bottom=False)
                if bar_w >= 26:
                    c.create_text(
                        cx,
                        max(10, y1 - 8),
                        text=self._format_short(val),
                        fill=theme.PRIMARY if is_last else theme.TEXT_MUTED,
                        font=(theme.FONT_FAMILY, 8, "bold" if is_last else "normal"),
                    )
            else:
                # Barra zero mínima discreta
                c.create_rectangle(x1, zero_y - 2, x2, zero_y, fill=theme.BORDER_SUBTLE, outline="")

            # Rótulo do eixo X
            lbl_txt = str(label)
            if len(lbl_txt) > 8 and n > 6:
                lbl_txt = lbl_txt[:6]
            c.create_text(
                cx,
                h - 9,
                text=lbl_txt,
                fill=theme.TEXT_MUTED,
                font=(theme.FONT_FAMILY, 9),
            )


class LineChart(ctk.CTkFrame):
    """Placeholder de gráfico de linha em CTk puro (mantido por compatibilidade)."""
    def __init__(self, master, data, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        if not data:
            EmptyState(self, title="Sem dados").pack(expand=True)
            return
        BarChart(self, data=data).pack(fill="both", expand=True)
