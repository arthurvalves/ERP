import customtkinter as ctk
from tkinter import messagebox
from erp_frontend.components.table import TableComponent
from erp_backend.services import service_service
from erp_frontend import theme

from erp_frontend.components import ui_effects

class ServiceModal(ctk.CTkToplevel):
    def __init__(self, master, service_id=None, on_save=None):
        super().__init__(master)
        self.withdraw()
        self.title("🛠️ Editar Serviço" if service_id else "🛠️ Novo Serviço")
        self.configure(fg_color=theme.BG)
        self.transient(master)
        self.grab_set()

        self.service_id = service_id
        self.on_save = on_save

        self.setup_ui()
        if self.service_id:
            self.load_data()

        self.bind("<Escape>", lambda e: self._close())
        self.protocol("WM_DELETE_WINDOW", self._close)
        self.after(10, self._show_window)
        
    def _show_window(self):
        ui_effects.center_window(self, *theme.get_responsive_modal_size(self, "XL"))
        ui_effects.fade_in(self)

    def _close(self):
        ui_effects.fade_out_and_destroy(self)

    def setup_ui(self):
        frame = ctk.CTkFrame(self, **theme.card_frame_kwargs())
        frame.pack(fill="both", expand=True, padx=20, pady=20)

        ctk.CTkLabel(frame, text="Nome do Serviço:", font=theme.font_bold(14), text_color=theme.TEXT).pack(anchor="w", padx=10, pady=(10,0))
        self.ent_name = ctk.CTkEntry(frame, font=theme.font_body(14), fg_color=theme.INPUT_BG, border_color=theme.SECONDARY, height=40)
        self.ent_name.pack(fill="x", padx=10, pady=(0, 10))

        ctk.CTkLabel(frame, text="SKU / Código:", font=theme.font_body(12), text_color=theme.TEXT_MUTED).pack(anchor="w", padx=10)
        self.ent_sku = ctk.CTkEntry(frame, font=theme.font_body(14), fg_color=theme.INPUT_BG, border_color=theme.SECONDARY, height=40)
        self.ent_sku.pack(fill="x", padx=10, pady=(0, 10))

        ctk.CTkLabel(frame, text="Preço Padrão (R$):", font=theme.font_body(12), text_color=theme.TEXT_MUTED).pack(anchor="w", padx=10)
        self.ent_price = ctk.CTkEntry(frame, font=theme.font_body(14), fg_color=theme.INPUT_BG, border_color=theme.SECONDARY, height=40)
        self.ent_price.pack(fill="x", padx=10, pady=(0, 10))

        ctk.CTkLabel(frame, text="Categoria:", font=theme.font_body(12), text_color=theme.TEXT_MUTED).pack(anchor="w", padx=10)
        self.ent_category = ctk.CTkEntry(frame, font=theme.font_body(14), fg_color=theme.INPUT_BG, border_color=theme.SECONDARY, height=40)
        self.ent_category.pack(fill="x", padx=10, pady=(0, 10))

        ctk.CTkLabel(frame, text="Descrição:", font=theme.font_body(12), text_color=theme.TEXT_MUTED).pack(anchor="w", padx=10)
        self.ent_description = ctk.CTkEntry(frame, font=theme.font_body(14), fg_color=theme.INPUT_BG, border_color=theme.SECONDARY, height=40)
        self.ent_description.pack(fill="x", padx=10, pady=(0, 20))

        btn_save = ctk.CTkButton(frame, text="✅ SALVAR", command=self.save, height=44, **theme.btn_primary(font=theme.font_bold(16)))
        btn_save.pack(fill="x", padx=10, ipady=5, pady=(0,10))

    def load_data(self):
        from erp_backend.utils.db import fetchone
        service = fetchone("SELECT id, sku, nome as name, preco_venda as standard_price, referencia as description, categoria_id as category FROM products WHERE id = ?", (self.service_id,))
        if service:
            self.ent_name.insert(0, service['name'])
            self.ent_sku.insert(0, service['sku'] or "")
            self.ent_price.insert(0, f"{service['standard_price']:.2f}")
            self.ent_category.insert(0, service['category'] or "")
            self.ent_description.insert(0, service['description'] or "")

    def save(self):
        name = self.ent_name.get().strip()
        if not name:
            ui_effects.show_toast(self, "O nome do serviço é obrigatório.", "error")
            return

        try:
            price = float(self.ent_price.get().replace(",", "."))
        except ValueError:
            price = 0.0

        service_data = {
            "name": name,
            "sku": self.ent_sku.get().strip(),
            "standard_price": price,
            "category": self.ent_category.get().strip(),
            "description": self.ent_description.get().strip(),
        }

        try:
            service_service.create_or_update_service(service_data, self.service_id)
            if self.on_save:
                self.on_save()
            ui_effects.show_toast(self.master, "Serviço salvo com sucesso!", "success")
            self._close()
        except Exception as e:
            ui_effects.show_toast(self, str(e), "error")

class ServicesView(ctk.CTkFrame):
    def __init__(self, master, app_window, **kwargs):
        super().__init__(master, fg_color=theme.BG, **kwargs)
        self.app_window = app_window
        self.setup_ui()
        self.load_data()

    def setup_ui(self):
        top_frame = ctk.CTkFrame(self, fg_color="transparent")
        top_frame.pack(fill="x", padx=20, pady=10)

        self.search_entry = ctk.CTkEntry(top_frame, placeholder_text="🔎 BUSCAR SERVIÇO...", height=40,
                                          font=theme.font_body(16), fg_color=theme.CARD, border_color=theme.SECONDARY)
        self.search_entry.pack(side="left", fill="x", expand=True, padx=(0, 20))
        self.search_entry.bind("<KeyRelease>", lambda e: self.load_data())

        btn_new = ctk.CTkButton(top_frame, text="[ NOVO SERVIÇO ]", command=self.new_service, **theme.btn_primary())
        btn_new.pack(side="right", padx=5)

        btn_edit = ctk.CTkButton(top_frame, text="[ EDITAR ]", command=self.edit_selected, **theme.btn_secondary())
        btn_edit.pack(side="right", padx=5)

        columns = ("NOME DO SERVIÇO", "SKU", "CATEGORIA", "PREÇO PADRÃO")
        self.table = TableComponent(self, columns)
        self.table.column("NOME DO SERVIÇO", width=400, anchor="w")
        self.table.column("SKU", width=150)
        self.table.column("CATEGORIA", width=200)
        self.table.column("PREÇO PADRÃO", width=150)
        self.table.pack(fill="both", expand=True, padx=20, pady=10)
        self.table.bind("<Double-1>", lambda e: self.edit_selected())

    def load_data(self):
        search_term = self.search_entry.get().strip()
        for item in self.table.get_children():
            self.table.delete(item)

        services = service_service.get_all_services(search_term)
        for row in services:
            self.table.insert("", "end", iid=str(row['id']), values=(
                row['name'],
                row['sku'] or "--",
                row['category'] or "--",
                f"R$ {row['standard_price']:.2f}"
            ))

    def new_service(self):
        ServiceModal(self, on_save=self.load_data)

    def edit_selected(self):
        selected = self.table.selection()
        if not selected: return
        service_id = int(selected[0])
        ServiceModal(self, service_id=service_id, on_save=self.load_data)
