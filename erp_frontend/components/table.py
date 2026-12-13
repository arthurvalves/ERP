import tkinter as tk
from tkinter import ttk
from erp_frontend import theme

_configured_styles = set()


class TableComponent(ttk.Treeview):
    def __init__(self, master, columns, **kwargs):
        style_name = kwargs.pop("style", None) or "Treeview"
        super().__init__(master, columns=columns, show="headings", style=style_name, **kwargs)

        if style_name not in _configured_styles:
            style = ttk.Style()
            if style.theme_use() in ("vista", "xpnative", "winnative"):
                style.theme_use("default")

            heading_style = f"{style_name}.Heading" if style_name != "Treeview" else "Treeview.Heading"

            style.configure(
                style_name,
                background=theme.CARD_ALT,
                foreground=theme.TEXT,
                fieldbackground=theme.CARD_ALT,
                rowheight=32,
                borderwidth=0,
                font=(theme.FONT_FAMILY, 11),
            )
            style.configure(
                heading_style,
                background=theme.CARD,
                foreground=theme.TEXT,
                relief="flat",
                font=(theme.FONT_FAMILY, 11, "bold"),
            )
            style.map(
                heading_style,
                background=[("active", theme.SECONDARY)],
            )
            style.map(
                style_name,
                background=[("selected", theme.PRIMARY)],
                foreground=[("selected", theme.PRIMARY_FOREGROUND)],
            )
            _configured_styles.add(style_name)

        self.tag_configure("odd", background="#282828")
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
        tags = kw.get('tags', ())
        if isinstance(tags, str):
            tags = (tags,)
        else:
            tags = tuple(tags)
            
        current_children = len(self.get_children(parent))
        stripe_tag = "odd" if current_children % 2 != 0 else "even"
        
        if "odd" not in tags and "even" not in tags:
            kw['tags'] = tags + (stripe_tag,)
            
        return super().insert(parent, index, iid, **kw)
        
    def _reapply_stripes(self):
        """Reaplica a zebra depois de ordenação."""
        for index, item in enumerate(self.get_children("")):
            tags = list(self.item(item, "tags"))
            if "odd" in tags: tags.remove("odd")
            if "even" in tags: tags.remove("even")
            tags.append("odd" if index % 2 != 0 else "even")
            self.item(item, tags=tags)

    def sort_by_column(self, col):
        """Ordena a tabela clicando no cabeçalho."""
        l = [(self.set(k, col), k) for k in self.get_children('')]
        
        try:
            # Tenta ordenar numericamente se possível, removendo "R$"
            l.sort(key=lambda t: float(t[0].replace('R$', '').replace('.', '').replace(',', '.').strip()), reverse=self._sort_reverse[col])
        except ValueError:
            # Fallback para string
            l.sort(reverse=self._sort_reverse[col])

        for index, (val, k) in enumerate(l):
            self.move(k, '', index)

        self._sort_reverse[col] = not self._sort_reverse[col]
        self._reapply_stripes()

    def pack(self, *args, **kwargs):
        if self._scrollbar.winfo_ismapped() is False:
            self._scrollbar.pack(side="right", fill="y")
        return super().pack(*args, **kwargs)

    def grid(self, *args, **kwargs):
        if self._scrollbar.winfo_ismapped() is False:
            self._scrollbar.grid()
        return super().grid(*args, **kwargs)
