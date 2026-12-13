import customtkinter as ctk
from tkinter import messagebox, ttk, Menu
from erp_frontend.components.table import TableComponent
from erp_backend.services import customer_service
from erp_frontend.customer_modal import CustomerModal
from erp_frontend.modals.customer_vehicle_modal import CustomerVehiclesModal
from erp_frontend import theme

class CustomersView(ctk.CTkFrame):
    def __init__(self, master, app_window, **kwargs):
        super().__init__(master, fg_color=theme.BG, **kwargs)
        self.app_window = app_window
        self.setup_ui()
        self.load_data()
        self.bind_shortcuts()

    def setup_ui(self):
        from erp_frontend.components import ui

        # Header
        header = ui.PageHeader(self, title="Clientes", subtitle="Gerencie seus clientes e frotas")
        header.pack(fill="x", padx=theme.SP_6, pady=(theme.SP_5, theme.SP_3))

        btn_new = ctk.CTkButton(
            header.actions_frame,
            text="Novo Cliente",
            command=self.new_customer,
            height=38,
            width=136,
            **theme.btn_primary(),
        )
        btn_new.pack(side="left", padx=(0, theme.SP_2))

        btn_vehicles = ctk.CTkButton(
            header.actions_frame,
            text="Ver Veículos",
            command=self.view_customer_vehicles,
            height=38,
            width=130,
            **theme.btn_secondary(),
        )
        btn_vehicles.pack(side="left")

        # Main Card & Table
        self.card = ui.Card(self)
        self.card.pack(fill="both", expand=True, padx=theme.SP_6, pady=(0, theme.SP_2))

        search_frame = ctk.CTkFrame(self.card, fg_color="transparent", corner_radius=0)
        search_frame.pack(fill="x", padx=theme.SP_5, pady=(theme.SP_4, theme.SP_3))

        self.search_entry = ui.SearchEntry(
            search_frame,
            on_search=lambda v: self.load_data(),
            placeholder_text="Buscar por nome, CPF ou CNPJ...",
        )
        self.search_entry.pack(side="left", fill="x", expand=True)

        # Empty State
        self.empty_state = ui.EmptyState(self.card, icon="user", title="Nenhum cliente encontrado")

        # Table wrapper
        self.table_frame = ctk.CTkFrame(self.card, fg_color="transparent", corner_radius=0)
        self.table_frame.pack(fill="both", expand=True, padx=theme.SP_5, pady=(0, theme.SP_4))

        columns = ("NOME / RAZÃO SOCIAL", "CPF / CNPJ", "TELEFONE", "EMAIL", "ENDEREÇO")
        self.table = TableComponent(self.table_frame, columns, style="Customers.Treeview")
        self.table.column("NOME / RAZÃO SOCIAL", width=300, anchor="w")
        self.table.column("CPF / CNPJ", width=165, anchor="w")
        self.table.column("TELEFONE", width=145, anchor="w")
        self.table.column("EMAIL", width=200, anchor="w")
        self.table.column("ENDEREÇO", width=320, anchor="w")

        self.table.pack(fill="both", expand=True)
        self.table.bind("<Double-1>", lambda e: self.edit_selected())
        self.table.bind("<Button-3>", self._show_context_menu)
        self._create_context_menu()

        footer = ctk.CTkFrame(self, height=28, fg_color="transparent", corner_radius=0)
        footer.pack(side="bottom", fill="x", padx=theme.SP_6, pady=(0, theme.SP_2))
        ctk.CTkLabel(
            footer,
            text="Atalhos: F2 Editar  |  F5 Atualizar  |  Del Excluir",
            font=theme.font_body(11),
            text_color=theme.TEXT_MUTED,
        ).pack(pady=2)

    def bind_shortcuts(self):
        self.app_window.bind("<F2>", lambda e: self.edit_selected())
        self.app_window.bind("<F5>", lambda e: self.load_data())
        self.app_window.bind("<Delete>", lambda e: self.delete_selected())

    def unbind_shortcuts(self):
        self.app_window.unbind("<F2>")
        self.app_window.unbind("<F5>")
        self.app_window.unbind("<Delete>")

    def destroy(self):
        self.unbind_shortcuts()
        super().destroy()

    def _create_context_menu(self):
        self.context_menu = Menu(self.table, tearoff=0, font=(theme.FONT_FAMILY, 12),
                                  bg=theme.CARD, fg=theme.TEXT, activebackground=theme.PRIMARY,
                                  activeforeground=theme.PRIMARY_FOREGROUND)
        self.context_menu.add_command(label="Novo Cliente", command=self.new_customer)
        self.context_menu.add_command(label="Editar Cliente Selecionado", command=self.edit_selected)
        self.context_menu.add_separator()
        self.context_menu.add_command(label="Deletar Cliente Selecionado", command=self.delete_selected)

    def _show_context_menu(self, event):
        selection = self.table.selection()
        if selection:
            self.context_menu.entryconfigure("Editar Cliente Selecionado", state="normal")
            self.context_menu.entryconfigure("Deletar Cliente Selecionado", state="normal")
        else:
            self.context_menu.entryconfigure("Editar Cliente Selecionado", state="disabled")
            self.context_menu.entryconfigure("Deletar Cliente Selecionado", state="disabled")
        self.context_menu.post(event.x_root, event.y_root)

    def load_data(self):
        search_term = self.search_entry.get().strip()
        for item in self.table.get_children():
            self.table.delete(item)

        customers = customer_service.search_customers(search_term)
        if not customers:
            self.table_frame.pack_forget()
            self.empty_state.pack(fill="both", expand=True, pady=40)
            return

        self.empty_state.pack_forget()
        self.table_frame.pack(fill="both", expand=True, padx=theme.SP_5, pady=(0, theme.SP_4))
        for customer in customers:
            self.table.insert("", "end", iid=str(customer.id), values=(
                customer.nome_razao_social,
                customer.cpf_cnpj,
                customer.telefone or "--",
                customer.email or "--",
                customer.endereco or "--"
            ))

    def new_customer(self):
        CustomerModal(self, on_save=self.load_data)

    def edit_selected(self):
        selected = self.table.selection()
        if not selected:
            messagebox.showwarning("Aviso", "Selecione um cliente para editar.")
            return
        customer_id = int(selected[0])
        CustomerModal(self, customer_id=customer_id, on_save=self.load_data)

    def view_customer_vehicles(self):
        selected = self.table.selection()
        if not selected:
            messagebox.showwarning("Aviso", "Selecione um cliente para ver os veículos.")
            return
        customer_id = int(selected[0])
        customer_name = self.table.item(selected[0])['values'][0]
        CustomerVehiclesModal(self, customer_id=customer_id, customer_name=customer_name)

    def delete_selected(self):
        selected = self.table.selection()
        if not selected:
            messagebox.showwarning("Aviso", "Selecione um cliente para deletar.")
            return
        customer_id = int(selected[0])
        customer_name = self.table.item(selected[0])['values'][0]

        if messagebox.askyesno("Confirmar Exclusão", f"Tem certeza que deseja deletar o cliente '{customer_name}'?\n\nEsta ação não pode ser desfeita."):
            try:
                success = customer_service.delete_customer_by_id(customer_id)
                if success:
                    messagebox.showinfo("Sucesso", "Cliente deletado com sucesso.")
                    self.load_data()
            except ValueError as e:
                messagebox.showerror("Erro ao Deletar", str(e))
            except Exception as e:
                messagebox.showerror("Erro Crítico", f"Ocorreu um erro inesperado: {e}")
