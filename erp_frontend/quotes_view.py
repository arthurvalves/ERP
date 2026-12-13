import customtkinter as ctk
from tkinter import messagebox
from erp_frontend.components.table import TableComponent
from erp_backend.services import quote_service
from erp_frontend.modals.quote_modal import QuoteModal
from erp_frontend import theme

class QuotesView(ctk.CTkFrame):
    def __init__(self, master, app_window, **kwargs):
        super().__init__(master, fg_color=theme.BG, **kwargs)
        self.app_window = app_window
        self.setup_ui()
        self.load_data()

    def setup_ui(self):
        from erp_frontend.components import ui
        
        header = ui.PageHeader(self, title="Orçamentos", subtitle="Crie e gerencie propostas comerciais")
        header.pack(fill="x", padx=theme.SP_6, pady=(theme.SP_5, theme.SP_4))

        btn_new = ctk.CTkButton(header.actions_frame, text="Novo Orçamento", command=self.new_quote, height=38, **theme.btn_primary())
        btn_new.pack(side="left", padx=(0, theme.SP_3))

        btn_convert = ctk.CTkButton(header.actions_frame, text="Converter em OS", command=self.convert_to_os, height=38, **theme.btn_success())
        btn_convert.pack(side="left", padx=(0, theme.SP_3))

        btn_wpp = ctk.CTkButton(header.actions_frame, text="📲 Enviar WhatsApp", command=self.send_whatsapp_selected, height=38, **theme.btn_secondary())
        btn_wpp.pack(side="left")

        card = ui.Card(self)
        card.pack(fill="both", expand=True, padx=theme.SP_6, pady=(0, theme.SP_3))

        search_frame = ctk.CTkFrame(card, fg_color="transparent")
        search_frame.pack(fill="x", padx=theme.SP_5, pady=(theme.SP_4, theme.SP_3))

        self.search_entry = ui.SearchEntry(search_frame, on_search=lambda v: self.load_data(), placeholder_text="Buscar por placa, cliente ou status...")
        self.search_entry.pack(side="left", fill="x", expand=True)

        self.empty_state = ui.EmptyState(card, icon="quote", title="Nenhum orçamento encontrado")

        columns = ("ORÇ #", "PLACA", "VEÍCULO", "CLIENTE", "STATUS", "TOTAL", "DATA")
        self.table = TableComponent(card, columns)
        self.table.column("ORÇ #", width=60)
        self.table.column("PLACA", width=100)
        self.table.column("VEÍCULO", width=200, anchor="w")
        self.table.column("CLIENTE", width=250, anchor="w")
        self.table.column("STATUS", width=120)
        self.table.column("TOTAL", width=120)
        self.table.column("DATA", width=150)
        self.table.pack(fill="both", expand=True, padx=theme.SP_5, pady=(0, theme.SP_5))
        self.table.bind("<Double-1>", lambda e: self.edit_selected())

        footer = ctk.CTkFrame(self, height=30, fg_color="transparent")
        footer.pack(side="bottom", fill="x", padx=theme.SP_6, pady=(0, theme.SP_3))
        ctk.CTkLabel(footer, text="Atalhos: F2 Editar | F5 Atualizar | Del Excluir", font=theme.font_body(11), text_color=theme.TEXT_MUTED).pack(pady=4)

    def load_data(self):
        search_term = self.search_entry.get().strip()
        for item in self.table.get_children():
            self.table.delete(item)

        quotes = quote_service.get_all_quotes(search_term)
        if not quotes:
            self.table.pack_forget()
            self.empty_state.pack(fill="both", expand=True, pady=40)
            return
            
        self.empty_state.pack_forget()
        self.table.pack(fill="both", expand=True, padx=15, pady=(0, 15))
        for row in quotes:
            self.table.insert("", "end", iid=str(row['id']), values=(
                f"{row['id']:05d}",
                row['plate'] or "--",
                row['model'] or "--",
                row['nome_razao_social'] or "--",
                row['status'],
                f"R$ {row['total']:.2f}",
                row['data_criacao'][:16] if row['data_criacao'] else "--"
            ))

    def new_quote(self):
        QuoteModal(self, on_save=self.load_data)

    def edit_selected(self):
        selected = self.table.selection()
        if not selected: return
        quote_id = int(selected[0])
        QuoteModal(self, quote_id=quote_id, on_save=self.load_data)

    def convert_to_os(self):
        selected = self.table.selection()
        if not selected: return
        quote_id = int(selected[0])
        os_id = quote_service.convert_quote_to_os(quote_id)
        if os_id:
            messagebox.showinfo("Sucesso", f"Orçamento convertido com sucesso!\n\nNova Ordem de Serviço #{os_id} foi criada.")
            self.load_data()

    def send_whatsapp_selected(self):
        from erp_frontend.components import ui_effects
        from erp_backend.services import whatsapp_service

        selected = self.table.selection()
        if not selected:
            ui_effects.show_toast(self, "Selecione um orçamento na tabela.", "warning")
            return
        quote_id = int(selected[0])
        try:
            pdf_path = whatsapp_service.send_quote_whatsapp(quote_id, copy_pdf=True)
        except ValueError:
            dialog = ctk.CTkInputDialog(
                text="Cliente sem telefone válido cadastrado.\nDigite o WhatsApp (com DDD):",
                title="Enviar Orçamento via WhatsApp",
            )
            tel = dialog.get_input()
            if not tel:
                return
            try:
                pdf_path = whatsapp_service.send_quote_whatsapp(quote_id, telefone=tel, copy_pdf=True)
            except ValueError as e:
                ui_effects.show_toast(self, str(e), "warning")
                return

        if pdf_path:
            ui_effects.show_toast(
                self,
                "Enviando Orçamento + PDF no WhatsApp... aguarde 5s sem mudar de janela.",
                "success",
            )
        else:
            ui_effects.show_toast(self, "Orçamento aberto no WhatsApp.", "success")
