import customtkinter as ctk
from tkinter import messagebox
from erp_frontend.components.table import TableComponent
from erp_backend.services import finance_service, whatsapp_service
from datetime import datetime
from erp_frontend import theme

class AccountsReceivableView(ctk.CTkFrame):
    def __init__(self, master, app_window, **kwargs):
        super().__init__(master, fg_color=theme.BG, **kwargs)
        self.app_window = app_window
        self.setup_ui()
        self.load_data()

    def setup_ui(self):
        from erp_frontend.components import ui

        header = ui.PageHeader(
            self,
            title="Contas a Receber",
            subtitle="Parcelas do crediário e pagamentos pendentes",
        )
        header.pack(fill="x", padx=theme.SP_6, pady=(theme.SP_5, theme.SP_4))

        btn_settle = ctk.CTkButton(
            header.actions_frame,
            text="Dar Baixa",
            command=self.settle_payment,
            height=38,
            width=120,
            **theme.btn_success(),
        )
        btn_settle.pack(side="left", padx=(0, theme.SP_3))

        btn_notify = ctk.CTkButton(
            header.actions_frame,
            text="Avisar WhatsApp",
            command=self.notify_customer,
            height=38,
            width=155,
            **theme.btn_primary(),
        )
        btn_notify.pack(side="left")

        card = ui.Card(self)
        card.pack(fill="both", expand=True, padx=theme.SP_6, pady=(0, theme.SP_6))

        search_frame = ctk.CTkFrame(card, fg_color="transparent")
        search_frame.pack(fill="x", padx=theme.SP_5, pady=(theme.SP_4, theme.SP_3))

        self.search_entry = ui.SearchEntry(
            search_frame,
            on_search=lambda v: self.load_data(),
            placeholder_text="Buscar por cliente ou nº da venda...",
        )
        self.search_entry.pack(side="left", fill="x", expand=True)

        self.empty_state = ui.EmptyState(card, icon="money", title="Nenhuma conta a receber encontrada")

        columns = ("CLIENTE", "VENDA", "PARCELA", "VENCIMENTO", "VALOR", "STATUS")
        self.table = TableComponent(card, columns)
        self.table.column("CLIENTE", width=350, anchor="w")
        self.table.column("VENDA", width=80)
        self.table.column("PARCELA", width=100)
        self.table.column("VENCIMENTO", width=120)
        self.table.column("VALOR", width=120)
        self.table.column("STATUS", width=120)

        self.table.tag_configure("overdue", foreground=theme.BADGE_DANGER_FG)
        self.table.tag_configure("pending", foreground=theme.BADGE_WARNING_FG)

        self.table.pack(fill="both", expand=True, padx=theme.SP_5, pady=(0, theme.SP_5))

    def load_data(self):
        search_term = self.search_entry.get().strip()
        for item in self.table.get_children():
            self.table.delete(item)

        receivables = finance_service.get_receivables(search_term)

        if not receivables:
            self.table.pack_forget()
            self.empty_state.pack(fill="both", expand=True, pady=40)
            return

        self.empty_state.pack_forget()
        self.table.pack(fill="both", expand=True, padx=theme.SP_5, pady=(0, theme.SP_5))

        for row in receivables:
            due_date_str = row['due_date']
            due_date = datetime.strptime(due_date_str, '%Y-%m-%d').strftime('%d/%m/%Y')
            tag = row['status']
            if tag == 'pending' and due_date_str < datetime.now().strftime('%Y-%m-%d'):
                tag = 'overdue'
            status = "ATRASADA" if tag == "overdue" else ("PENDENTE" if tag == "pending" else tag.upper())

            self.table.insert("", "end", iid=str(row['id']), values=(
                row['nome_razao_social'],
                f"#{row['sale_id']}",
                f"{row['installment_number']}/{row['total_installments']}",
                due_date,
                f"R$ {row['amount']:.2f}",
                status
            ), tags=(tag,))

    def settle_payment(self):
        selected = self.table.selection()
        if not selected:
            messagebox.showwarning("Aviso", "Selecione uma parcela para dar baixa.")
            return

        installment_id = int(selected[0])
        item_values = self.table.item(selected[0])['values']

        if messagebox.askyesno("Confirmar Baixa", f"Deseja realmente quitar a parcela de {item_values[4]} do cliente {item_values[0]}?"):
            dialog = ctk.CTkInputDialog(text="Qual a forma de pagamento?", title="Forma de Pagamento")
            payment_method = dialog.get_input()
            if not payment_method: payment_method = "DINHEIRO"

            try:
                finance_service.settle_installment(installment_id, payment_method.upper())
                messagebox.showinfo("Sucesso", "Parcela quitada com sucesso!")
                self.load_data()
            except Exception as e:
                messagebox.showerror("Erro", f"Não foi possível dar baixa na parcela.\n\nDetalhes: {e}")

    def notify_customer(self):
        selected = self.table.selection()
        if not selected:
            messagebox.showwarning("Aviso", "Selecione uma parcela para notificar o cliente.")
            return

        installment_id = int(selected[0])
        details = finance_service.get_installment_details_for_notification(installment_id)

        if not details or not details['telefone']:
            messagebox.showerror("Erro", "Cliente não possui um número de telefone cadastrado.")
            return

        if messagebox.askyesno("Confirmar Envio", f"Enviar notificação via WhatsApp para {details['nome_razao_social']} sobre a parcela de R$ {details['amount']:.2f}?"):
            try:
                due_date_obj = datetime.strptime(details['due_date'], '%Y-%m-%d')
                whatsapp_service.send_installment_due_date_whatsapp(
                    telefone=details['telefone'],
                    customer_name=details['nome_razao_social'],
                    due_date=due_date_obj,
                    amount=details['amount'],
                    installment_str=f"{details['installment_number']}/{details['total_installments']}",
                    installment_id=installment_id,
                )
            except ValueError as e:
                messagebox.showerror("Erro", str(e))
            except Exception as e:
                messagebox.showerror("Erro", f"Falha ao tentar abrir o WhatsApp.\n\nDetalhes: {e}")
