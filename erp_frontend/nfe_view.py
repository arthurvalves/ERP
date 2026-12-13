import re
import customtkinter as ctk
from tkinter import filedialog, messagebox
import difflib
import xml.etree.ElementTree as ET

from erp_frontend.components.table import TableComponent 
from erp_backend.utils.db import get_connection
from erp_backend.config import STORE_CNPJ

from erp_backend.services import categorization_service, category_service, pricing_service
from erp_backend.services.matching_service import find_product_match
from erp_backend.core.nfe_processor import process_nfe_xml
from erp_backend.core.nfe.nfe_xml_parser import parse_nfe_xml, map_supplier_cfop_to_sale_cfop
from erp_frontend.products_view import ProductModal
from erp_frontend import theme


class NFeView(ctk.CTkFrame):
    def __init__(self, master, app_window, **kwargs):
        super().__init__(master, fg_color=theme.BG, **kwargs)
        self.app_window = app_window
        self.current_xml_content = None
        self.current_parsed_data = None
        self.simulated_stats = {}
        self.step = 0  # 0: Inicial, 1: Selecionado, 2: Validado, 3: Simulado

        self.setup_ui()
        self.bind_shortcuts()

    def setup_ui(self):
        from erp_frontend.components import ui

        # Top horizontal stepper bar
        self.step_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.step_frame.pack(fill="x", padx=theme.SP_6, pady=(theme.SP_5, theme.SP_3))

        self.lbl_step1 = ctk.CTkLabel(
            self.step_frame,
            text="1. SELECIONAR",
            font=theme.font_bold(13),
            text_color=theme.PRIMARY,
        )
        self.lbl_step1.pack(side="left", padx=(0, theme.SP_6))
        self.lbl_step2 = ctk.CTkLabel(
            self.step_frame,
            text="2. VALIDAR E SIMULAR",
            font=theme.font_body(13),
            text_color=theme.TEXT_MUTED,
        )
        self.lbl_step2.pack(side="left", padx=(0, theme.SP_6))
        self.lbl_step3 = ctk.CTkLabel(
            self.step_frame,
            text="3. IMPORTAR",
            font=theme.font_body(13),
            text_color=theme.TEXT_MUTED,
        )
        self.lbl_step3.pack(side="left")

        # Header Card ("Validação de NF-e")
        self.header = ui.Card(self)
        self.header.pack(fill="x", padx=theme.SP_6, pady=(0, theme.SP_4))

        header_body = ctk.CTkFrame(self.header, fg_color="transparent")
        header_body.pack(fill="x", padx=theme.SP_5, pady=theme.SP_4)

        header_left = ctk.CTkFrame(header_body, fg_color="transparent")
        header_left.pack(side="left", fill="both", expand=True)

        title = ctk.CTkLabel(
            header_left,
            text="Validação de NF-e",
            font=theme.font_heading(20),
            text_color=theme.TEXT,
            anchor="w",
        )
        title.pack(anchor="w", pady=(0, theme.SP_1))

        self.lbl_fornecedor = ctk.CTkLabel(
            header_left,
            text="FORNECEDOR: --",
            font=theme.font_body(12),
            text_color=theme.TEXT_MUTED,
            anchor="w",
        )
        self.lbl_fornecedor.pack(anchor="w")

        self.lbl_chave = ctk.CTkLabel(
            header_left,
            text="CHAVE: --",
            font=theme.font_body(12),
            text_color=theme.TEXT_MUTED,
            anchor="w",
        )
        self.lbl_chave.pack(anchor="w")

        self.lbl_totais = ctk.CTkLabel(
            header_left,
            text="EMISSÃO: --  |  TOTAL: --",
            font=theme.font_bold(12),
            text_color=theme.TEXT_MUTED,
            anchor="w",
        )
        self.lbl_totais.pack(anchor="w", pady=(2, 0))

        header_right = ctk.CTkFrame(header_body, fg_color="transparent")
        header_right.pack(side="right", anchor="center", padx=(theme.SP_4, 0))

        self.btn_select = ctk.CTkButton(
            header_right,
            text="Selecionar XML",
            command=self.select_file,
            height=44,
            width=170,
            **theme.btn_primary(font=theme.font_bold(14)),
        )
        self.btn_select.pack(anchor="center")

        # 4 StatCards Row
        stats_frame = ctk.CTkFrame(self, fg_color="transparent")
        stats_frame.pack(fill="x", padx=theme.SP_6, pady=(0, theme.SP_4))

        self.stat_items = ui.StatCard(
            stats_frame,
            title="TOTAL DE ITENS",
            value="0",
            icon="box",
            accent_color=theme.PRIMARY,
        )
        self.stat_items.pack(side="left", fill="x", expand=True, padx=(0, theme.SP_3))

        self.stat_stock = ui.StatCard(
            stats_frame,
            title="IMPACTO ESTOQUE",
            value="+0,00 un",
            icon="trending-up",
            accent_color=theme.SUCCESS,
        )
        self.stat_stock.pack(side="left", fill="x", expand=True, padx=(0, theme.SP_3))

        self.stat_new = ui.StatCard(
            stats_frame,
            title="NOVOS PRODUTOS",
            value="0",
            icon="plus",
            accent_color=theme.INFO,
        )
        self.stat_new.pack(side="left", fill="x", expand=True, padx=(0, theme.SP_3))

        self.stat_div = ui.StatCard(
            stats_frame,
            title="DIVERGÊNCIAS",
            value="0",
            icon="warning",
            accent_color=theme.DANGER,
        )
        self.stat_div.pack(side="left", fill="x", expand=True)

        # Main Table Card
        self.card = ui.Card(self)
        self.card.pack(fill="both", expand=True, padx=theme.SP_6, pady=(0, theme.SP_6))

        self.table_container = ctk.CTkFrame(self.card, fg_color="transparent")
        self.table_container.pack(fill="both", expand=True, padx=theme.SP_4, pady=(theme.SP_4, theme.SP_2))

        self.empty_state = ui.EmptyState(
            self.table_container,
            icon="file",
            title="Nenhuma nota fiscal selecionada",
            subtitle="Clique em 'Selecionar XML' ou pressione F5 para carregar uma NF-e.",
        )
        self.empty_state.pack(fill="both", expand=True, pady=40)

        columns = ("PRODUTO", "CATEGORIA", "CÓDIGO", "QTD", "CUSTO UN.", "CUSTO TOT.", "STATUS", "CONF.")
        self.table = TableComponent(self.table_container, columns)
        self.table.column("PRODUTO", width=300, anchor="w")
        self.table.column("CATEGORIA", width=150, anchor="w")
        self.table.column("CÓDIGO", width=100)
        self.table.column("QTD", width=60)
        self.table.column("CUSTO UN.", width=100)
        self.table.column("CUSTO TOT.", width=100)
        self.table.column("STATUS", width=120)
        self.table.column("CONF.", width=60)

        self.table.tag_configure("ok", foreground=theme.SUCCESS)
        self.table.tag_configure("novo", foreground=theme.PRIMARY)
        self.table.tag_configure("divergente", foreground=theme.DANGER)
        self.table.tag_configure("revisao", foreground=theme.DANGER)

        self.table.bind("<Double-1>", lambda e: self.edit_item())
        self.table.bind("<Return>", lambda e: self.edit_item())

        # Bottom-right pill action buttons inside the main Card
        self.footer = ctk.CTkFrame(self.card, fg_color="transparent")
        self.footer.pack(fill="x", padx=theme.SP_4, pady=(theme.SP_2, theme.SP_4))

        self.btn_import = ctk.CTkButton(
            self.footer,
            text="Importar Estoque",
            command=self.import_nfe,
            state="disabled",
            height=40,
            width=180,
            **theme.btn_success(),
        )
        self.btn_import.pack(side="right", padx=(theme.SP_3, 0))

        self.btn_simulate = ctk.CTkButton(
            self.footer,
            text="[F9] SIMULAR IMPACTO",
            command=self.run_simulation,
            state="disabled",
            height=40,
            width=210,
            **theme.btn_primary(font=theme.font_bold(14)),
        )
        self.btn_simulate.pack(side="right")

    def _update_stepper(self, active_step: int):
        steps = [
            (1, self.lbl_step1),
            (2, self.lbl_step2),
            (3, self.lbl_step3),
        ]
        for idx, lbl in steps:
            if idx == active_step:
                lbl.configure(text_color=theme.PRIMARY, font=theme.font_bold(13))
            else:
                lbl.configure(text_color=theme.TEXT_MUTED, font=theme.font_body(13))


    def edit_item(self):
        selected = self.table.selection()
        if not selected:
            return

        item_index = int(selected[0])
        item_values = self.table.item(selected[0], "values")
        status = item_values[6] if len(item_values) > 6 else ""

        if status == "OK":
            messagebox.showinfo("Item Já Cadastrado", "Este item já existe no sistema e será apenas reabastecido no estoque. Não é possível editar suas propriedades por aqui.")
            return

        if self.current_parsed_data and item_index < len(self.current_parsed_data['items']):
            item_data = self.current_parsed_data['items'][item_index]

            conn = get_connection()
            sup_cnpj = self.current_parsed_data['supplier']['cnpj']
            sup_row = conn.cursor().execute("SELECT id FROM suppliers WHERE cnpj = ?", (sup_cnpj,)).fetchone()
            supplier_id = sup_row[0] if sup_row else None

            categoria_id = categorization_service.guess_category_id(item_data.get('NCM'), item_data.get('xProd'), conn=conn)
            custo_efetivo = float(item_data.get('custo_real', item_data.get('vUnCom', 0.0)) or 0.0)
            preco_sugerido = pricing_service.suggest_sale_price(
                custo=custo_efetivo,
                categoria_id=categoria_id,
                conn=conn,
            )
            cfop_venda = item_data.get('cfop_venda_padrao') or map_supplier_cfop_to_sale_cfop(item_data.get('CFOP', ''))
            conn.close()

            initial_data = {
                'nome': item_data.get('xProd'),
                'sku': item_data.get('cProd'),
                'referencia': item_data.get('cProd'),
                'codigo_barras': item_data.get('cEAN'),
                'ncm': item_data.get('NCM'),
                'custo': custo_efetivo,
                'preco_venda': preco_sugerido,
                'cfop_padrao': cfop_venda,
                'categoria_id': categoria_id,
                'fornecedor_id': supplier_id,
            }
            
            ProductModal(self, initial_data=initial_data, on_save=self.run_validation)

    def import_nfe(self, event=None):
        from erp_frontend.components import ui_effects
        if self.step < 2 or not self.current_xml_content:
            ui_effects.show_toast(self, "Selecione e valide um arquivo XML primeiro.", "warning")
            return
        try:
            result = process_nfe_xml(self.current_xml_content)
            if result.get('status') == 'ignored':
                ui_effects.show_toast(self, "Nota ignorada pois já havia sido importada.", "warning")
            else:
                ui_effects.show_toast(self, "NF-e importada e estoque abastecido com sucesso!", "success")
            self.reset_state()
        except Exception as e:
            ui_effects.show_toast(self, f"Erro crítico na importação: {e}", "error")

    def bind_shortcuts(self):
        self.app_window.bind("<F5>", lambda e: self.select_file())
        self.app_window.bind("<F9>", lambda e: self.run_simulation())
        self.app_window.bind("<F10>", lambda e: self.import_nfe())
        self.app_window.bind("<Return>", lambda e: self.next_step())
        self.app_window.bind("<Escape>", lambda e: self.reset_state())

    def unbind_shortcuts(self):
        self.app_window.unbind("<F5>")
        self.app_window.unbind("<F9>")
        self.app_window.unbind("<F10>")
        self.app_window.unbind("<Return>")
        self.app_window.unbind("<Escape>")

    def destroy(self):
        self.unbind_shortcuts()
        super().destroy()

    def next_step(self):
        if self.step == 0 and self.current_xml_content: pass
        elif self.step == 1: self.run_validation()
        elif self.step == 2: self.run_simulation()
        elif self.step == 3: self.import_nfe()

    def select_file(self, event=None):
        from erp_backend.utils.db import get_connection
        from erp_frontend.components import ui_effects
        path = filedialog.askopenfilename(filetypes=[("XML files", "*.xml")])
        if path:
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    self.current_xml_content = f.read()

                self.current_parsed_data = parse_nfe_xml(self.current_xml_content)
                header = self.current_parsed_data['header']

                # Aviso se o XML não possui protocolo de autorização SEFAZ (protNFe)
                if header.get('sem_protocolo'):
                    ui_effects.show_toast(
                        self,
                        "Aviso: XML sem protocolo de autorização SEFAZ (protNFe).",
                        "warning",
                        duration=6000,
                    )

                # Validação do CNPJ destinatário contra STORE_CNPJ
                dest_cnpj = re.sub(r"\D", "", str(header.get('dest_cnpj') or ""))
                store_cnpj = re.sub(r"\D", "", str(STORE_CNPJ or ""))
                if dest_cnpj and store_cnpj and dest_cnpj != store_cnpj:
                    messagebox.showwarning(
                        "CNPJ Destinatário Divergente",
                        f"Atenção: o CNPJ destinatário desta NF-e ({dest_cnpj}) "
                        f"não corresponde ao CNPJ da loja ({store_cnpj}).\n\n"
                        f"Verifique se esta nota fiscal pertence realmente à sua empresa antes de importar.",
                    )

                # PREVINE IMPORTAÇÃO DUPLICADA LOGO NA ABERTURA
                chave = header.get('chave_acesso')
                if chave:
                    conn = get_connection()
                    cur = conn.cursor()
                    cur.execute("SELECT id FROM purchases WHERE chave_acesso = ?", (chave,))
                    if cur.fetchone():
                        conn.close()
                        ui_effects.show_toast(self, "Esta nota (XML) já foi importada anteriormente!", "error")
                        return
                    conn.close()

                supplier = self.current_parsed_data['supplier']

                self.lbl_fornecedor.configure(text=f"FORNECEDOR: {supplier.get('razao_social', 'Desconhecido')}", text_color=theme.TEXT)
                self.lbl_chave.configure(text=f"CHAVE: {chave or 'Não encontrada'}", text_color=theme.TEXT)
                self.lbl_totais.configure(text=f"EMISSÃO: {header.get('data_emissao', '--')}  |  TOTAL: R$ {header.get('valor_total', 0):.2f}", text_color=theme.SUCCESS)

                self.step = 1
                self.btn_simulate.configure(state="disabled")
                self.btn_import.configure(state="disabled")

                self._update_stepper(2)

                self.empty_state.pack_forget()
                self.table.pack(fill="both", expand=True)

                self.run_validation()
            except Exception as e:
                ui_effects.show_toast(self, f"Erro ao ler XML: {e}", "error")

    def _normalize_string(self, s: str) -> str:
        return s.strip().upper() if s else ""

    def run_simulation(self, event=None):
        if self.step < 1:
            return

        self.stat_items.lbl_value.configure(text=str(self.simulated_stats.get('items', 0)))
        stock_str = f"+{self.simulated_stats.get('stock', 0):.2f} un".replace(".", ",")
        self.stat_stock.lbl_value.configure(text=stock_str)
        self.stat_new.lbl_value.configure(text=str(self.simulated_stats.get('new', 0)))
        self.stat_div.lbl_value.configure(text=str(self.simulated_stats.get('div', 0)))

        self.step = 3
        self.btn_import.configure(state="normal")
        self.btn_simulate.configure(state="disabled")

        self._update_stepper(3)
        
        from erp_frontend.components import ui_effects
        ui_effects.show_toast(self, "Simulação concluída! Clique em 'Importar Estoque' para confirmar.", "info", duration=5000)

    def run_validation(self):
        if self.step < 1 or not self.current_parsed_data: return
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("SELECT id, sku, nome, nome_normalizado, codigo_barras, ncm, referencia, fornecedor_id, categoria_id, custo, estoque_atual, preco_venda FROM products")
        all_products = [dict(row) for row in cur.fetchall()]
        all_categories = {c['id']: c['nome'] for c in category_service.get_all_categories(conn=conn)}
        cnpj = self.current_parsed_data['supplier']['cnpj']
        cur.execute("SELECT id FROM suppliers WHERE cnpj = ?", (cnpj,))
        sup = cur.fetchone()
        supplier_id = sup['id'] if sup else None
        for item in self.table.get_children(): self.table.delete(item)
        self.simulated_stats = {'items': 0, 'stock': 0, 'new': 0, 'div': 0, 'total_value': 0.0}

        for idx, item in enumerate(self.current_parsed_data['items']):
            match_result = find_product_match(item, all_products, supplier_id)
            matched = match_result['product']
            conf = match_result['confidence']
            needs_review = match_result.get('needs_review', False)

            v_un = float(item.get('custo_real', item.get('vUnCom', 0.0)))
            q_eff = float(item.get('qtd_efetiva', item['qCom']))

            self.simulated_stats['items'] += 1
            self.simulated_stats['stock'] += q_eff
            
            # --- LÓGICA DE STATUS E TAGS PARA A TABELA ---
            if not matched:
                status, tag = "NOVO", "novo"
                categoria_id = categorization_service.guess_category_id(item['NCM'], item['xProd'], conn=conn)
                categoria_nome = all_categories.get(categoria_id, "A CLASSIFICAR")
                self.simulated_stats['new'] += 1
            elif needs_review or conf < 100:
                status, tag = "REVISAR", "revisao"
                categoria_nome = all_categories.get(matched.get('categoria_id'), "A CLASSIFICAR")
                self.simulated_stats['div'] += 1
            else:
                status, tag = "OK", "ok"
                categoria_nome = all_categories.get(matched.get('categoria_id'), "A CLASSIFICAR")

            tags = (tag, "revisao" if categoria_nome == "A CLASSIFICAR" else "")

            # --- INSERÇÃO DO ITEM NA TABELA (CORREÇÃO) ---
            self.table.insert("", "end", iid=str(idx), values=(
                item['xProd'],
                categoria_nome,
                item['cProd'],
                f"{q_eff:.2f}",
                f"R$ {v_un:.2f}",
                f"R$ {v_un * q_eff:.2f}",
                status,
                f"{conf}%",
            ), tags=tags)

        self.btn_simulate.configure(state="normal")
        # A conexão só deve ser fechada aqui, após ser usada por completo.
        conn.close()

    def reset_state(self):
        self.current_xml_content = None
        self.current_parsed_data = None
        self.simulated_stats = {}
        self.step = 0
        self._update_stepper(1)
        self.lbl_fornecedor.configure(text="FORNECEDOR: --", text_color=theme.TEXT_MUTED)
        self.lbl_chave.configure(text="CHAVE: --", text_color=theme.TEXT_MUTED)
        self.lbl_totais.configure(text="EMISSÃO: --  |  TOTAL: --", text_color=theme.TEXT_MUTED)
        self.stat_items.lbl_value.configure(text="0")
        self.stat_stock.lbl_value.configure(text="+0,00 un")
        self.stat_new.lbl_value.configure(text="0")
        self.stat_div.lbl_value.configure(text="0")
        for item in self.table.get_children():
            self.table.delete(item)
        self.table.pack_forget()
        self.empty_state.pack(fill="both", expand=True, pady=40)
        self.btn_simulate.configure(state="disabled")
        self.btn_import.configure(state="disabled")