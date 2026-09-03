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
        top_frame = ctk.CTkFrame(self, fg_color="transparent")
        top_frame.pack(fill="x", padx=20, pady=10)

        self.search_entry = ctk.CTkEntry(top_frame, placeholder_text="🔎 BUSCA: FORNECEDOR OU DESCRIÇÃO...", height=40,
                                          font=theme.font_body(16), fg_color=theme.CARD, border_color=theme.SECONDARY)
        self.search_entry.pack(side="left", fill="x", expand=True, padx=(0, 20))
        self.search_entry.bind("<KeyRelease>", lambda e: self.load_data())

        btn_settle = ctk.CTkButton(top_frame, text="[ DAR BAIXA (PAGAR) ]", command=self.settle_payment, **theme.btn_success())
        btn_settle.pack(side="right", padx=5)

        columns = ("FORNECEDOR", "DESCRIÇÃO", "VENCIMENTO", "VALOR", "PRAZO")
        self.table = TableComponent(self, columns)
        self.table.column("FORNECEDOR", width=350, anchor="w")
        self.table.column("DESCRIÇÃO", width=250)
        self.table.column("VENCIMENTO", width=120)
        self.table.column("VALOR", width=120)
        self.table.column("PRAZO", width=150)

        self.table.tag_configure("red", foreground=theme.DANGER)
        self.table.tag_configure("yellow", foreground="#f39c12")
        self.table.tag_configure("green", foreground=theme.SUCCESS)

        self.table.pack(fill="both", expand=True, padx=20, pady=10)

    def load_data(self):
        search_term = self.search_entry.get().strip()
        for item in self.table.get_children():
            self.table.delete(item)

        payables = payable_service.get_payables(search_term)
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
