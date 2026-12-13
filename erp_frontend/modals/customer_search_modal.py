import tkinter as tk

import customtkinter as ctk

from erp_backend.services import customer_service
from erp_frontend import theme
from erp_frontend.components import ui_effects

class CustomerSearchModal(ctk.CTkToplevel):
    def __init__(self, master):
        super().__init__(master)
        self.withdraw()
        self.title("🔍 Buscar Cliente")
        self.configure(fg_color=theme.BG)
        self.transient(master)
        self.grab_set()

        self.result = None
        self.customers = []

        self.protocol("WM_DELETE_WINDOW", self._close)
        self._setup_ui()
        self._refresh_list()
        self.after(10, self._show_window)
        
    def _show_window(self):
        ui_effects.center_window(self, *theme.MODAL_SIZE_MD)
        ui_effects.fade_in(self)

    def _setup_ui(self):
        from erp_frontend.components import ui

        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=theme.SP_5, pady=(theme.SP_5, theme.SP_3))

        self.search_entry = ctk.CTkEntry(
            top,
            placeholder_text="Buscar por nome, CPF ou CNPJ",
            **theme.entry_kwargs(corner_radius=theme.RADIUS_PILL, height=40),
        )
        self.search_entry.pack(side="left", fill="x", expand=True)
        self.search_entry.bind("<KeyRelease>", lambda event: self._refresh_list())
        self.search_entry.bind("<Return>", lambda event: self._confirm())

        ctk.CTkButton(top, text="🔍 Buscar", command=self._refresh_list, height=40, **theme.btn_primary()).pack(side="left", padx=(theme.SP_2, 0))

        list_card = ui.Card(self, fg_color=theme.CARD_ALT)
        list_card.pack(fill="both", expand=True, padx=theme.SP_5, pady=(0, theme.SP_4))

        self.listbox = tk.Listbox(
            list_card,
            height=15,
            bg=theme.CARD_ALT,
            fg=theme.TEXT,
            font=theme.font_body(13),
            selectbackground=theme.PRIMARY,
            selectforeground=theme.PRIMARY_FOREGROUND,
            highlightthickness=0,
            bd=0,
        )
        self.listbox.pack(fill="both", expand=True, padx=theme.SP_3, pady=theme.SP_3)
        self.listbox.bind("<Double-Button-1>", lambda event: self._confirm())
        self.listbox.bind("<Return>", lambda event: self._confirm())

        bottom = ctk.CTkFrame(self, fg_color="transparent")
        bottom.pack(fill="x", padx=theme.SP_5, pady=(0, theme.SP_5))

        ctk.CTkButton(bottom, text="❌ Cancelar", command=self._close, height=40, **theme.btn_secondary()).pack(side="right")
        ctk.CTkButton(bottom, text="✅ Selecionar", command=self._confirm, height=40, **theme.btn_primary()).pack(side="right", padx=(0, theme.SP_2))

    def _refresh_list(self):
        search_term = self.search_entry.get().strip()
        self.customers = customer_service.search_customers(search_term)

        self.listbox.delete(0, tk.END)
        for customer in self.customers:
            document = customer.cpf_cnpj or ""
            label = f"#{customer.id} - {customer.nome_razao_social} {document}".strip()
            self.listbox.insert(tk.END, label)

    def _confirm(self):
        selection = self.listbox.curselection()
        if not selection:
            return

        index = selection[0]
        if index < len(self.customers):
            self.result = self.customers[index].id
        ui_effects.fade_out_and_destroy(self)

    def _close(self):
        self.result = None
        ui_effects.fade_out_and_destroy(self)

    def get_input(self):
        self.wait_window()
        return self.result
