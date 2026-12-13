import customtkinter as ctk
from tkinter import messagebox
from erp_backend.utils.db import get_connection
from erp_frontend.components.table import TableComponent
from erp_backend.services import vehicle_service, customer_service, quote_service
from erp_frontend.modals.customer_search_modal import CustomerSearchModal
from erp_frontend.modals.vehicle_modal import VehicleModal
from erp_frontend import theme

class QuoteModal(ctk.CTkToplevel):
    def __init__(self, master, quote_id=None, on_save=None):
        super().__init__(master)
        self.configure(fg_color=theme.BG)
        self.withdraw()

        self.title(f"Orçamento #{quote_id}" if quote_id else "Novo Orçamento")
        self.transient(master)
        self.grab_set()

        self.quote_id = quote_id
        self.on_save = on_save
        self.items = []
        self.customer_id = None
        self.vehicle_id = None

        self._setup_ui()
        self.load_data()
        self.bind("<Escape>", lambda e: self.close())
        self._show_window()

    def _show_window(self):
        from erp_frontend.components import ui_effects
        ui_effects.show_modal(self, *theme.get_responsive_modal_size(self, "XL"))
        
    def close(self):
        from erp_frontend.components import ui_effects
        ui_effects.fade_out_and_destroy(self)

    def _setup_ui(self):
        # HEADER
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=20, pady=(20, 0))
        ctk.CTkLabel(header, text="📝  " + (f"Orçamento #{self.quote_id}" if self.quote_id else "Novo Orçamento"), 
                     font=theme.font_title(24), text_color=theme.TEXT).pack(side="left")

        self.frame = ctk.CTkFrame(self, **theme.card_frame_kwargs())
        self.frame.pack(fill="both", expand=True, padx=20, pady=20)

        f_header = ctk.CTkFrame(self.frame, fg_color="transparent")
        f_header.pack(fill="x", pady=(10, 10), padx=10)

        f_placa_box = ctk.CTkFrame(f_header, fg_color="#FFFFFF", border_color="#000000", border_width=1, corner_radius=6, width=160, height=60)
        f_placa_box.pack_propagate(False)
        f_placa_box.pack(side="left", padx=10)
        
        placa_top = ctk.CTkFrame(f_placa_box, fg_color="#003399", height=15, corner_radius=0)
        placa_top.pack(fill="x", side="top")
        ctk.CTkLabel(placa_top, text="MERCOSUL", text_color="#FFFFFF", font=("Arial", 8, "bold"), height=15).pack()
        
        self.ent_placa = ctk.CTkEntry(f_placa_box, font=theme.font_title(24), fg_color="transparent", border_width=0, 
                                      text_color="#000000", justify="center")
        self.ent_placa.pack(fill="both", expand=True, pady=(2, 0))
        self.ent_placa.bind("<Return>", self.search_vehicle_by_plate)
        self.ent_placa.bind("<KeyRelease>", self._format_plate)

        self.lbl_vehicle_info = ctk.CTkLabel(f_header, text="🚘 Veículo: --", font=theme.font_body(14), text_color=theme.TEXT, anchor="w")
        self.lbl_vehicle_info.pack(side="left", expand=True, fill="x", padx=10)

        self.lbl_customer_info = ctk.CTkLabel(f_header, text="👤 Cliente: --", font=theme.font_body(14), text_color=theme.TEXT, anchor="w")
        self.lbl_customer_info.pack(side="left", expand=True, fill="x", padx=10)

        self.btn_edit_vehicle = ctk.CTkButton(f_header, text="EDITAR", command=self.edit_vehicle, state="disabled", **theme.btn_secondary(font=theme.font_bold(12)))
        self.btn_edit_vehicle.pack(side="left", padx=10)

        f_add = ctk.CTkFrame(self.frame, fg_color=theme.CARD_ALT, corner_radius=theme.RADIUS, border_width=1, border_color=theme.BORDER_SUBTLE)
        f_add.pack(fill="x", padx=15, pady=10, ipady=6)

        ctk.CTkLabel(f_add, text="Inserir Peça/Serviço (SKU/Cód):", font=theme.font_bold(12), text_color=theme.TEXT_MUTED).pack(side="left", padx=10)
        self.ent_code = ctk.CTkEntry(f_add, placeholder_text="SKU ou Cód. Barras", width=250, **theme.entry_kwargs(height=36))
        self.ent_code.pack(side="left", padx=5)
        self.ent_code.bind("<Return>", lambda e: self.add_item())

        ctk.CTkLabel(f_add, text="Qtd:", font=theme.font_bold(12), text_color=theme.TEXT_MUTED).pack(side="left", padx=5)
        self.ent_qtd = ctk.CTkEntry(f_add, width=65, **theme.entry_kwargs(height=36))
        self.ent_qtd.insert(0, "1")
        self.ent_qtd.pack(side="left", padx=5)
        self.ent_qtd.bind("<Return>", lambda e: self.add_item())

        btn_add = ctk.CTkButton(f_add, height=36, text="ADICIONAR", command=self.add_item, **theme.btn_secondary())
        btn_add.pack(side="left", padx=10)

        columns = ("TIPO", "CÓDIGO", "NOME", "QTD", "UNIT", "TOTAL")
        self.table = TableComponent(self.frame, columns)
        self.table.pack(fill="both", expand=True, padx=5, pady=5)
        self.table.bind("<Delete>", self.remove_item)

        f_footer = ctk.CTkFrame(self.frame, fg_color="transparent")
        f_footer.pack(fill="x", side="bottom", padx=15, pady=(10, 5))

        self.lbl_tot_geral = ctk.CTkLabel(f_footer, text="TOTAL GERAL: R$ 0.00", font=theme.font_title(24), text_color=theme.PRIMARY)
        self.lbl_tot_geral.pack(side="left", padx=10)

        btn_salvar = ctk.CTkButton(f_footer, text="✅ SALVAR ORÇAMENTO", height=45, command=self.save, **theme.btn_primary(font=theme.font_bold(16)))
        btn_salvar.pack(side="right", padx=10)

        btn_wpp = ctk.CTkButton(f_footer, text="📲 WHATSAPP", height=45, command=self.send_whatsapp, **theme.btn_success())
        btn_wpp.pack(side="right", padx=6)
        
        btn_cancel = ctk.CTkButton(f_footer, text="CANCELAR", height=45, command=self.close, **theme.btn_secondary())
        btn_cancel.pack(side="right", padx=10)

    def load_data(self):
        if not self.quote_id:
            self.refresh_items()
            return
        quote_data, items_data = quote_service.get_quote_details(self.quote_id)
        if quote_data:
            self.customer_id = quote_data.get('customer_id')
            self.vehicle_id = quote_data.get('vehicle_id')

            if self.vehicle_id:
                v = vehicle_service.get_vehicle_by_id(self.vehicle_id)
                if v:
                    self.ent_placa.insert(0, v.plate)
                    self.lbl_vehicle_info.configure(text=f"🚘 Veículo: {v.brand} {v.model}")
                    self.btn_edit_vehicle.configure(state="normal")
            
            if self.customer_id:
                c = customer_service.get_customer_by_id(self.customer_id)
                if c:
                    self.lbl_customer_info.configure(text=f"👤 Cliente: {c.nome_razao_social}")
            
            for item in items_data:
                self.items.append({
                    'product_id': item['product_id'],
                    'tipo': 'servico' if item['is_servico'] else 'peca',
                    'nome': item['nome'],
                    'codigo': item['sku'] or item['codigo_barras'],
                    'quantidade': item['quantidade'],
                    'preco_unitario': item['preco_unitario']
                })
            self.refresh_items()

    def refresh_items(self):
        for item in self.table.get_children(): self.table.delete(item)
        total = 0.0
        for i, item in enumerate(self.items):
            subtotal = item['quantidade'] * item['preco_unitario']
            total += subtotal
            self.table.insert("", "end", iid=str(i), values=(
                f"[{item['tipo'].upper()}]", item['codigo'], item['nome'],
                f"{item['quantidade']:.2f}", f"R$ {item['preco_unitario']:.2f}", f"R$ {subtotal:.2f}"
            ))
        self.lbl_tot_geral.configure(text=f"TOTAL GERAL: R$ {total:.2f}")

    def remove_item(self, event=None):
        selected = self.table.selection()
        if not selected: return
        idx = int(selected[0])
        del self.items[idx]
        self.refresh_items()

    def search_vehicle_by_plate(self, event=None):
        from erp_frontend.components import ui_effects
        plate = self.ent_placa.get().strip().upper()
        if not plate: return
        vehicle = vehicle_service.get_vehicle_by_plate(plate)
        if vehicle:
            self.vehicle_id = vehicle.id
            self.customer_id = vehicle.customer_id
            self.lbl_vehicle_info.configure(text=f"🚘 Veículo: {vehicle.brand} {vehicle.model}")
            self.btn_edit_vehicle.configure(state="normal")
            c = customer_service.get_customer_by_id(self.customer_id)
            if c:
                self.lbl_customer_info.configure(text=f"👤 Cliente: {c.nome_razao_social}")
        else:
            ui_effects.show_toast(self, f"Veículo {plate} não encontrado.", "warning")
            if messagebox.askyesno("Veículo Não Encontrado", f"A placa '{plate}' não está cadastrada.\nDeseja cadastrar um novo veículo agora?"):
                self.edit_vehicle(plate_suggestion=plate)
    def edit_vehicle(self, plate_suggestion=None):
        if not self.customer_id:
            customer_id = CustomerSearchModal(self).get_input()
            if not customer_id:
                messagebox.showwarning("Aviso", "É necessário selecionar um cliente para adicionar ou editar um veículo.")
                return
            self.customer_id = customer_id

        initial_plate = plate_suggestion or self.ent_placa.get().strip().upper()
        vehicle_modal = VehicleModal(self, customer_id=self.customer_id, vehicle_id=self.vehicle_id, initial_plate=initial_plate)
        new_vehicle_id = vehicle_modal.get_input()

        if new_vehicle_id:
            self.vehicle_id = new_vehicle_id
            vehicle = vehicle_service.get_vehicle_by_id(self.vehicle_id)
            if vehicle:
                self.ent_placa.delete(0, 'end')
                self.ent_placa.insert(0, vehicle.plate)
                self.lbl_vehicle_info.configure(text=f"🚘 Veículo: {vehicle.brand} {vehicle.model}")
                if getattr(vehicle, 'customer_id', None) and vehicle.customer_id:
                    self.customer_id = vehicle.customer_id
                    c = customer_service.get_customer_by_id(self.customer_id)
                    if c:
                        self.lbl_customer_info.configure(text=f"👤 Cliente: {c.nome_razao_social}")
                self.btn_edit_vehicle.configure(state="normal")

    def add_item(self):
        code = self.ent_code.get().strip()
        try: qtd = float(self.ent_qtd.get().replace(",", "."))
        except ValueError: qtd = 1.0
        if not code: return

        conn = get_connection()
        cur = conn.cursor()
        cur.execute("SELECT id, nome, sku, codigo_barras, preco_venda, is_servico FROM products WHERE sku = ? OR codigo_barras = ?", (code, code))
        row = cur.fetchone()
        conn.close()

        if not row:
            messagebox.showwarning("Não Encontrado", f"Peça/Serviço '{code}' não localizado no sistema.")
            return

        self.items.append({
            'product_id': row['id'],
            'tipo': 'servico' if row['is_servico'] else 'peca',
            'nome': row['nome'],
            'codigo': row['sku'] or row['codigo_barras'],
            'quantidade': qtd,
            'preco_unitario': row['preco_venda'] or 0.0,
        })

        self.ent_code.delete(0, 'end')
        self.ent_qtd.delete(0, 'end')
        self.ent_qtd.insert(0, "1")
        self.refresh_items()
        self.ent_code.focus_set()
      
    def save(self):
        from erp_frontend.components import ui_effects
        from erp_backend.utils.db import transaction, execute_with_conn

        if not hasattr(self, 'vehicle_id') or not self.vehicle_id:
            ui_effects.show_toast(self, "Selecione um veículo válido.", "warning")
            return
            
        if not self.items:
            ui_effects.show_toast(self, "O orçamento precisa de itens.", "warning")
            return

        total = sum(i['quantidade'] * i['preco_unitario'] for i in self.items)
        
        try:
            with transaction() as conn:
                if self.quote_id:
                    execute_with_conn(conn, "UPDATE quotes SET vehicle_id=?, customer_id=?, total=? WHERE id=?", 
                                      (self.vehicle_id, getattr(self, 'customer_id', None), total, self.quote_id))
                    execute_with_conn(conn, "DELETE FROM quote_items WHERE quote_id=?", (self.quote_id,))
                    q_id = self.quote_id
                else:
                    q_id = execute_with_conn(conn, "INSERT INTO quotes (vehicle_id, customer_id, total) VALUES (?, ?, ?)", 
                                             (self.vehicle_id, getattr(self, 'customer_id', None), total))
                
                for item in self.items:
                    execute_with_conn(conn, "INSERT INTO quote_items (quote_id, product_id, quantidade, preco_unitario) VALUES (?, ?, ?, ?)",
                                      (q_id, item['product_id'], item['quantidade'], item['preco_unitario']))
            
            ui_effects.show_toast(self.master, "Orçamento salvo com sucesso!", "success")
            if getattr(self, 'on_save', None): self.on_save()
            self.close()
        except Exception as e:
            ui_effects.show_toast(self, f"Erro ao salvar: {e}", "error")

    def send_whatsapp(self):
        from erp_frontend.components import ui_effects
        from erp_backend.services import whatsapp_service

        if not self.quote_id:
            ui_effects.show_toast(self, "Salve o orçamento primeiro antes de enviar no WhatsApp.", "warning")
            return
        try:
            pdf_path = whatsapp_service.send_quote_whatsapp(self.quote_id, copy_pdf=True)
        except ValueError:
            dialog = ctk.CTkInputDialog(
                text="Cliente sem telefone válido cadastrado.\nDigite o WhatsApp (com DDD):",
                title="Enviar Orçamento via WhatsApp",
            )
            tel = dialog.get_input()
            if not tel:
                return
            try:
                pdf_path = whatsapp_service.send_quote_whatsapp(self.quote_id, telefone=tel, copy_pdf=True)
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

    def _format_plate(self, event=None):
        if event and event.keysym in ('BackSpace', 'Delete', 'Left', 'Right'): return
        from erp_backend.utils import validators
        raw = self.ent_placa.get()
        formatted = validators.format_plate(raw)
        self.ent_placa.delete(0, 'end')
        self.ent_placa.insert(0, formatted)
