import customtkinter as ctk
from tkinter import messagebox
from erp_frontend.components.table import TableComponent
from erp_backend.services import history_service
from datetime import datetime
from erp_frontend import theme

class HistoryView(ctk.CTkFrame):
    def __init__(self, master, app_window, **kwargs):
        super().__init__(master, fg_color=theme.BG, **kwargs)
        self.app_window = app_window
        self.setup_ui()

    def setup_ui(self):
        from erp_frontend.components import ui
        
        header = ui.PageHeader(self, title="Histórico de Veículo", subtitle="Busque todo o histórico de manutenções de um veículo pela placa")
        header.pack(fill="x", padx=theme.SP_6, pady=(theme.SP_5, theme.SP_4))

        self.info_frame = ui.Card(self)
        self.info_frame.pack(fill="x", padx=theme.SP_6, pady=(0, theme.SP_3), ipady=10)
        self.lbl_vehicle_info = ctk.CTkLabel(self.info_frame, text="Veículo: -- | Cliente: --", font=theme.font_bold(15), text_color=theme.TEXT)
        self.lbl_vehicle_info.pack(padx=theme.SP_5)
        self.info_frame.pack_forget()

        card = ui.Card(self)
        card.pack(fill="both", expand=True, padx=theme.SP_6, pady=(0, theme.SP_6))

        search_frame = ctk.CTkFrame(card, fg_color="transparent")
        search_frame.pack(fill="x", padx=theme.SP_5, pady=(theme.SP_4, theme.SP_3))

        self.search_entry = ui.SearchEntry(search_frame, on_search=lambda v: self.search_history(), placeholder_text="Digite a placa do veículo...")
        self.search_entry.pack(side="left", fill="x", expand=True)

        self.empty_state = ui.EmptyState(card, icon="search", title="Nenhum histórico encontrado")

        self.container = ctk.CTkFrame(card, fg_color="transparent")
        self.container.grid_columnconfigure(0, weight=1)
        self.container.grid_rowconfigure(0, weight=1)
        self.container.grid_rowconfigure(1, weight=1)

        os_columns = ("OS #", "DATA", "STATUS", "TOTAL")
        self.os_table = TableComponent(self.container, os_columns)
        self.os_table.grid(row=0, column=0, sticky="nsew", pady=(0, 10))
        self.os_table.bind("<<TreeviewSelect>>", self.on_os_selected)

        items_columns = ("TIPO", "DESCRIÇÃO DO ITEM/SERVIÇO", "TÉCNICO RESPONSÁVEL", "QTD", "VALOR")
        self.items_table = TableComponent(self.container, items_columns)
        self.items_table.column("TIPO", width=100)
        self.items_table.column("DESCRIÇÃO DO ITEM/SERVIÇO", width=400, anchor="w")
        self.items_table.column("TÉCNICO RESPONSÁVEL", width=200)
        self.items_table.grid(row=1, column=0, sticky="nsew")

        self.history_data = []

    def search_history(self, event=None):
        plate = self.search_entry.get()
        if not plate:
            self.container.pack_forget()
            self.empty_state.pack(fill="both", expand=True, pady=40)
            return

        for i in self.os_table.get_children(): self.os_table.delete(i)
        for i in self.items_table.get_children(): self.items_table.delete(i)
        self.info_frame.pack_forget()

        vehicle_data, history = history_service.get_vehicle_history_by_plate(plate)
        self.history_data = history

        if not vehicle_data or not history:
            self.container.pack_forget()
            self.empty_state.pack(fill="both", expand=True, pady=40)
            return

        self.empty_state.pack_forget()
        self.container.pack(fill="both", expand=True, padx=15, pady=(0, 15))

        self.info_frame.pack(fill="x", padx=20, pady=10, ipady=10)
        vehicle_str = f"{vehicle_data.get('brand', '')} {vehicle_data.get('model', '')} ({vehicle_data.get('year', 'N/A')})"
        customer_str = vehicle_data.get('nome_razao_social', 'N/A')
        self.lbl_vehicle_info.configure(text=f"Veículo: {vehicle_str}   |   Cliente: {customer_str}")

        for so in history:
            date_formatted = datetime.strptime(so['data_abertura'], '%Y-%m-%d %H:%M:%S').strftime('%d/%m/%Y')
            self.os_table.insert("", "end", iid=str(so['id']), values=(
                f"{so['id']:05d}",
                date_formatted,
                so['status'],
                f"R$ {so['total_geral']:.2f}"
            ))

    def on_os_selected(self, event=None):
        selected = self.os_table.selection()
        if not selected:
            return

        os_id = int(selected[0])

        for i in self.items_table.get_children(): self.items_table.delete(i)

        selected_os = next((so for so in self.history_data if so['id'] == os_id), None)

        if selected_os and 'items' in selected_os:
            for item in selected_os['items']:
                self.items_table.insert("", "end", values=(
                    item['tipo'].upper(),
                    item['product_name'],
                    item.get('technician_name', 'N/A'),
                    f"{item['quantidade']:.2f}",
                    f"R$ {item['preco_unitario']:.2f}"
                ))
