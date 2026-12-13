import customtkinter as ctk
from tkinter import messagebox, simpledialog, ttk, Menu
from erp_frontend.components.table import TableComponent
from erp_backend.utils.db import get_connection
from erp_backend.services.sales_service import create_sale, add_sale_item
from erp_backend.services import vehicle_service, customer_service, user_service, os_service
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
        self._read_only = False
        self.technicians = user_service.get_technicians()

        self.setup_ui()
        self.load_data()
        self.bind("<Escape>", lambda e: self._close())
        self.protocol("WM_DELETE_WINDOW", self._close)
        self._show_window()
        
    def _show_window(self):
        ui_effects.show_modal(self, *theme.get_responsive_modal_size(self, "XL"))

    def _close(self):
        ui_effects.fade_out_and_destroy(self)

    def setup_ui(self):
        from erp_frontend.components import ui

        self.frame = ctk.CTkFrame(self, fg_color=theme.BG, corner_radius=0)
        self.frame.pack(fill="both", expand=True, padx=theme.SP_5, pady=theme.SP_5)

        # Warranty Warning (Discreta no topo, acima das duas colunas)
        self.f_warranty_warning = ctk.CTkFrame(
            self.frame,
            fg_color=theme.BADGE_WARNING_BG,
            border_color=theme.PRIMARY,
            border_width=1,
            corner_radius=theme.RADIUS,
            height=34,
        )
        self.lbl_warranty = ctk.CTkLabel(
            self.f_warranty_warning,
            text="ℹ️ Veículo possui itens em garantia ativa.",
            font=theme.font_bold(12),
            text_color=theme.PRIMARY,
        )
        self.lbl_warranty.pack(padx=theme.SP_3, pady=6)

        # Banner de OS Faturada (somente leitura)
        self.f_readonly_banner = ctk.CTkFrame(
            self.frame,
            fg_color=theme.CARD_ALT,
            border_color=theme.BORDER_SUBTLE,
            border_width=1,
            corner_radius=theme.RADIUS,
            height=34,
        )
        self.lbl_readonly = ctk.CTkLabel(
            self.f_readonly_banner,
            text="🔒 OS faturada — somente leitura",
            font=theme.font_bold(12),
            text_color=theme.TEXT_MUTED,
        )
        self.lbl_readonly.pack(padx=theme.SP_3, pady=6)

        # Container principal de 2 colunas
        self.body_frame = ctk.CTkFrame(self.frame, fg_color="transparent", corner_radius=0)
        self.body_frame.pack(fill="both", expand=True)

        self.col_left = ctk.CTkFrame(self.body_frame, fg_color="transparent", corner_radius=0)
        self.col_left.pack(side="left", fill="both", expand=True, padx=(0, theme.SP_4))

        self.col_right = ui.Card(self.body_frame, width=310)
        self.col_right.pack_propagate(False)
        self.col_right.pack(side="right", fill="y")

        # === ESQUERDA ===

        # Bloco Superior Esquerdo: Placa Mercosul + Cliente/Veículo + Ações compactas
        f_top_left = ctk.CTkFrame(self.col_left, fg_color="transparent", corner_radius=0)
        f_top_left.pack(fill="x", pady=(0, theme.SP_3))

        # Placa (Mercosul style)
        f_placa_box = ctk.CTkFrame(
            f_top_left,
            fg_color="#FFFFFF",
            border_color="#000000",
            border_width=1,
            corner_radius=10,
            width=180,
            height=74,
        )
        f_placa_box.pack_propagate(False)
        f_placa_box.pack(side="left", padx=(0, theme.SP_4))

        placa_top = ctk.CTkFrame(f_placa_box, fg_color="#003399", height=18, corner_radius=4)
        placa_top.pack(fill="x", side="top", padx=1, pady=(1, 0))
        placa_top.pack_propagate(False)
        ctk.CTkLabel(
            placa_top,
            text="MERCOSUL",
            text_color="#FFFFFF",
            font=(theme.FONT_FAMILY, 8, "bold"),
        ).pack(expand=True)

        self.ent_placa = ctk.CTkEntry(
            f_placa_box,
            font=theme.font_title(22),
            fg_color="transparent",
            border_width=0,
            text_color="#000000",
            placeholder_text="AAA0A00",
            placeholder_text_color=theme.TEXT_MUTED,
            justify="center",
        )
        self.ent_placa.pack(fill="both", expand=True, padx=4, pady=(0, 2))
        self.ent_placa.bind("<Return>", self.search_vehicle_by_plate)

        f_cliente_info = ctk.CTkFrame(f_top_left, fg_color="transparent", corner_radius=0)
        f_cliente_info.pack(side="left", fill="both", expand=True)

        self.lbl_customer_info = ctk.CTkLabel(
            f_cliente_info,
            text="Cliente: --",
            font=theme.font_bold(16),
            text_color=theme.TEXT,
            anchor="w",
        )
        self.lbl_customer_info.pack(fill="x")

        self.lbl_vehicle_info = ctk.CTkLabel(
            f_cliente_info,
            text="Veículo: --",
            font=theme.font_body(13),
            text_color=theme.TEXT_MUTED,
            anchor="w",
        )
        self.lbl_vehicle_info.pack(fill="x", pady=(2, 0))

        # Ações secundárias compactas em pílula
        f_edit_btns = ctk.CTkFrame(f_cliente_info, fg_color="transparent", corner_radius=0)
        f_edit_btns.pack(fill="x", pady=(theme.SP_2, 0))

        self.btn_edit_vehicle = ctk.CTkButton(
            f_edit_btns,
            text="Editar Veículo",
            command=self.edit_vehicle,
            state="disabled",
            height=30,
            **theme.btn_secondary(font=theme.font_bold(12)),
        )
        self.btn_edit_vehicle.pack(side="left", padx=(0, theme.SP_2))

        self.btn_checklist = ctk.CTkButton(
            f_edit_btns,
            text="Checklist",
            command=self.open_checklist,
            state="disabled",
            height=30,
            **theme.btn_outline(font=theme.font_bold(12)),
        )
        self.btn_checklist.pack(side="left", padx=(0, theme.SP_2))

        self.custom_commission = None
        self.btn_commission = ctk.CTkButton(
            f_edit_btns,
            text="Comissão %",
            height=30,
            command=self.set_custom_commission,
            **theme.btn_outline(font=theme.font_bold(12)),
        )
        self.btn_commission.pack(side="left")

        # Relato do Cliente
        f_relato = ctk.CTkFrame(self.col_left, fg_color="transparent", corner_radius=0)
        f_relato.pack(fill="x", pady=(0, theme.SP_3))

        ctk.CTkLabel(
            f_relato,
            text="Relato do cliente / serviço",
            font=theme.font_body(12),
            text_color=theme.TEXT_MUTED,
        ).pack(anchor="w", pady=(0, theme.SP_1))

        self.txt_desc = ctk.CTkTextbox(
            f_relato,
            height=64,
            font=theme.font_body(13),
            fg_color=theme.CARD_ALT,
            border_color=theme.BORDER_SUBTLE,
            border_width=1,
            corner_radius=theme.RADIUS,
            text_color=theme.TEXT,
        )
        self.txt_desc.pack(fill="x")

        # Barra arredondada de inserção de itens
        f_add = ui.Card(self.col_left)
        f_add.pack(fill="x", pady=(0, theme.SP_3))

        f_add_row = ctk.CTkFrame(f_add, fg_color="transparent", corner_radius=0)
        f_add_row.pack(fill="x", padx=theme.SP_3, pady=theme.SP_3)

        self.ent_code = ctk.CTkEntry(
            f_add_row,
            placeholder_text="Busque SKU ou nome",
            **theme.entry_kwargs(fg_color=theme.CARD_ALT, border_color=theme.BORDER_SUBTLE),
        )
        self.ent_code.pack(side="left", fill="x", expand=True, padx=(0, theme.SP_2))
        self.ent_code.bind("<Return>", lambda e: self.add_item())

        self.ent_qtd = ctk.CTkEntry(
            f_add_row,
            width=54,
            justify="center",
            **theme.entry_kwargs(fg_color=theme.CARD_ALT, border_color=theme.BORDER_SUBTLE),
        )
        self.ent_qtd.insert(0, "1")
        self.ent_qtd.pack(side="left", padx=(0, theme.SP_2))
        self.ent_qtd.bind("<Return>", lambda e: self.add_item())

        technician_names = [tech['username'] for tech in self.technicians]
        self.cb_technician = ctk.CTkOptionMenu(
            f_add_row,
            values=technician_names if technician_names else ["--"],
            width=130,
            height=40,
            corner_radius=theme.RADIUS,
            fg_color=theme.CARD_ALT,
            button_color=theme.SECONDARY,
            button_hover_color=theme.PRIMARY,
            text_color=theme.TEXT,
            font=theme.font_body(13),
        )
        if technician_names:
            self.cb_technician.set(technician_names[0])
        self.cb_technician.pack(side="left", padx=(0, theme.SP_2))

        self.btn_add = ctk.CTkButton(
            f_add_row,
            text="Inserir",
            command=self.add_item,
            height=40,
            width=88,
            **theme.btn_primary(),
        )
        self.btn_add.pack(side="left", padx=(0, theme.SP_2))

        self.btn_catalogo = ctk.CTkButton(
            f_add_row,
            text="Catálogo",
            height=40,
            width=102,
            command=self.open_catalogo,
            **theme.btn_secondary(),
        )
        self.btn_catalogo.pack(side="left")

        # Card arredondado com a tabela de itens
        items_card = ui.Card(self.col_left)
        items_card.pack(fill="both", expand=True)

        table_wrap = ctk.CTkFrame(items_card, fg_color="transparent", corner_radius=0)
        table_wrap.pack(fill="both", expand=True, padx=theme.SP_3, pady=theme.SP_3)

        columns = ("TIPO", "CÓDIGO", "NOME", "TÉCNICO", "QTD", "UNIT", "TOTAL")
        self.table = TableComponent(table_wrap, columns)
        self.table.column("TIPO", width=95)
        self.table.column("CÓDIGO", width=95)
        self.table.column("NOME", width=240, anchor="w")
        self.table.column("TÉCNICO", width=100, anchor="w")
        self.table.column("QTD", width=55)
        self.table.column("UNIT", width=85)
        self.table.column("TOTAL", width=90)

        self.table.tag_configure("peca", foreground=theme.INFO)
        self.table.tag_configure("servico", foreground=theme.SERVICE_PURPLE)

        self.table.pack(fill="both", expand=True)
        self.table.bind("<Delete>", self.remove_item)

        # === DIREITA (Resumo da O.S.) ===
        ctk.CTkLabel(
            self.col_right,
            text="Resumo da O.S.",
            font=theme.font_heading(17),
            text_color=theme.TEXT,
        ).pack(anchor="w", padx=theme.SP_5, pady=(theme.SP_5, theme.SP_2))

        f_right_scroll_wrap = ui.FastScrollFrame(self.col_right, bg=theme.CARD)
        f_right_scroll_wrap.pack(fill="both", expand=True, padx=theme.SP_3, pady=(0, theme.SP_3))
        f_right_scroll = f_right_scroll_wrap.inner

        # KM atual
        ctk.CTkLabel(f_right_scroll, text="KM atual", font=theme.font_body(12), text_color=theme.TEXT_MUTED).pack(
            anchor="w", padx=theme.SP_2, pady=(theme.SP_1, theme.SP_1)
        )
        self.ent_km = ctk.CTkEntry(
            f_right_scroll,
            placeholder_text="0",
            **theme.entry_kwargs(fg_color=theme.CARD_ALT, border_color=theme.BORDER_SUBTLE),
        )
        self.ent_km.pack(fill="x", padx=theme.SP_2, pady=(0, theme.SP_3))

        # Status
        ctk.CTkLabel(f_right_scroll, text="Status", font=theme.font_body(12), text_color=theme.TEXT_MUTED).pack(
            anchor="w", padx=theme.SP_2, pady=(0, theme.SP_1)
        )
        self.cb_status = ctk.CTkOptionMenu(
            f_right_scroll,
            values=list(os_service.ALLOWED_MANUAL_STATUSES),
            height=40,
            corner_radius=theme.RADIUS,
            fg_color=theme.CARD_ALT,
            button_color=theme.SECONDARY,
            button_hover_color=theme.PRIMARY,
            text_color=theme.TEXT,
            font=theme.font_body(13),
        )
        self.cb_status.pack(fill="x", padx=theme.SP_2, pady=(0, theme.SP_3))

        # Agendamento (Data / Hora) e OBD2
        ctk.CTkLabel(f_right_scroll, text="Agendamento", font=theme.font_body(12), text_color=theme.TEXT_MUTED).pack(
            anchor="w", padx=theme.SP_2, pady=(0, theme.SP_1)
        )
        f_sched_row = ctk.CTkFrame(f_right_scroll, fg_color="transparent", corner_radius=0)
        f_sched_row.pack(fill="x", padx=theme.SP_2, pady=(0, theme.SP_2))

        self.ent_schedule_date = ctk.CTkEntry(
            f_sched_row,
            placeholder_text="DD/MM/AAAA",
            **theme.entry_kwargs(fg_color=theme.CARD_ALT, border_color=theme.BORDER_SUBTLE, height=36),
        )
        self.ent_schedule_date.pack(side="left", fill="x", expand=True, padx=(0, theme.SP_2))

        self.ent_schedule_time = ctk.CTkEntry(
            f_sched_row,
            placeholder_text="HH:MM",
            width=76,
            **theme.entry_kwargs(fg_color=theme.CARD_ALT, border_color=theme.BORDER_SUBTLE, height=36),
        )
        self.ent_schedule_time.pack(side="right")

        ctk.CTkLabel(f_right_scroll, text="OBD2 (Cód. Falha)", font=theme.font_body(12), text_color=theme.TEXT_MUTED).pack(
            anchor="w", padx=theme.SP_2, pady=(0, theme.SP_1)
        )
        self.ent_obd2 = ctk.CTkEntry(
            f_right_scroll,
            placeholder_text="Ex: P0300",
            **theme.entry_kwargs(fg_color=theme.CARD_ALT, border_color=theme.BORDER_SUBTLE, height=36),
        )
        self.ent_obd2.pack(fill="x", padx=theme.SP_2, pady=(0, theme.SP_3))

        # Forma de Pagto
        ctk.CTkLabel(f_right_scroll, text="Forma de Pagto", font=theme.font_body(12), text_color=theme.TEXT_MUTED).pack(
            anchor="w", padx=theme.SP_2, pady=(0, theme.SP_1)
        )
        self.cb_pay_method = ctk.CTkOptionMenu(
            f_right_scroll,
            values=["DINHEIRO", "PIX", "CREDITO", "DEBITO", "A PRAZO"],
            height=40,
            corner_radius=theme.RADIUS,
            fg_color=theme.CARD_ALT,
            button_color=theme.SECONDARY,
            button_hover_color=theme.PRIMARY,
            text_color=theme.TEXT,
            font=theme.font_body(13),
        )
        self.cb_pay_method.pack(fill="x", padx=theme.SP_2, pady=(0, theme.SP_4))

        # Caixa escura arredondada de totais
        f_totais = ctk.CTkFrame(
            f_right_scroll,
            fg_color=theme.CARD_ALT,
            border_color=theme.BORDER_SUBTLE,
            border_width=1,
            corner_radius=theme.RADIUS,
        )
        f_totais.pack(fill="x", padx=theme.SP_2, pady=(0, theme.SP_4))

        self.lbl_tot_pecas = ctk.CTkLabel(
            f_totais,
            text="Peças: R$ 0,00",
            font=theme.font_body(13),
            text_color=theme.TEXT_MUTED,
        )
        self.lbl_tot_pecas.pack(anchor="e", padx=theme.SP_4, pady=(theme.SP_3, 0))

        self.lbl_tot_serv = ctk.CTkLabel(
            f_totais,
            text="Mão de obra: R$ 0,00",
            font=theme.font_body(13),
            text_color=theme.TEXT_MUTED,
        )
        self.lbl_tot_serv.pack(anchor="e", padx=theme.SP_4, pady=(2, 0))

        self.lbl_tot_geral = ctk.CTkLabel(
            f_totais,
            text="TOTAL R$ 0,00",
            font=theme.font_title(20),
            text_color=theme.PRIMARY,
        )
        self.lbl_tot_geral.pack(anchor="e", padx=theme.SP_4, pady=(theme.SP_2, theme.SP_3))

        # Botões de ação em largura total (pílula)
        self.btn_save = ctk.CTkButton(
            f_right_scroll,
            text="Salvar O.S.",
            height=42,
            command=self.save,
            **theme.btn_primary(),
        )
        self.btn_save.pack(fill="x", padx=theme.SP_2, pady=(0, theme.SP_2))

        self.btn_actions = ctk.CTkButton(
            f_right_scroll,
            text="Ações avançadas",
            height=42,
            command=self.open_post_action,
            **theme.btn_secondary(),
        )
        self.btn_actions.pack(fill="x", padx=theme.SP_2, pady=(0, theme.SP_2))

        self.btn_faturar = ctk.CTkButton(
            f_right_scroll,
            text="Faturar O.S.",
            height=42,
            command=self.faturar,
            **theme.btn_success(),
        )
        self.btn_faturar.pack(fill="x", padx=theme.SP_2, pady=(0, theme.SP_2))

    def load_data(self):
        if not self.os_id:
            self.refresh_items()
            return
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("SELECT * FROM service_orders WHERE id = ?", (self.os_id,))
        _row = cur.fetchone()
        os_data = dict(_row) if _row else None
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
        if os_data and os_data.get('status') == 'Faturada':
            self._apply_read_only_mode()

    def _apply_read_only_mode(self):
        self._read_only = True
        self.f_readonly_banner.pack(fill="x", pady=(0, theme.SP_3), before=self.body_frame)
        widgets_to_disable = (
            self.ent_placa,
            self.txt_desc,
            self.ent_obd2,
            self.ent_schedule_date,
            self.ent_schedule_time,
            self.ent_km,
            self.ent_code,
            self.ent_qtd,
            self.cb_technician,
            self.cb_status,
            self.cb_pay_method,
            self.btn_add,
            self.btn_catalogo,
            self.btn_commission,
            self.btn_edit_vehicle,
            self.btn_save,
            self.btn_faturar,
        )
        for widget in widgets_to_disable:
            try:
                widget.configure(state="disabled")
            except Exception:
                pass
        self.table.unbind("<Delete>")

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
            self.f_warranty_warning.pack(fill="x", pady=(0, theme.SP_3), before=self.body_frame)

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
        if self._read_only:
            return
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
        self.lbl_tot_serv.configure(text=f"Mão de obra: R$ {t_servicos:.2f}")
        self.lbl_tot_geral.configure(text=f"TOTAL R$ {(t_pecas + t_servicos):.2f}")

    def save(self) -> bool:
        status = self.cb_status.get()
        if status == "Faturada":
            ui_effects.show_toast(self, "O status Faturada só é definido pelo faturamento.", "warning")
            return False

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

        prev_status = None
        conn = get_connection()
        cur = conn.cursor()
        saved_ok = False
        try:
            if self.os_id:
                os_service.assert_os_editable(self.os_id, conn=conn)
                row_prev = cur.execute("SELECT status FROM service_orders WHERE id = ?", (self.os_id,)).fetchone()
                if row_prev:
                    prev_status = row_prev[0]

            km_val = int(current_km) if current_km.isdigit() else None
            if km_val is not None:
                cur.execute("UPDATE vehicles SET current_km = ? WHERE id = ?", (km_val, self.vehicle_id))

            if self.os_id:
                cur.execute("UPDATE service_orders SET customer_id=?, vehicle_id=?, descricao_problema=?, codigo_falha_obd2=?, status=?, total_pecas=?, total_servicos=?, total_geral=?, scheduled_start_time=? WHERE id=?",
                            (self.customer_id, self.vehicle_id, desc, obd2, status, t_pecas, t_servicos, t_geral, schedule_datetime_str, self.os_id))
                cur.execute("DELETE FROM service_order_items WHERE service_order_id=?", (self.os_id,))
            else:
                cur.execute("INSERT INTO service_orders (customer_id, vehicle_id, descricao_problema, codigo_falha_obd2, status, total_pecas, total_servicos, total_geral, scheduled_start_time) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                            (self.customer_id, self.vehicle_id, desc, obd2, status, t_pecas, t_servicos, t_geral, schedule_datetime_str))
                self.os_id = cur.lastrowid

            if km_val is not None:
                cur.execute("PRAGMA table_info(service_orders)")
                so_cols = {r[1] for r in cur.fetchall()}
                if 'km_entrada' in so_cols:
                    cur.execute("UPDATE service_orders SET km_entrada = ? WHERE id = ?", (km_val, self.os_id))

            for item in self.items:
                cur.execute("INSERT INTO service_order_items (service_order_id, product_id, tipo, quantidade, preco_unitario, desconto_item, technician_id) VALUES (?, ?, ?, ?, ?, ?, ?)",
                            (self.os_id, item['product_id'], item['tipo'], item['quantidade'], item['preco_unitario'], item.get('desconto_item', 0.0), item.get('technician_id')))
            conn.commit()
            saved_ok = True
        except ValueError as ve:
            conn.rollback()
            ui_effects.show_toast(self, str(ve), "warning")
            return False
        except Exception as e:
            conn.rollback()
            ui_effects.show_toast(self, f"Erro ao salvar: {str(e)}", "error")
            return False
        finally:
            conn.close()

        if saved_ok:
            if self.on_save:
                self.on_save()
            ui_effects.show_toast(self.master, "OS salva com sucesso!", "success")
            if status == "Concluída" and prev_status != "Concluída":
                self._prompt_vehicle_ready_whatsapp()
            return True
        return False

    def _prompt_vehicle_ready_whatsapp(self):
        from tkinter import messagebox
        from erp_backend.services import notification_service, whatsapp_service

        if not self.os_id or notification_service.was_sent("os_ready", self.os_id):
            return
        if not messagebox.askyesno("Veículo Pronto", "Avisar o cliente no WhatsApp que o veículo está pronto?"):
            return

        customer = customer_service.get_customer_by_id(self.customer_id)
        vehicle = vehicle_service.get_vehicle_by_id(self.vehicle_id)
        if not customer or not customer.telefone:
            ui_effects.show_toast(self.master, "Telefone inválido", "warning")
            return
        try:
            whatsapp_service.send_vehicle_ready_whatsapp(
                telefone=customer.telefone,
                customer_name=customer.nome_razao_social,
                vehicle_model=(vehicle.model if vehicle else ""),
                vehicle_plate=(vehicle.plate if vehicle else ""),
                os_id=self.os_id,
            )
            ui_effects.show_toast(self.master, "WhatsApp aberto para avisar cliente!", "success")
        except ValueError as e:
            ui_effects.show_toast(self.master, str(e), "warning")
        except Exception as e:
            ui_effects.show_toast(self.master, f"Não foi possível abrir o WhatsApp: {e}", "warning")

    def open_post_action(self):
        is_faturada = self._read_only or (
            self.os_id is not None and os_service.get_os_status(self.os_id) == "Faturada"
        )
        if not is_faturada:
            if not self.save():
                return

        vehicle = vehicle_service.get_vehicle_by_id(self.vehicle_id)
        placa = vehicle.plate if vehicle else "N/A"
        veiculo_str = f"{vehicle.brand} {vehicle.model}" if vehicle else "N/A"

        os_data = {
            'id': self.os_id,
            'placa': placa,
            'veiculo': veiculo_str,
            'status': "Faturada" if is_faturada else self.cb_status.get(),
            'descricao_problema': self.txt_desc.get("1.0", "end-1c").strip(),
            'total_pecas': sum((i['quantidade'] * i['preco_unitario']) - i.get('desconto_item', 0.0) for i in self.items if i['tipo'] == 'peca'),
            'total_servicos': sum((i['quantidade'] * i['preco_unitario']) - i.get('desconto_item', 0.0) for i in self.items if i['tipo'] == 'servico')
        }
        os_data['total_geral'] = os_data['total_pecas'] + os_data['total_servicos']
        from erp_frontend.os_post_action_modal import OSPostActionModal
        OSPostActionModal(self.winfo_toplevel(), os_data, self.items)

    def faturar(self):
        if getattr(self, '_faturando', False):
            return
        self._faturando = True
        try:
            self._faturar()
        finally:
            self._faturando = False

    def _faturar(self):
        if self.os_id:
            try:
                os_service.assert_os_editable(self.os_id)
            except ValueError as ve:
                ui_effects.show_toast(self, str(ve), "warning")
                return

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
        
        payment_method = self.cb_pay_method.get()
        installments = 1
        if payment_method == 'A PRAZO':
            payment_method = 'CREDIARIO'
            dialog = ctk.CTkInputDialog(text="Número de parcelas:", title="Crediário")
            val = dialog.get_input()
            if val is None:
                return
            try:
                installments = int(val.strip())
                if installments <= 0: raise ValueError()
            except ValueError:
                ui_effects.show_toast(self, "Número de parcelas inválido.", "error")
                return

        try:
            with transaction() as conn:
                os_service.assert_os_editable(self.os_id, conn=conn)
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
                                commission_rate = item.get('commission_rate') if item.get('commission_rate') is not None else (user_data['commission_rate'] if user_data['commission_rate'] is not None else 0.4)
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
        key = str(status or "").strip().lower()
        status_map = {
            "aberta": "info",
            "em andamento": "warning",
            "aguardando peça": "info",
            "aguardando peca": "info",
            "concluída": "success",
            "concluida": "success",
            "faturada": "success",
            "cancelada": "danger",
        }
        return status_map.get(key, "pending")

    def setup_ui(self):
        from erp_frontend.components import ui
        from erp_frontend.components.data_list import DataList

        self.header = ui.PageHeader(self, title="Ordens de Serviço", subtitle="Gerencie as O.S. da oficina")
        self.header.pack(fill="x", padx=theme.SP_6, pady=(theme.SP_5, theme.SP_3))

        btn_new = ctk.CTkButton(
            self.header.actions_frame,
            text="Nova O.S.",
            command=self.new_os,
            height=38,
            width=120,
            **theme.btn_primary(),
        )
        btn_new.pack(side="left", padx=theme.SP_1)

        self.card = ui.Card(self)
        self.card.pack(fill="both", expand=True, padx=theme.SP_6, pady=(0, theme.SP_2))

        search_frame = ctk.CTkFrame(self.card, fg_color="transparent", corner_radius=0)
        search_frame.pack(fill="x", padx=theme.SP_5, pady=(theme.SP_4, theme.SP_3))

        self.search_entry = ui.SearchEntry(
            search_frame,
            on_search=lambda v: self.load_data(),
            placeholder_text="Buscar placa, veículo ou cliente...",
        )
        self.search_entry.pack(side="left", fill="x", expand=True)

        self.empty_state = ui.EmptyState(self.card, icon="wrench", title="Nenhuma ordem de serviço encontrada")

        columns = [
            {"title": "OS #", "field": "os_num", "width": 75},
            {"title": "PLACA", "field": "plate", "width": 110, "is_plate": True},
            {"title": "VEÍCULO", "field": "vehicle", "width": 190},
            {"title": "CLIENTE", "field": "customer", "width": 200},
            {"title": "DATA", "field": "date", "width": 135},
            {"title": "TOTAL", "field": "total", "width": 115},
            {"title": "STATUS", "field": "status", "width": 150, "is_badge": True, "badge_kind_func": self._status_badge_kind},
        ]

        self.data_list = DataList(
            self.card,
            columns=columns,
            on_item_click=None,
            on_item_double_click=self.edit_selected_from_data,
            on_item_right_click=self._show_context_menu_from_data,
            page_size=30,
        )
        self.data_list.pack(fill="both", expand=True, padx=theme.SP_5, pady=(0, theme.SP_4))

        self._create_context_menu()

        footer = ctk.CTkFrame(self, height=28, fg_color="transparent", corner_radius=0)
        footer.pack(side="bottom", fill="x", padx=theme.SP_6, pady=(0, theme.SP_2))
        ctk.CTkLabel(
            footer,
            text="Duplo clique para editar  |  Clique direito para opções",
            font=theme.font_body(11),
            text_color=theme.TEXT_MUTED,
        ).pack(pady=2)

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
        sql += " ORDER BY so.id DESC"

        cur.execute(sql, params)
        rows = cur.fetchall()

        if not rows:
            self.data_list.pack_forget()
            self.empty_state.pack(fill="both", expand=True, pady=40)
            conn.close()
            return

        self.empty_state.pack_forget()
        self.data_list.pack(fill="both", expand=True, padx=theme.SP_5, pady=(0, theme.SP_4))

        data = []
        for row in rows:
            total_val = row['total_geral'] or 0.0
            data.append({
                "id": row['id'],
                "os_num": f"{row['id']:05d}",
                "plate": (row['plate'] or "").strip(),
                "vehicle": f"{row['brand'] or ''} {row['model'] or ''}".strip() or "--",
                "customer": row['nome_razao_social'] or "--",
                "date": row['data_abertura'][:16] if row['data_abertura'] else "--",
                "total": f"R$ {total_val:.2f}",
                "status": row['status'],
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

