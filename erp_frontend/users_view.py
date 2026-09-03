import customtkinter as ctk
from tkinter import messagebox
from erp_frontend.components.table import TableComponent
from erp_backend.services import user_service
from erp_frontend.modals.user_modal import UserModal
from erp_frontend import theme

class UsersView(ctk.CTkFrame):
    def __init__(self, master, app_window, **kwargs):
        super().__init__(master, fg_color=theme.BG, **kwargs)
        self.app_window = app_window
        self.setup_ui()
        self.load_data()

    def setup_ui(self):
        top_frame = ctk.CTkFrame(self, fg_color="transparent")
        top_frame.pack(fill="x", padx=20, pady=10)

        self.search_entry = ctk.CTkEntry(top_frame, placeholder_text="🔍 BUSCAR USUÁRIO...", height=40, font=theme.font_body(14), fg_color=theme.CARD, border_color=theme.SECONDARY)
        self.search_entry.pack(side="left", fill="x", expand=True, padx=(0, 20))
        self.search_entry.bind("<KeyRelease>", lambda e: self.load_data())

        btn_new = ctk.CTkButton(top_frame, text="➕ NOVO USUÁRIO", command=self.new_user, **theme.btn_primary(font=theme.font_bold(14)))
        btn_new.pack(side="right")

        columns = ("ID", "NOME DE USUÁRIO", "PERFIL", "COMISSÃO PADRÃO")
        self.table = TableComponent(self, columns)
        self.table.column("ID", width=60)
        self.table.column("NOME DE USUÁRIO", width=300, anchor="w")
        self.table.column("PERFIL", width=150, anchor="w")
        self.table.column("COMISSÃO PADRÃO", width=150)

        self.table.pack(fill="both", expand=True, padx=20, pady=10)
        self.table.bind("<Double-1>", self.edit_user)

    def load_data(self):
        search_term = self.search_entry.get().strip()
        for item in self.table.get_children():
            self.table.delete(item)

        users = user_service.get_all_users(search_term)
        for u in users:
            com = (u['commission_rate'] or 0) * 100
            self.table.insert("", "end", iid=str(u['id']), values=(
                f"#{u['id']}",
                u['username'],
                u['profile'].upper(),
                f"{com:.0f}%"
            ))

    def new_user(self):
        UserModal(self, on_save=self.load_data)

    def edit_user(self, event=None):
        selected = self.table.selection()
        if not selected:
            return
        user_id = int(selected[0])
        UserModal(self, user_id=user_id, on_save=self.load_data)
