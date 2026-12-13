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
        from erp_frontend.components import ui
        
        header = ui.PageHeader(self, title="Usuários", subtitle="Gerencie acessos e comissões da equipe")
        header.pack(fill="x", padx=theme.SP_6, pady=(theme.SP_5, theme.SP_4))

        btn_new = ctk.CTkButton(header.actions_frame, text="Novo Usuário", command=self.new_user, height=38, **theme.btn_primary())
        btn_new.pack(side="left")

        card = ui.Card(self)
        card.pack(fill="both", expand=True, padx=theme.SP_6, pady=(0, theme.SP_6))

        search_frame = ctk.CTkFrame(card, fg_color="transparent")
        search_frame.pack(fill="x", padx=theme.SP_5, pady=(theme.SP_4, theme.SP_3))

        self.search_entry = ui.SearchEntry(search_frame, on_search=lambda v: self.load_data(), placeholder_text="Buscar por nome de usuário...")
        self.search_entry.pack(side="left", fill="x", expand=True)

        self.empty_state = ui.EmptyState(card, icon="user", title="Nenhum usuário encontrado")

        columns = ("ID", "NOME DE USUÁRIO", "PERFIL", "COMISSÃO PADRÃO")
        self.table = TableComponent(card, columns)
        self.table.column("ID", width=60)
        self.table.column("NOME DE USUÁRIO", width=300, anchor="w")
        self.table.column("PERFIL", width=150, anchor="w")
        self.table.column("COMISSÃO PADRÃO", width=150)

        self.table.pack(fill="both", expand=True, padx=theme.SP_5, pady=(0, theme.SP_5))
        self.table.bind("<Double-1>", self.edit_user)

    def load_data(self):
        search_term = self.search_entry.get().strip()
        for item in self.table.get_children():
            self.table.delete(item)

        users = user_service.get_all_users(search_term)
        if not users:
            self.table.pack_forget()
            self.empty_state.pack(fill="both", expand=True, pady=40)
            return
            
        self.empty_state.pack_forget()
        self.table.pack(fill="both", expand=True, padx=15, pady=(0, 15))
        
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
