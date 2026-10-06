import customtkinter as ctk
from tkinter import messagebox, simpledialog, ttk, Menu
from erp_frontend.components.table import TableComponent
from erp_backend.utils.db import get_connection
from erp_backend.services.sales_service import create_sale, add_sale_item
from erp_backend.services import vehicle_service, customer_service, user_service
from erp_frontend.modals.customer_search_modal import CustomerSearchModal
from erp_frontend.modals.vehicle_modal import VehicleModal
from erp_frontend import theme
from erp_frontend.components import ui_effects

class OSModal(ctk.CTkToplevel):
    def __init__(self, master, os_id=None, on_save=None):
        super().__init__(master)
        self.withdraw()
        self.title(f"🛠️ Ordem de Serviço #{os_id}" if os_id else "🛠️ Nova Ordem de Serviço")
        self.configure(fg_color=theme.BG)
        self.transient(master)
        self.grab_set()

        self.os_id = os_id
        self.on_save = on_save
        self.items = []
        self.customer_id = None
        self.vehicle_id = None
        self.technicians = user_service.get_technicians()

        self.setup_ui()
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
        from erp_frontend.components import ui
        
        self.frame = ctk.CTkFrame(self, fg_color=theme.BG)
        self.frame.pack(fill="both", expand=True, padx=20, pady=20)
        
        # Warranty Warning (Discreta no topo)
        self.f_warranty_warning = ctk.CTkFrame(self.frame, fg_color=theme.PRIMARY, corner_radius=theme.RADIUS, height=30)
        self.lbl_warranty = ctk.CTkLabel(self.f_warranty_warning, text="ℹ️ Veículo possui itens em garantia ativa.", font=theme.font_bold(12), text_color=theme.PRIMARY_FOREGROUND)
        self.lbl_warranty.pack(pady=5)
        # Escondido por padrão, mas se mostrar, vamos dar pack antes do layout
        
        # Layout em 2 colunas
        self.col_left = ctk.CTkFrame(self.frame, fg_color="transparent")
        self.col_left.pack(side="left", fill="both", expand=True, padx=(0, 10))
        
        self.col_right = ui.Card(self.frame)
        self.col_right.configure(width=320)
        self.col_right.pack_propagate(False)
        self.col_right.pack(side="right", fill="y")
        
        # === ESQUERDA ===
        
        # Bloco Superior Esquerdo: Placa + Cliente/Veículo
        f_top_left = ctk.CTkFrame(self.col_left, fg_color="transparent")
        f_top_left.pack(fill="x", pady=(0, 10))
        
        # Placa (Mercosul style)
        f_placa_box = ctk.CTkFrame(f_top_left, fg_color="#FFFFFF", border_color="#000000", border_width=1, corner_radius=6, width=160, height=60)
        f_placa_box.pack_propagate(False)
        f_placa_box.pack(side="left", padx=(0, 15))
        
        placa_top = ctk.CTkFrame(f_placa_box, fg_color="#003399", height=15, corner_radius=0)
        placa_top.pack(fill="x", side="top")
        ctk.CTkLabel(placa_top, text="MERCOSUL", text_color="#FFFFFF", font=("Arial", 8, "bold"), height=15).pack()
        
        self.ent_placa = ctk.CTkEntry(f_placa_box, font=theme.font_title(24), fg_color="transparent", border_width=0, 
                                      text_color="#000000", justify="center")
        self.ent_placa.pack(fill="both", expand=True, pady=(2, 0))
        self.ent_placa.bind("<Return>", self.search_vehicle_by_plate)
        
        f_cliente_info = ctk.CTkFrame(f_top_left, fg_color="transparent")
        f_cliente_info.pack(side="left", fill="both", expand=True)
        
        self.lbl_customer_info = ctk.CTkLabel(f_cliente_info, text="Cliente: --", font=theme.font_bold(16), text_color=theme.TEXT, anchor="w")
        self.lbl_customer_info.pack(fill="x")
        
        self.lbl_vehicle_info = ctk.CTkLabel(f_cliente_info, text="Veículo: --", font=theme.font_body(14), text_color=theme.TEXT_MUTED, anchor="w")
        self.lbl_vehicle_info.pack(fill="x", pady=(2, 0))
        
        # Botões de edição
        f_edit_btns = ctk.CTkFrame(f_cliente_info, fg_color="transparent")
        f_edit_btns.pack(fill="x", pady=(8, 0))
        
        self.btn_edit_vehicle = ctk.CTkButton(f_edit_btns, text="Editar Veículo", command=self.edit_vehicle, state="disabled", height=32, **theme.btn_secondary())
        self.btn_edit_vehicle.pack(side="left", padx=(0, 5))
        
        self.btn_checklist = ctk.CTkButton(f_edit_btns, text="📋 Checklist", command=self.open_checklist, state="disabled", height=32, **theme.btn_outline())
        self.btn_checklist.pack(side="left")
        
        # Relato e Agendamento em Grid
        f_mid_left = ctk.CTkFrame(self.col_left, fg_color="transparent")
        f_mid_left.pack(fill="x", pady=(10, 10))
        
        # Agendamento
        f_sched = ui.Card(f_mid_left)
        f_sched.pack(fill="x", pady=(0, 10))
        
        sched_top = ctk.CTkFrame(f_sched, fg_color="transparent")
        sched_top.pack(fill="x", padx=15, pady=(10, 5))
        
        ctk.CTkLabel(sched_top, text="📅 Agendamento", font=theme.font_bold(13), text_color=theme.TEXT).pack(side="left")
        
        sched_inputs = ctk.CTkFrame(f_sched, fg_color="transparent")
        sched_inputs.pack(fill="x", padx=15, pady=(0, 10))
        
        ctk.CTkLabel(sched_inputs, text="Data:", font=theme.font_body(12), text_color=theme.TEXT_MUTED).pack(side="left", padx=(0, 5))
        self.ent_schedule_date = ctk.CTkEntry(sched_inputs, placeholder_text="DD/MM/AAAA", width=110, **theme.entry_kwargs())
        self.ent_schedule_date.pack(side="left")
        
        ctk.CTkLabel(sched_inputs, text="Hora:", font=theme.font_body(12), text_color=theme.TEXT_MUTED).pack(side="left", padx=(15, 5))
        self.ent_schedule_time = ctk.CTkEntry(sched_inputs, placeholder_text="HH:MM", width=70, **theme.entry_kwargs())
        self.ent_schedule_time.pack(side="left")
        
        ctk.CTkLabel(sched_inputs, text="OBD2:", font=theme.font_body(12), text_color=theme.TEXT_MUTED).pack(side="left", padx=(15, 5))
        self.ent_obd2 = ctk.CTkEntry(sched_inputs, placeholder_text="Cód. Falha", width=90, **theme.entry_kwargs())
        self.ent_obd2.pack(side="left")
        
        # Relato
        ctk.CTkLabel(f_mid_left, text="📝 Relato do Cliente / Serviço:", font=theme.font_bold(13), text_color=theme.TEXT).pack(anchor="w")
        self.txt_desc = ctk.CTkTextbox(f_mid_left, height=60, font=theme.font_body(14), fg_color=theme.INPUT_BG, border_color=theme.SECONDARY, border_width=1)
        self.txt_desc.pack(fill="x", pady=(5, 0))
        
        # Inserir Itens
        f_add = ctk.CTkFrame(self.col_left, fg_color=theme.CARD_ALT, corner_radius=theme.RADIUS)
        f_add.pack(fill="x", pady=(0, 10), ipady=5)
        
        f_add_top = ctk.CTkFrame(f_add, fg_color="transparent")
        f_add_top.pack(fill="x", padx=15, pady=(10, 5))
        
        self.ent_code = ctk.CTkEntry(f_add_top, placeholder_text="Busque SKU ou Nome", width=220, **theme.entry_kwargs())
        self.ent_code.pack(side="left", padx=(0, 5))
        self.ent_code.bind("<Return>", lambda e: self.add_item())
        
        self.ent_qtd = ctk.CTkEntry(f_add_top, width=50, justify="center", **theme.entry_kwargs())
        self.ent_qtd.insert(0, "1")
        self.ent_qtd.pack(side="left", padx=(0, 5))
        self.ent_qtd.bind("<Return>", lambda e: self.add_item())
        
        btn_add = ctk.CTkButton(f_add_top, text="Inserir", command=self.add_item, height=35, width=80, **theme.btn_primary())
        btn_add.pack(side="left", padx=(0, 15))
        
        btn_catalogo = ctk.CTkButton(f_add_top, text="📖 Catálogo", height=35, width=100, command=self.open_catalogo, **theme.btn_secondary())
        btn_catalogo.pack(side="right")
        
        f_add_bot = ctk.CTkFrame(f_add, fg_color="transparent")
        f_add_bot.pack(fill="x", padx=15, pady=(0, 10))
        
        ctk.CTkLabel(f_add_bot, text="Técnico:", font=theme.font_body(12), text_color=theme.TEXT_MUTED).pack(side="left", padx=(0, 5))
        technician_names = [tech['username'] for tech in self.technicians]
        self.cb_technician = ctk.CTkOptionMenu(f_add_bot, values=technician_names, width=140, height=32,
                                                fg_color=theme.INPUT_BG, button_color=theme.SECONDARY, button_hover_color=theme.PRIMARY)
        if technician_names: self.cb_technician.set(technician_names[0])
        self.cb_technician.pack(side="left")
        
        self.custom_commission = None
        self.btn_commission = ctk.CTkButton(f_add_bot, text="Comissão %", width=90, height=32, command=self.set_custom_commission, **theme.btn_ghost())
        self.btn_commission.pack(side="left", padx=(5, 0))
        
        # Tabela de itens
        columns = ("TIPO", "CÓDIGO", "NOME", "TÉCNICO", "QTD", "UNIT", "TOTAL")
        self.table = TableComponent(self.col_left, columns)
        self.table.column("TIPO", width=90)
        self.table.column("CÓDIGO", width=100)
        self.table.column("NOME", width=250, anchor="w")
        self.table.column("TÉCNICO", width=100, anchor="w")
        self.table.column("QTD", width=50)
        self.table.column("UNIT", width=80)
        self.table.column("TOTAL", width=80)

        self.table.tag_configure("peca", foreground=theme.INFO)
        self.table.tag_configure("servico", foreground="#a855f7")

        self.table.pack(fill="both", expand=True)
        self.table.bind("<Delete>", self.remove_item)
        
        # === DIREITA (Resumo) ===
        ctk.CTkLabel(self.col_right, text="Resumo da O.S.", font=theme.font_bold(16), text_color=theme.TEXT).pack(anchor="w", padx=20, pady=(20, 15))
        
        f_right_scroll = ctk.CTkScrollableFrame(self.col_right, fg_color="transparent")
        f_right_scroll.pack(fill="both", expand=True, padx=10)
        
        # KM e Status
        ctk.CTkLabel(f_right_scroll, text="KM Atual:", font=theme.font_body(12), text_color=theme.TEXT_MUTED).pack(anchor="w", padx=10)
        self.ent_km = ctk.CTkEntry(f_right_scroll, **theme.entry_kwargs())
        self.ent_km.pack(fill="x", padx=10, pady=(0, 15))
        
        ctk.CTkLabel(f_right_scroll, text="Status:", font=theme.font_body(12), text_color=theme.TEXT_MUTED).pack(anchor="w", padx=10)
        self.cb_status = ctk.CTkOptionMenu(f_right_scroll, values=["Aberta", "Em Andamento", "Aguardando Peça", "Concluída", "Faturada", "Cancelada"],
                                            height=35, fg_color=theme.INPUT_BG, button_color=theme.SECONDARY, button_hover_color=theme.PRIMARY)
        self.cb_status.pack(fill="x", padx=10, pady=(0, 20))
        
        # Totais
        f_totais = ctk.CTkFrame(f_right_scroll, fg_color=theme.CARD_ALT, corner_radius=theme.RADIUS)
        f_totais.pack(fill="x", padx=10, pady=(0, 20), ipady=10)
        
        self.lbl_tot_pecas = ctk.CTkLabel(f_totais, text="Peças: R$ 0,00", font=theme.font_body(13), text_color=theme.TEXT_MUTED)
        self.lbl_tot_pecas.pack(anchor="e", padx=15, pady=(5, 0))
        
        self.lbl_tot_serv = ctk.CTkLabel(f_totais, text="Mão de Obra: R$ 0,00", font=theme.font_body(13), text_color=theme.TEXT_MUTED)
        self.lbl_tot_serv.pack(anchor="e", padx=15)
        
        self.lbl_tot_geral = ctk.CTkLabel(f_totais, text="TOTAL: R$ 0,00", font=theme.font_title(20), text_color=theme.PRIMARY)
        self.lbl_tot_geral.pack(anchor="e", padx=15, pady=(10, 5))
        
        # Forma Pagamento
        ctk.CTkLabel(f_right_scroll, text="Forma de Pagto:", font=theme.font_body(12), text_color=theme.TEXT_MUTED).pack(anchor="w", padx=10)
        self.cb_pay_method = ctk.CTkOptionMenu(f_right_scroll, values=["DINHEIRO", "PIX", "CREDITO", "DEBITO", "A PRAZO"],
                                            height=35, fg_color=theme.INPUT_BG, button_color=theme.SECONDARY, button_hover_color=theme.PRIMARY)
        self.cb_pay_method.pack(fill="x", padx=10, pady=(0, 20))
        
        # Botões de Ação
        btn_save = ctk.CTkButton(f_right_scroll, text="Salvar O.S.", height=40, command=self.save, **theme.btn_primary())
        btn_save.pack(fill="x", padx=10, pady=(0, 10))
        
        btn_actions = ctk.CTkButton(f_right_scroll, text="Ações Avançadas", height=40, command=self.open_post_action, **theme.btn_secondary())
        btn_actions.pack(fill="x", padx=10, pady=(0, 10))
        
        btn_faturar = ctk.CTkButton(f_right_scroll, text="Faturar O.S.", height=40, command=self.faturar, **theme.btn_success())
        btn_faturar.pack(fill="x", padx=10, pady=(0, 10))

        
        ctk.CTkLabel(f_right_scroll, text="Status:", font=theme.font_body(12), text_color=theme.TEXT_MUTED).pack(anchor="w", padx=10)
        self.cb_status = ctk.CTkOptionMenu(f_right_scroll, values=["Aberta", "Em Andamento", "Aguardando Peça", "Concluída", "Faturada", "Cancelada"],
                                            height=35, fg_color=theme.INPUT_BG, button_color=theme.SECONDARY, button_hover_color=theme.PRIMARY)
        self.cb_status.pack(fill="x", padx=10, pady=(0, 20))
        
        # Totais
        f_totais = ctk.CTkFrame(f_right_scroll, fg_color=theme.CARD_ALT, corner_radius=theme.RADIUS)
        f_totais.pack(fill="x", padx=10, pady=(0, 20), ipady=10)
        
        self.lbl_tot_pecas = ctk.CTkLabel(f_totais, text="Peças: R$ 0,00", font=theme.font_body(13), text_color=theme.TEXT_MUTED)
        self.lbl_tot_pecas.pack(anchor="e", padx=15, pady=(5, 0))
        
        self.lbl_tot_serv = ctk.CTkLabel(f_totais, text="Mão de Obra: R$ 0,00", font=theme.font_body(13), text_color=theme.TEXT_MUTED)
        self.lbl_tot_serv.pack(anchor="e", padx=15)
        
        self.lbl_tot_geral = ctk.CTkLabel(f_totais, text="TOTAL: R$ 0,00", font=theme.font_title(20), text_color=theme.PRIMARY)
        self.lbl_tot_geral.pack(anchor="e", padx=15, pady=(10, 5))
        
        # Forma Pagamento
        ctk.CTkLabel(f_right_scroll, text="Forma de Pagto:", font=theme.font_body(12), text_color=theme.TEXT_MUTED).pack(anchor="w", padx=10)
        self.cb_pay_method = ctk.CTkOptionMenu(f_right_scroll, values=["DINHEIRO", "PIX", "CREDITO", "DEBITO", "A PRAZO"],
                                            height=35, fg_color=theme.INPUT_BG, button_color=theme.SECONDARY, button_hover_color=theme.PRIMARY)
        self.cb_pay_method.pack(fill="x", padx=10, pady=(0, 20))
        
        # Botões de Ação
        btn_save = ctk.CTkButton(f_right_scroll, text="Salvar O.S.", height=40, command=self.save, **theme.btn_primary())
        btn_save.pack(fill="x", padx=10, pady=(0, 10))
        
        btn_actions = ctk.CTkButton(f_right_scroll, text="Ações Avançadas", height=40, command=self.open_post_action, **theme.btn_secondary())
        btn_actions.pack(fill="x", padx=10, pady=(0, 10))
        
        btn_faturar = ctk.CTkButton(f_right_scroll, text="Faturar O.S.", height=40, command=self.faturar, **theme.btn_success())
        btn_faturar.pack(fill="x", padx=10, pady=(0, 10))

        if not self.os_id:
            self.refresh_items()
            return
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("SELECT * FROM service_orders WHERE id = ?", (self.os_id,))
        os_data = dict(cur.fetchone())
        if os_data:
            self.cb_status.set(os_data['status'])
            self.txt_desc.insert("1.0", os_data['descricao_problema'] or "")
            self.ent_obd2.insert(0, os_data.get('codigo_falha_obd2') or "")
            self.customer_id = os_data.get('customer_id')
            self.vehicle_id = os_data.get('vehicle_id')

            if self.vehicle_id:
                vehicle = vehicle_service.get_vehicle_by_id(self.vehicle_id, conn=conn)
                if vehicle:
                    self.ent_placa.insert(0, vehicle.plate)
                    self.ent_km.insert(0, str(vehicle.current_km or ''))
                    self.update_vehicle_and_customer_info(vehicle, conn=conn)

            if os_data.get('scheduled_start_time'):
                from datetime import datetime
                dt = datetime.strptime(os_data['scheduled_start_time'], '%Y-%m-%d %H:%M:%S')
                self.ent_schedule_date.insert(0, dt.strftime('%d/%m/%Y'))
                self.ent_schedule_time.insert(0, dt.strftime('%H:%M'))

        cur.execute("""
            SELECT i.*, p.nome, p.sku, p.codigo_barras, u.username as technician_name
            FROM service_order_items i 
            JOIN products p ON i.product_id = p.id 
            LEFT JOIN users u ON i.technician_id = u.id
            WHERE i.service_order_id = ?
        """, (self.os_id,))

        for row in cur.fetchall():
            self.items.append({
                'product_id': row['product_id'],
                'tipo': row['tipo'],
                'nome': row['nome'],
                'codigo': row['sku'] or row['codigo_barras'],
                'quantidade': row['quantidade'],
                'preco_unitario': row['preco_unitario'],
                'desconto_item': row['desconto_item'],
                'technician_id': row['technician_id'],
                'technician_name': row['technician_name']
            })
        conn.close()
        self.refresh_items()

    def search_vehicle_by_plate(self, event=None):
        plate = self.ent_placa.get().strip().upper()
        if not plate: return

        vehicle = vehicle_service.get_vehicle_by_plate(plate)
        if vehicle:
            self.update_vehicle_and_customer_info(vehicle)
        else:
            if messagebox.askyesno("Veículo não encontrado", f"A placa '{plate}' não está registada.\nDeseja adicionar um novo veículo?"):
                self.edit_vehicle(plate_suggestion=plate)

    def update_vehicle_and_customer_info(self, vehicle, conn=None):
        self.vehicle_id = vehicle.id
        self.customer_id = vehicle.customer_id
        self.lbl_vehicle_info.configure(text=f"Veículo: {vehicle.brand or ''} {vehicle.model or ''} ({vehicle.year or ''})")
        self.ent_km.delete(0, 'end')
        self.ent_km.insert(0, str(vehicle.current_km or ''))

        customer = customer_service.get_customer_by_id(self.customer_id, conn=conn)
        if customer:
            self.lbl_customer_info.configure(text=f"Cliente: {customer.nome_razao_social}")
        else:
            self.lbl_customer_info.configure(text="Cliente não encontrado!", text_color=theme.DANGER)
        self.btn_edit_vehicle.configure(state="normal")
        self.btn_checklist.configure(state="normal")
        self.check_warranties()

    def check_warranties(self):
        self.f_warranty_warning.pack_forget()
        if not self.vehicle_id: return
        from erp_backend.services.history_service import get_active_warranties_for_vehicle
        warranties = get_active_warranties_for_vehicle(self.vehicle_id)
        if warranties:
            items_str = ", ".join([f"{w['nome']} (até {w['validade'][-2:]}/{w['validade'][5:7]}/{w['validade'][:4]})" for w in warranties])
            self.lbl_warranty.configure(text=f"⚠️ ATENÇÃO: Este veículo possui garantia ativa para: {items_str}")
            self.f_warranty_warning.pack(fill="x", pady=(0, 10), before=self.frame.winfo_children()[1])

    def open_checklist(self):
        if not self.os_id:
            ui_effects.show_toast(self, "Salve a OS primeiro (clique em SALVAR) antes de preencher o checklist.", "warning")
            return
        from erp_frontend.modals.checklist_modal import ChecklistModal
        ChecklistModal(self, self.os_id)
        
    def open_catalogo(self):
        from erp_frontend.modals.catalogo_tecnico_modal import CatalogoTecnicoModal
        CatalogoTecnicoModal(self, self.master, os_modal=self)

    def edit_vehicle(self, plate_suggestion=None):
        if not self.customer_id:
            customer_id = CustomerSearchModal(self).get_input()
            if not customer_id:
                ui_effects.show_toast(self, "Selecione um cliente para adicionar ou editar um veículo.", "warning")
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

    def get_customer_id(self):
        dialog = CustomerSearchModal(self)
        return dialog.get_input()

    def toggle_installments_entry(self, selected_payment: str):
        if selected_payment == "CREDIARIO":
            self.f_installments.pack(side="left", padx=5)
        else:
            self.f_installments.pack_forget()

    def set_custom_commission(self):
        dialog = ctk.CTkInputDialog(text="Digite a % de comissão para este serviço (Ex: 50 para 50%):", title="Comissão do Técnico")
        val = dialog.get_input()
        if not val:
            self.custom_commission = None
            self.btn_commission.configure(text="% COMISSÃO NORMAL")
            return
        
        try:
            val_float = float(val.replace(",", ".").replace("%", ""))
            self.custom_commission = val_float / 100.0
            self.btn_commission.configure(text=f"% COMISSÃO: {val_float}%")
        except ValueError:
            from erp_frontend.components import ui_effects
            ui_effects.show_toast(self, "Valor inválido para comissão.", "error")
            self.custom_commission = None
            self.btn_commission.configure(text="% COMISSÃO NORMAL")

    def add_item(self):
        code = self.ent_code.get().strip()
        try:
            qtd = float(self.ent_qtd.get().replace(",", "."))
        except ValueError:
            qtd = 1.0

        technician_name = self.cb_technician.get()
        technician_id = None
        if technician_name:
            tech_data = next((t for t in self.technicians if t['username'] == technician_name), None)
            if tech_data:
                technician_id = tech_data['id']

        if not code:
            return

        conn = get_connection()
        cur = conn.cursor()
        cur.execute("SELECT id, nome, sku, codigo_barras, preco_venda, is_servico FROM products WHERE sku = ? OR codigo_barras = ?", (code, code))
        row = cur.fetchone()
        conn.close()

        if not row:
            ui_effects.show_toast(self, f"Peça/Serviço '{code}' não localizado.", "warning")
            return

        self.items.append({
            'product_id': row['id'],
            'tipo': 'servico' if row['is_servico'] else 'peca',
            'nome': row['nome'],
            'codigo': row['sku'] or row['codigo_barras'],
            'quantidade': qtd,
            'preco_unitario': row['preco_venda'] or 0.0,
            'desconto_item': 0.0,
            'technician_id': technician_id,
            'technician_name': technician_name,
            'commission_rate': self.custom_commission
        })

        self.ent_code.delete(0, 'end')
        self.ent_qtd.delete(0, 'end')
        self.ent_qtd.insert(0, "1")
        self.refresh_items()
        self.ent_code.focus_set()
        
    def add_item_by_id(self, product_id, qtd=1.0):
        technician_name = self.cb_technician.get()
        technician_id = None
        if technician_name:
            tech_data = next((t for t in self.technicians if t['username'] == technician_name), None)
            if tech_data:
                technician_id = tech_data['id']

        conn = get_connection()
        cur = conn.cursor()
        cur.execute("SELECT id, nome, sku, codigo_barras, preco_venda, is_servico FROM products WHERE id = ?", (product_id,))
        row = cur.fetchone()
        conn.close()

        if not row:
            from erp_frontend.components import ui_effects
            ui_effects.show_toast(self, f"Peça/Serviço ID '{product_id}' não localizado.", "warning")
            return

        self.items.append({
            'product_id': row['id'],
            'tipo': 'servico' if row['is_servico'] else 'peca',
            'nome': row['nome'],
            'codigo': row['sku'] or row['codigo_barras'] or str(row['id']),
            'quantidade': qtd,
            'preco_unitario': row['preco_venda'] or 0.0,
            'desconto_item': 0.0,
            'technician_id': technician_id,
            'technician_name': technician_name,
            'commission_rate': self.custom_commission
        })
        self.refresh_items()

    def remove_item(self, event=None):
        selected = self.table.selection()
        if not selected: return
        idx = int(selected[0])
        if 0 <= idx < len(self.items):
            del self.items[idx]
            self.refresh_items()

    def refresh_items(self):
        for item in self.table.get_children():
            self.table.delete(item)

        t_pecas = 0.0
        t_servicos = 0.0

        for idx, item in enumerate(self.items):
            subtotal = (item['quantidade'] * item['preco_unitario']) - item.get('desconto_item', 0.0)
            if item['tipo'] == 'peca':
                t_pecas += subtotal
                tipo_str, tag = "PEÇA", "peca"
            else:
                t_servicos += subtotal
                tipo_str, tag = "MÃO DE OBRA", "servico"

            self.table.insert("", "end", iid=str(idx), values=(
                tipo_str, item['codigo'], item['nome'], item.get('technician_name', '--'),
                f"{item['quantidade']:.2f}", f"R$ {item['preco_unitario']:.2f}", f"R$ {subtotal:.2f}"
            ), tags=(tag,))

        self.lbl_tot_pecas.configure(text=f"Peças: R$ {t_pecas:.2f}")
        self.lbl_tot_serv.configure(text=f"Mão de Obra: R$ {t_servicos:.2f}")
        self.lbl_tot_geral.configure(text=f"TOTAL GERAL: R$ {(t_pecas + t_servicos):.2f}")

    def save(self) -> bool:
        status = self.cb_status.get()
        desc = self.txt_desc.get("1.0", "end-1c").strip()
        current_km = self.ent_km.get().strip()
        schedule_datetime_str = None

        obd2 = self.ent_obd2.get().strip()

        if not self.vehicle_id or not self.customer_id:
            ui_effects.show_toast(self, "Associe um veículo e cliente à OS.", "error")
            return False

        t_pecas = sum((i['quantidade'] * i['preco_unitario']) - i.get('desconto_item', 0.0) for i in self.items if i['tipo'] == 'peca')
        t_servicos = sum((i['quantidade'] * i['preco_unitario']) - i.get('desconto_item', 0.0) for i in self.items if i['tipo'] == 'servico')
        t_geral = t_pecas + t_servicos

        schedule_date = self.ent_schedule_date.get().strip()
        schedule_time = self.ent_schedule_time.get().strip()
        if schedule_date and schedule_time:
            try:
                from datetime import datetime
                dt_obj = datetime.strptime(f"{schedule_date} {schedule_time}", '%d/%m/%Y %H:%M')
                schedule_datetime_str = dt_obj.strftime('%Y-%m-%d %H:%M:%S')
            except ValueError:
                ui_effects.show_toast(self, "Data/hora inválida. Use DD/MM/AAAA e HH:MM.", "error")
                return False

        conn = get_connection()
        cur = conn.cursor()
        try:
            if self.os_id:
                if current_km.isdigit():
                    cur.execute("UPDATE vehicles SET current_km = ? WHERE id = ?", (int(current_km), self.vehicle_id))

                cur.execute("UPDATE service_orders SET customer_id=?, vehicle_id=?, descricao_problema=?, codigo_falha_obd2=?, status=?, total_pecas=?, total_servicos=?, total_geral=?, scheduled_start_time=? WHERE id=?",
                            (self.customer_id, self.vehicle_id, desc, obd2, status, t_pecas, t_servicos, t_geral, schedule_datetime_str, self.os_id))
                cur.execute("DELETE FROM service_order_items WHERE service_order_id=?", (self.os_id,))
            else:
                cur.execute("INSERT INTO service_orders (customer_id, vehicle_id, descricao_problema, codigo_falha_obd2, status, total_pecas, total_servicos, total_geral, scheduled_start_time) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                            (self.customer_id, self.vehicle_id, desc, obd2, status, t_pecas, t_servicos, t_geral, schedule_datetime_str))
                self.os_id = cur.lastrowid

            for item in self.items:
                cur.execute("INSERT INTO service_order_items (service_order_id, product_id, tipo, quantidade, preco_unitario, desconto_item, technician_id) VALUES (?, ?, ?, ?, ?, ?, ?)",
                            (self.os_id, item['product_id'], item['tipo'], item['quantidade'], item['preco_unitario'], item.get('desconto_item', 0.0), item.get('technician_id')))
            conn.commit()
            if self.on_save: self.on_save()
            ui_effects.show_toast(self.master, "OS salva com sucesso!", "success")
            return True
        except Exception as e:
            conn.rollback()
            ui_effects.show_toast(self, f"Erro ao salvar: {str(e)}", "error")
            return False
        finally:
            conn.close()

    def open_post_action(self):
        if not self.save(): return

        vehicle = vehicle_service.get_vehicle_by_id(self.vehicle_id)
        placa = vehicle.plate if vehicle else "N/A"
        veiculo_str = f"{vehicle.brand} {vehicle.model}" if vehicle else "N/A"

        os_data = {
            'id': self.os_id,
            'placa': placa,
            'veiculo': veiculo_str,
            'status': self.cb_status.get(),
            'descricao_problema': self.txt_desc.get("1.0", "end-1c").strip(),
            'total_pecas': sum((i['quantidade'] * i['preco_unitario']) - i.get('desconto_item', 0.0) for i in self.items if i['tipo'] == 'peca'),
            'total_servicos': sum((i['quantidade'] * i['preco_unitario']) - i.get('desconto_item', 0.0) for i in self.items if i['tipo'] == 'servico')
        }
        os_data['total_geral'] = os_data['total_pecas'] + os_data['total_servicos']
        from erp_frontend.os_post_action_modal import OSPostActionModal
        OSPostActionModal(self.winfo_toplevel(), os_data, self.items)

    def faturar(self):
        if self.cb_status.get() == "Faturada":
            ui_effects.show_toast(self, "Esta OS já foi faturada.", "warning")
            return

        if not self.items:
            ui_effects.show_toast(self, "A OS não possui itens para faturar.", "warning")
            return

        if not self.save(): return
        
        # 1. Calcula o total somando peças e serviços
        t_pecas = sum((i['quantidade'] * i['preco_unitario']) - i.get('desconto_item', 0.0) for i in self.items if i['tipo'] == 'peca')
        t_servicos = sum((i['quantidade'] * i['preco_unitario']) - i.get('desconto_item', 0.0) for i in self.items if i['tipo'] == 'servico')
        t_geral = t_pecas + t_servicos
        
        from erp_backend.utils.db import transaction
        from erp_backend.services.sales_service import create_sale, add_sale_item
        
        try:
            with transaction() as conn:
                payment_method = self.cb_pagamento.get()
                installments = 1

                if payment_method == 'CREDIARIO':
                    try:
                        installments = int(self.ent_installments.get())
                        if installments <= 0: raise ValueError()
                    except ValueError:
                        ui_effects.show_toast(self, "Número de parcelas inválido.", "error")
                        return

                sale_id = create_sale(self.customer_id, t_geral, 0.0, payment_method, installments, conn=conn)
                
                # Insere os itens da OS na Venda (o que vai acionar a nossa verificação de stock)
                for item in self.items:
                    add_sale_item(sale_id, item['product_id'], item['quantidade'], item['preco_unitario'], item.get('desconto_item', 0.0), conn=conn)
                
                # Atualiza o status da OS na mesma transação
                conn.execute("UPDATE service_orders SET status='Faturada', data_fechamento=CURRENT_TIMESTAMP WHERE id=?", (self.os_id,))
                
                # NOVO: Automação de Comissionamento de Mecânicos
                from datetime import datetime
                for item in self.items:
                    if item['tipo'] == 'servico' and item.get('technician_id'):
                        tech_id = item['technician_id']
                        subtotal = (item['quantidade'] * item['preco_unitario']) - item.get('desconto_item', 0.0)
                        if subtotal > 0:
                            # Busca a taxa de comissão do mecânico
                            cur = conn.cursor()
                            cur.execute("SELECT commission_rate, username FROM users WHERE id = ?", (tech_id,))
                            user_data = cur.fetchone()
                            if user_data:
                                commission_rate = item.get('commission_rate') if item.get('commission_rate') is not None else (user_data['commission_rate'] or 0.4)
                                commission_amount = subtotal * commission_rate
                                # Lança no contas a pagar
                                cur.execute("""
                                    INSERT INTO accounts_payable (purchase_id, supplier_id, installment_number, amount, due_date, status)
                                    VALUES (?, ?, ?, ?, ?, 'pending')
                                """, (
                                    None, # NULL para purchase
                                    None,
                                    f"COMISSAO-OS-{self.os_id}-{tech_id}",
                                    commission_amount,
                                    datetime.now().strftime('%Y-%m-%d') # Vence hoje (ou próxima sexta, etc)
                                ))

                vehicle = vehicle_service.get_vehicle_by_id(self.vehicle_id, conn=conn)
                
            self.cb_status.set("Faturada")
            os_data_final = {
                'id': self.os_id,
                'placa': vehicle.plate if vehicle else "N/A",
                'veiculo': f"{vehicle.brand} {vehicle.model}" if vehicle else "N/A",
                'status': "Faturada",
                'descricao_problema': self.txt_desc.get("1.0", "end-1c").strip(),
                'total_pecas': t_pecas,
                'total_servicos': t_servicos,
                'total_geral': t_geral
            }

            from erp_frontend.os_post_action_modal import OSPostActionModal
            OSPostActionModal(self.winfo_toplevel(), os_data_final, self.items)
            self._close()
            
        except ValueError as ve:
            ui_effects.show_toast(self, str(ve), "warning")
        except Exception as e:
            ui_effects.show_toast(self, f"Falha ao faturar. Detalhes: {e}", "error")

class OSView(ctk.CTkFrame):
    def __init__(self, master, app_window, **kwargs):
        super().__init__(master, fg_color=theme.BG, **kwargs)
        self.app_window = app_window
        self.setup_ui()
        self.load_data()

    def _status_badge_kind(self, status):
        status_map = {
            "Aberta": "info",
            "Em Andamento": "warning",
            "Aguardando Peça": "pending",
            "Concluída": "success",
            "Faturada": "success",
            "Cancelada": "danger"
        }
        return status_map.get(status, "pending")

    def setup_ui(self):
        from erp_frontend.components import ui
        from erp_frontend.components.data_list import DataList
        
        self.header = ui.PageHeader(self, title="Ordens de Serviço", subtitle="Gerencie as O.S. da oficina")
        self.header.pack(fill="x", padx=20, pady=(20, 10))

        btn_new = ctk.CTkButton(self.header.actions_frame, text="Nova O.S.", command=self.new_os, **theme.btn_primary())
        btn_new.pack(side="left", padx=5)

        self.card = ui.Card(self)
        self.card.pack(fill="both", expand=True, padx=20, pady=10)
        
        search_frame = ctk.CTkFrame(self.card, fg_color="transparent")
        search_frame.pack(fill="x", padx=15, pady=15)
        
        self.search_entry = ui.SearchEntry(search_frame, on_search=lambda v: self.load_data(), placeholder_text="Buscar placa, veículo ou cliente...")
        self.search_entry.pack(side="left", fill="x", expand=True)
        
        self.empty_state = ui.EmptyState(self.card, icon="wrench", title="Nenhuma ordem de serviço encontrada")

        columns = [
            {"title": "OS #", "field": "os_num", "width": 80},
            {"title": "PLACA", "field": "plate", "width": 100},
            {"title": "VEÍCULO", "field": "vehicle", "width": 250},
            {"title": "CLIENTE", "field": "customer", "width": 250},
            {"title": "DATA", "field": "date", "width": 150},
            {"title": "TOTAL", "field": "total", "width": 120},
            {"title": "STATUS", "field": "status", "width": 150, "is_badge": True, "badge_kind_func": self._status_badge_kind}
        ]
        
        self.data_list = DataList(
            self.card, 
            columns=columns, 
            on_item_click=None, 
            on_item_double_click=self.edit_selected_from_data,
            on_item_right_click=self._show_context_menu_from_data
        )
        self.data_list.pack(fill="both", expand=True, padx=15, pady=(0, 15))

        self._create_context_menu()

        footer = ctk.CTkFrame(self, height=30, fg_color="transparent")
        footer.pack(side="bottom", fill="x", padx=20, pady=(0, 10))
        ctk.CTkLabel(footer, text="F2 Editar | F5 Atualizar | Del Excluir", font=theme.font_body(12), text_color=theme.TEXT_MUTED).pack(pady=5)

    def load_data(self):
        search_term = self.search_entry.get().strip()

        conn = get_connection()
        cur = conn.cursor()

        sql = """
            SELECT so.*, v.plate, v.brand, v.model, c.nome_razao_social
            FROM service_orders so
            LEFT JOIN vehicles v ON so.vehicle_id = v.id
            LEFT JOIN customers c ON so.customer_id = c.id
        """
        params = ()
        if search_term:
            sql += " WHERE v.plate LIKE ? OR v.model LIKE ? OR c.nome_razao_social LIKE ?"
            params = (f"%{search_term}%", f"%{search_term}%", f"%{search_term}%")
        sql += " ORDER BY id DESC LIMIT 100"

        cur.execute(sql, params)
        rows = cur.fetchall()
        
        if not rows:
            self.data_list.pack_forget()
            self.empty_state.pack(fill="both", expand=True, pady=40)
            conn.close()
            return
            
        self.empty_state.pack_forget()
        self.data_list.pack(fill="both", expand=True, padx=15, pady=(0, 15))
            
        data = []
        for row in rows:
            data.append({
                "id": row['id'],
                "os_num": f"{row['id']:05d}",
                "plate": row['plate'] or "--",
                "vehicle": f"{row['brand'] or ''} {row['model'] or ''}".strip(),
                "customer": row['nome_razao_social'] or "--",
                "date": row['data_abertura'][:16] if row['data_abertura'] else "--",
                "total": f"R$ {row['total_geral']:.2f}",
                "status": row['status']
            })
            
        self.data_list.set_data(data)
        conn.close()

    def _create_context_menu(self):
        self.context_menu = Menu(self, tearoff=0, font=theme.font_body(12),
                                  bg=theme.CARD, fg=theme.TEXT, activebackground=theme.PRIMARY,
                                  activeforeground=theme.PRIMARY_FOREGROUND)
        self.context_menu.add_command(label="Nova Ordem de Serviço", command=self.new_os)
        self.context_menu.add_command(label="Editar O.S. Selecionada", command=lambda: None)
        self.context_menu.add_separator()
        self.context_menu.add_command(label="Atualizar Lista", command=self.load_data)

    def _show_context_menu_from_data(self, event, data):
        self.context_menu.entryconfigure("Editar O.S. Selecionada", command=lambda: self.edit_selected_from_data(data))
        self.context_menu.post(event.x_root, event.y_root)

    def new_os(self):
        OSModal(self, on_save=self.load_data)

    def edit_selected_from_data(self, data):
        os_id = int(data['id'])
        OSModal(self, os_id=os_id, on_save=self.load_data)
        
    def edit_selected(self):
        # Legacy support for keyboard shortcuts if they trigger this
        pass

