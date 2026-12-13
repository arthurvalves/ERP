import re
import tkinter as tk
from tkinter import ttk
from erp_frontend import theme

_configured_styles = set()
_scrollbar_styled = False
_THOUSANDS_DOT_RE = re.compile(r"^-?\d{1,3}(\.\d{3})+$")


def configure_dark_scrollbars(style: ttk.Style = None):
    """Estiliza ttk.Scrollbar em tema escuro, fino e sem setas."""
    global _scrollbar_styled
    if _scrollbar_styled:
        return
    st = style or ttk.Style()
    if st.theme_use() in ("vista", "xpnative", "winnative"):
        st.theme_use("default")

    for orient, layout_name in (
        ("Vertical", "Vertical.TScrollbar"),
        ("Horizontal", "Horizontal.TScrollbar"),
    ):
        try:
            sticky = "ns" if orient == "Vertical" else "ew"
            st.layout(
                layout_name,
                [
                    (
                        f"{orient}.Scrollbar.trough",
                        {
                            "sticky": sticky,
                            "children": [
                                (
                                    f"{orient}.Scrollbar.thumb",
                                    {"expand": "1", "sticky": "nswe"},
                                )
                            ],
                        },
                    )
                ],
            )
        except Exception:
            pass

        st.configure(
            layout_name,
            troughcolor=theme.BG,
            background=theme.SECONDARY,
            darkcolor=theme.SECONDARY,
            lightcolor=theme.SECONDARY,
            bordercolor=theme.BG,
            borderwidth=0,
            relief="flat",
            arrowsize=0,
            width=8,
        )
        st.map(
            layout_name,
            background=[
                ("pressed", theme.SECONDARY_HOVER),
                ("active", theme.SECONDARY_HOVER),
            ],
        )
    _scrollbar_styled = True


def _parse_numeric_value(raw: str) -> float:
    """Converte strings numéricas/monetárias (formato BR ou decimal com ponto) em float."""
    s = str(raw).strip()
    if not s:
        raise ValueError("empty")

    # Remove prefixos/sufixos comuns de moeda, quantidade e identificação
    s = s.replace("R$", "").replace("%", "").replace("#", "").strip()
    # Remove unidades simples no final (ex: "12 un", "10 km")
    s = re.sub(r"\s*(un|kg|lt|l|km|dias|dia)\.?$", "", s, flags=re.IGNORECASE).strip()
    s = s.replace(" ", "")

    if not s:
        raise ValueError("empty")

    has_dot = "." in s
    has_comma = "," in s

    if has_dot and has_comma:
        # O último separador é o decimal
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif has_comma:
        s = s.replace(",", ".")
    elif has_dot:
        # "1.248" -> 1248; "12.50" -> 12.50
        if _THOUSANDS_DOT_RE.match(s):
            s = s.replace(".", "")

    return float(s)


class TableComponent(ttk.Treeview):
    def __init__(self, master, columns, **kwargs):
        style_name = kwargs.pop("style", None) or "Treeview"
        super().__init__(master, columns=columns, show="headings", style=style_name, **kwargs)

        if style_name not in _configured_styles:
            style = ttk.Style()
            if style.theme_use() in ("vista", "xpnative", "winnative"):
                style.theme_use("default")
            configure_dark_scrollbars(style)

            heading_style = f"{style_name}.Heading" if style_name != "Treeview" else "Treeview.Heading"

            style.configure(
                style_name,
                background=theme.CARD_ALT,
                foreground=theme.TEXT,
                fieldbackground=theme.CARD_ALT,
                rowheight=36,
                borderwidth=0,
                relief="flat",
                font=(theme.FONT_FAMILY, 11),
            )
            style.configure(
                heading_style,
                background=theme.CARD,
                foreground=theme.TEXT_MUTED,
                relief="flat",
                borderwidth=0,
                padding=(8, 8),
                font=(theme.FONT_FAMILY, 10, "bold"),
            )
            style.map(
                heading_style,
                background=[("active", theme.CARD_HOVER)],
                foreground=[("active", theme.TEXT)],
            )
            style.map(
                style_name,
                background=[("selected", theme.PRIMARY)],
                foreground=[("selected", theme.PRIMARY_FOREGROUND)],
            )
            _configured_styles.add(style_name)

        self.tag_configure("odd", background=theme.ROW_STRIPE)
        self.tag_configure("even", background=theme.CARD_ALT)

        self._sort_reverse = {col: False for col in columns}

        for column in columns:
            self.heading(column, text=column.upper(), command=lambda c=column: self.sort_by_column(c))
            self.column(column, anchor="center", width=120)

        scrollbar = ttk.Scrollbar(master, orient="vertical", command=self.yview)
        self.configure(yscrollcommand=scrollbar.set)
        self._scrollbar = scrollbar

    def insert(self, parent, index, iid=None, **kw):
        """Intercepta insert para adicionar tags odd/even automaticamente."""
        tags = kw.get("tags", ())
        if isinstance(tags, str):
            tags = (tags,)
        else:
            tags = tuple(tags)

        current_children = len(self.get_children(parent))
        stripe_tag = "odd" if current_children % 2 != 0 else "even"

        if "odd" not in tags and "even" not in tags:
            kw["tags"] = tags + (stripe_tag,)

        return super().insert(parent, index, iid, **kw)

    def _reapply_stripes(self):
        """Reaplica a zebra depois de ordenação."""
        for index, item in enumerate(self.get_children("")):
            tags = list(self.item(item, "tags"))
            if "odd" in tags:
                tags.remove("odd")
            if "even" in tags:
                tags.remove("even")
            tags.append("odd" if index % 2 != 0 else "even")
            self.item(item, tags=tags)

    def sort_by_column(self, col):
        """Ordena a tabela clicando no cabeçalho (numérico/monetário BR ou texto)."""
        rows = [(self.set(k, col), k) for k in self.get_children("")]
        reverse = self._sort_reverse.get(col, False)

        try:
            rows.sort(key=lambda t: _parse_numeric_value(t[0]), reverse=reverse)
        except ValueError:
            rows.sort(key=lambda t: str(t[0]).lower(), reverse=reverse)

        for index, (_, k) in enumerate(rows):
            self.move(k, "", index)

        self._sort_reverse[col] = not reverse
        self._reapply_stripes()

    def pack(self, *args, **kwargs):
        if self._scrollbar.winfo_exists() and not self._scrollbar.winfo_ismapped():
            self._scrollbar.pack(side="right", fill="y")
        return super().pack(*args, **kwargs)

    def pack_forget(self):
        if self._scrollbar.winfo_exists():
            self._scrollbar.pack_forget()
        return super().pack_forget()

    def grid(self, *args, **kwargs):
        if self._scrollbar.winfo_exists() and not self._scrollbar.winfo_ismapped():
            self._scrollbar.grid()
        return super().grid(*args, **kwargs)

    def grid_forget(self):
        if self._scrollbar.winfo_exists():
            self._scrollbar.grid_forget()
        return super().grid_forget()

    def destroy(self):
        try:
            if hasattr(self, "_scrollbar") and self._scrollbar.winfo_exists():
                self._scrollbar.destroy()
        except Exception:
            pass
        return super().destroy()
