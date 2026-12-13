import customtkinter as ctk
from tkinter import messagebox
from erp_frontend.components.table import TableComponent
from erp_backend.services import payable_service
from datetime import datetime
from erp_frontend import theme

class AccountsPayableView(ctk.CTkFrame):
    def __init__(self, master, app_window, **kwargs):
        super().__init__(master, fg_color=theme.BG, **kwargs)
        self.app_window = app_window
        self.setup_ui()
        self.load_data()

    def setup_ui(self):
        from erp_frontend.components import ui
        
        header = ui.PageHeader(self, title="Contas a Pagar", subtitle="Gerencie boletos e duplicatas de fornecedores")
        header.pack(fill="x", padx=theme.SP_6, pady=(theme.SP_5, theme.SP_4))

        btn_settle = ctk.CTkButton(header.actions_frame, text="Dar Baixa (Pagar)", command=self.settle_payment, height=38, **theme.btn_success())
        btn_settle.pack(side="left")

        card = ui.Card(self)
        card.pack(fill="both", expand=True, padx=theme.SP_6, pady=(0, theme.SP_6))

        search_frame = ctk.CTkFrame(card, fg_color="transparent")
        search_frame.pack(fill="x", padx=theme.SP_5, pady=(theme.SP_4, theme.SP_3))

        self.search_entry = ui.SearchEntry(search_frame, on_search=lambda v: self.load_data(), placeholder_text="Buscar por fornecedor ou descrição...")
        self.search_entry.pack(side="left", fill="x", expand=True)

        self.empty_state = ui.EmptyState(card, icon="money", title="Nenhuma conta a pagar encontrada")

        columns = ("FORNECEDOR", "DESCRIÇÃO", "VENCIMENTO", "VALOR", "PRAZO")
        self.table = TableComponent(card, columns)
        self.table.column("FORNECEDOR", width=350, anchor="w")
        self.table.column("DESCRIÇÃO", width=250)
        self.table.column("VENCIMENTO", width=120)
        self.table.column("VALOR", width=120)
        self.table.column("PRAZO", width=150)

        self.table.tag_configure("red", foreground=theme.BADGE_DANGER_FG)
        self.table.tag_configure("yellow", foreground=theme.BADGE_WARNING_FG)
        self.table.tag_configure("green", foreground=theme.BADGE_SUCCESS_FG)

        self.table.pack(fill="both", expand=True, padx=theme.SP_5, pady=(0, theme.SP_5))

    def load_data(self):
        search_term = self.search_entry.get().strip()
        for item in self.table.get_children():
            self.table.delete(item)

        payables = payable_service.get_payables(search_term)
        
        if not payables:
            self.table.pack_forget()
            self.empty_state.pack(fill="both", expand=True, pady=40)
            return
            
        self.empty_state.pack_forget()
        self.table.pack(fill="both", expand=True, padx=15, pady=(0, 15))
        
        for row in payables:
            due_date = datetime.strptime(row['due_date'], '%Y-%m-%d').strftime('%d/%m/%Y')
            
            days = row['days_until_due']
            
            if days <= 7:
                tag = "red"
                prazo_str = f"Crítico ({int(days)} dias)" if days >= 0 else f"Atrasado ({-int(days)} dias)"
            elif 7 < days <= 21:
                tag = "yellow"
                prazo_str = f"Atenção ({int(days)} dias)"
            else:
                tag = "green"
                prazo_str = f"Tranquilo ({int(days)} dias)"

            fornecedor = row['supplier_name'] or "-- N/A --"

            self.table.insert("", "end", iid=str(row['id']), values=(
                fornecedor,
                row['installment_number'],
                due_date,
                f"R$ {row['amount']:.2f}",
                prazo_str
            ), tags=(tag,))

    def settle_payment(self):
        selected = self.table.selection()
        if not selected:
            messagebox.showwarning("Aviso", "Selecione uma conta para dar baixa.")
            return

        payable_id = int(selected[0])
        item_values = self.table.item(selected[0])['values']

        if messagebox.askyesno("Confirmar Pagamento", f"Deseja confirmar o pagamento de {item_values[3]} para {item_values[0]}?"):
            try:
                payable_service.settle_payable(payable_id)
                messagebox.showinfo("Sucesso", "Conta paga com sucesso!")
                self.load_data()
            except Exception as e:
                messagebox.showerror("Erro", f"Não foi possível dar baixa.\n\nDetalhes: {e}")
