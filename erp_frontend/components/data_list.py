import math
import tkinter as tk
import customtkinter as ctk
from typing import List, Dict, Any
from erp_frontend import theme
from erp_frontend.components.ui import Badge, FastScrollFrame


class DataListRow(tk.Frame):
    """Linha leve de lista usando tk.Frame/tk.Label nativos (reutilizável no pool sem destruir widgets)."""

    def __init__(
        self,
        master,
        data: Dict[str, Any],
        columns: List[Dict[str, Any]],
        on_click=None,
        on_double_click=None,
        on_right_click=None,
        row_bg: str = None,
        **kwargs,
    ):
        base_bg = row_bg or theme.CARD
        super().__init__(master, bg=base_bg, bd=0, highlightthickness=0, height=42, **kwargs)
        self.pack_propagate(False)
        self.data = data
        self.columns = columns
        self.on_click = on_click
        self.on_double_click = on_double_click
        self.on_right_click = on_right_click
        self._base_bg = base_bg
        self._hovered = False
        self._bg_widgets = [self]
        self._cell_updaters = []

        self._bind_row_events(self)

        for col in columns:
            width = col.get("width", 100)
            anchor = col.get("anchor", "w")
            field = col.get("field")
            is_badge = col.get("is_badge", False)
            is_plate = col.get("is_plate", False)

            value = self.data.get(field, "")

            cell = tk.Frame(self, width=width, bg=base_bg, height=40, bd=0, highlightthickness=0)
            cell.pack_propagate(False)
            cell.pack(side="left", fill="y", padx=theme.SP_2)
            self._bg_widgets.append(cell)
            self._bind_row_events(cell)

            if is_badge:
                badge_fn = col.get("badge_kind_func", lambda x: "pending")
                b = Badge(cell, text=str(value), kind=badge_fn(value))
                if anchor == "w":
                    b.pack(side="left", pady=8)
                elif anchor == "e":
                    b.pack(side="right", pady=8)
                else:
                    b.pack(pady=8)
                self._bind_row_events(b)
                self._bind_row_events(b.lbl)

                def _upd_badge(new_data, _b=b, _f=field, _fn=badge_fn):
                    val = new_data.get(_f, "")
                    bg_c, fg_c = theme.badge_colors(_fn(val))
                    _b.configure(fg_color=bg_c)
                    _b.lbl.configure(text=str(val).upper(), text_color=fg_c)

                self._cell_updaters.append(_upd_badge)
            elif is_plate:
                plate_box = tk.Frame(
                    cell,
                    bg="#FFFFFF",
                    bd=1,
                    relief="solid",
                    height=26,
                    width=min(width - 8, 90),
                )
                plate_box.pack_propagate(False)
                top_strip = tk.Frame(plate_box, bg="#003399", height=6, bd=0)
                top_strip.pack(fill="x")
                lbl_plate = tk.Label(
                    plate_box,
                    text=str(value).upper(),
                    font=(theme.FONT_MONO, 9, "bold"),
                    bg="#FFFFFF",
                    fg="#000000",
                    bd=0,
                )
                lbl_plate.pack(fill="both", expand=True)
                for w in (plate_box, top_strip, lbl_plate):
                    self._bind_row_events(w)

                side_opt = "left" if anchor == "w" else ("right" if anchor == "e" else None)
                if str(value).strip():
                    plate_box.pack(side=side_opt, pady=7)

                def _upd_plate(new_data, _pb=plate_box, _lp=lbl_plate, _f=field, _side=side_opt):
                    val = str(new_data.get(_f, "")).strip().upper()
                    _lp.configure(text=val)
                    if val:
                        if _pb.winfo_manager() != "pack":
                            _pb.pack(side=_side, pady=7)
                    else:
                        _pb.pack_forget()

                self._cell_updaters.append(_upd_plate)
            else:
                text_color = col.get("text_color", theme.TEXT)
                font = col.get("font", theme.font_body(11))
                lbl = tk.Label(
                    cell,
                    text=str(value),
                    font=font,
                    bg=base_bg,
                    fg=text_color,
                    anchor=anchor,
                    bd=0,
                    highlightthickness=0,
                )
                lbl.pack(fill="both", expand=True)
                self._bg_widgets.append(lbl)
                self._bind_row_events(lbl)

                def _upd_lbl(new_data, _l=lbl, _f=field):
                    _l.configure(text=str(new_data.get(_f, "")))

                self._cell_updaters.append(_upd_lbl)

        sep = tk.Frame(self, bg=theme.BORDER_SUBTLE, height=1, bd=0)
        sep.place(relx=0.0, rely=1.0, relwidth=1.0, anchor="sw")

    def update_data(self, new_data: Dict[str, Any], row_bg: str):
        self.data = new_data
        self._base_bg = row_bg
        self._hovered = False
        self._set_bg(row_bg)
        for upd in self._cell_updaters:
            upd(new_data)

    def _set_bg(self, color: str):
        for w in self._bg_widgets:
            w.configure(bg=color)

    def _bind_row_events(self, widget):
        widget.bind("<Enter>", self._on_enter)
        widget.bind("<Leave>", self._on_leave)
        widget.bind("<Button-1>", self._handle_click)
        widget.bind("<Double-Button-1>", self._handle_double_click)
        widget.bind("<Button-3>", self._handle_right_click)

    def _on_enter(self, _e=None):
        if not self._hovered and self.winfo_exists():
            self._hovered = True
            self._set_bg(theme.CARD_HOVER)

    def _on_leave(self, _e=None):
        if not self._hovered or not self.winfo_exists():
            return
        try:
            px = self.winfo_pointerx()
            py = self.winfo_pointery()
            rx = self.winfo_rootx()
            ry = self.winfo_rooty()
            rw = self.winfo_width()
            rh = self.winfo_height()
            if rx <= px < rx + rw and ry <= py < ry + rh:
                return
        except Exception:
            pass
        self._hovered = False
        self._set_bg(self._base_bg)

    def _handle_click(self, _e=None):
        if self.on_click:
            self.on_click(self.data)

    def _handle_double_click(self, _e=None):
        if self.on_double_click:
            self.on_double_click(self.data)

    def _handle_right_click(self, e):
        if self.on_right_click:
            self.on_right_click(e, self.data)


class DataList(ctk.CTkFrame):
    """Lista tabular rápida com FastScrollFrame, pool reutilizável de linhas e paginação (30/página)."""

    def __init__(
        self,
        master,
        columns: List[Dict[str, Any]],
        on_item_click=None,
        on_item_double_click=None,
        on_item_right_click=None,
        page_size: int = 30,
        **kwargs,
    ):
        kwargs.setdefault("fg_color", theme.CARD)
        kwargs.setdefault("corner_radius", 0)
        super().__init__(master, **kwargs)

        self.columns = columns
        self.on_item_click = on_item_click
        self.on_item_double_click = on_item_double_click
        self.on_item_right_click = on_item_right_click
        self.page_size = max(1, int(page_size))

        self._all_data: List[Dict[str, Any]] = []
        self._current_page: int = 1
        self._total_pages: int = 1
        self._row_pool: List[DataListRow] = []

        self._setup_header()

        self._scroll_wrap = FastScrollFrame(self, bg=theme.CARD)
        self._scroll_wrap.pack(fill="both", expand=True)
        self._scroll_frame = self._scroll_wrap.inner  # compatibilidade

        self._setup_pagination()

    def _setup_header(self):
        self._header_frame = tk.Frame(self, bg=theme.CARD, height=34, bd=0, highlightthickness=0)
        self._header_frame.pack(fill="x", padx=2, pady=(0, 2))
        self._header_frame.pack_propagate(False)

        for col in self.columns:
            width = col.get("width", 100)
            anchor = col.get("anchor", "w")
            title = col.get("title", "")

            cell = tk.Frame(self._header_frame, width=width, bg=theme.CARD, height=32, bd=0)
            cell.pack_propagate(False)
            cell.pack(side="left", fill="y", padx=theme.SP_2)

            lbl = tk.Label(
                cell,
                text=title.upper(),
                font=theme.font_bold(10),
                bg=theme.CARD,
                fg=theme.TEXT_MUTED,
                anchor=anchor,
                bd=0,
            )
            lbl.pack(fill="both", expand=True)

        sep = tk.Frame(self, bg=theme.BORDER_SUBTLE, height=1, bd=0)
        sep.pack(fill="x", padx=2, pady=(0, theme.SP_1))

    def _setup_pagination(self):
        self._pagination_frame = tk.Frame(self, bg=theme.CARD, height=40, bd=0)
        self._pagination_frame.pack(fill="x", padx=theme.SP_2, pady=(theme.SP_2, 0))
        self._pagination_frame.pack_propagate(False)

        self._btn_next = ctk.CTkButton(
            self._pagination_frame,
            text="›",
            width=32,
            height=32,
            command=self.next_page,
            **theme.btn_primary(corner_radius=16, font=theme.font_bold(16)),
        )
        self._btn_next.pack(side="right", padx=(theme.SP_2, 0))

        self._btn_prev = ctk.CTkButton(
            self._pagination_frame,
            text="‹",
            width=32,
            height=32,
            command=self.prev_page,
            **theme.btn_secondary(corner_radius=16, font=theme.font_bold(16)),
        )
        self._btn_prev.pack(side="right", padx=(theme.SP_3, 0))

        self._lbl_page = tk.Label(
            self._pagination_frame,
            text="Página 1 de 1",
            font=theme.font_body(10),
            bg=theme.CARD,
            fg=theme.TEXT_MUTED,
            bd=0,
        )
        self._lbl_page.pack(side="right")

    def set_data(self, data: List[Dict[str, Any]]):
        self._all_data = list(data or [])
        self._total_pages = max(1, math.ceil(len(self._all_data) / self.page_size))
        self._current_page = 1
        self._render_page()

    def prev_page(self):
        if self._current_page > 1:
            self._current_page -= 1
            self._render_page()

    def next_page(self):
        if self._current_page < self._total_pages:
            self._current_page += 1
            self._render_page()

    def _render_page(self):
        self._scroll_wrap.scroll_to_top()

        start = (self._current_page - 1) * self.page_size
        end = start + self.page_size
        page_items = self._all_data[start:end]
        needed = len(page_items)

        # Reutiliza linhas existentes no pool sem destruir/recriar widgets
        for idx, item in enumerate(page_items):
            bg = theme.CARD if idx % 2 == 0 else theme.CARD_ALT
            if idx < len(self._row_pool):
                row = self._row_pool[idx]
                row.update_data(item, bg)
                if row.winfo_manager() != "pack":
                    row.pack(fill="x", padx=2)
            else:
                row = DataListRow(
                    self._scroll_frame,
                    data=item,
                    columns=self.columns,
                    on_click=self.on_item_click,
                    on_double_click=self.on_item_double_click,
                    on_right_click=self.on_item_right_click,
                    row_bg=bg,
                )
                row.pack(fill="x", padx=2)
                self._row_pool.append(row)

        # Oculta linhas excedentes do pool
        for idx in range(needed, len(self._row_pool)):
            self._row_pool[idx].pack_forget()

        total_items = len(self._all_data)
        if total_items == 0:
            self._lbl_page.configure(text="0 registros")
            self._btn_prev.configure(state="disabled")
            self._btn_next.configure(state="disabled")
        else:
            self._lbl_page.configure(text=f"Página {self._current_page} de {self._total_pages}")
            self._btn_prev.configure(state="normal" if self._current_page > 1 else "disabled")
            self._btn_next.configure(state="normal" if self._current_page < self._total_pages else "disabled")
