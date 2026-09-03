import tkinter as tk
from tkinter import ttk
from erp_frontend import theme


class TableComponent(ttk.Treeview):
    def __init__(self, master, columns, **kwargs):
        style_name = kwargs.pop("style", None) or "Treeview"
        super().__init__(master, columns=columns, show="headings", style=style_name, **kwargs)

        style = ttk.Style()
        style.theme_use("default")

        heading_style = f"{style_name}.Heading" if style_name != "Treeview" else "Treeview.Heading"

        # Estilo (aplicado ao style_name específico desta tabela, garantindo
        # que cada tela mantenha suas próprias cores mesmo com múltiplas instâncias)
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

        for column in columns:
            self.heading(column, text=column.upper())
            self.column(column, anchor="center", width=120)

        scrollbar = ttk.Scrollbar(master, orient="vertical", command=self.yview)
        self.configure(yscrollcommand=scrollbar.set)
        self._scrollbar = scrollbar

    def pack(self, *args, **kwargs):
        if self._scrollbar.winfo_ismapped() is False:
            self._scrollbar.pack(side="right", fill="y")
        return super().pack(*args, **kwargs)

    def grid(self, *args, **kwargs):
        if self._scrollbar.winfo_ismapped() is False:
            self._scrollbar.grid()
        return super().grid(*args, **kwargs)
