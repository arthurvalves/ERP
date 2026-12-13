import customtkinter as ctk
from tkinter import messagebox
from erp_frontend.components.table import TableComponent
from erp_backend.services import reports_service, product_service
from datetime import datetime, timedelta
from erp_frontend import theme

class ReportsView(ctk.CTkFrame):
    def __init__(self, master, app_window, **kwargs):
        super().__init__(master, fg_color=theme.BG, **kwargs)
        self.app_window = app_window
        self.setup_ui()
        self.load_productivity_report()

    def setup_ui(self):
        self.tab_view = ctk.CTkTabview(
            self,
            fg_color=theme.CARD_ALT,
            corner_radius=theme.RADIUS_CARD,
            border_width=1,
            border_color=theme.BORDER_SUBTLE,
            segmented_button_fg_color=theme.CARD_ALT,
            segmented_button_selected_color=theme.PRIMARY,
            segmented_button_selected_hover_color=theme.PRIMARY_HOVER,
            segmented_button_unselected_color=theme.CARD,
            segmented_button_unselected_hover_color=theme.CARD_HOVER,
            text_color=theme.TEXT,
            command=self._on_tab_change,
        )
        self.tab_view.pack(fill="both", expand=True, padx=theme.SP_6, pady=theme.SP_5)

        self.tab_productivity = self.tab_view.add("Produtividade por Técnico")
        self.tab_suggestions = self.tab_view.add("Sugestão de Compras")
        self.tab_sales = self.tab_view.add("Vendas por Período")
        self.tab_abc = self.tab_view.add("Curva ABC (Estoque/Vendas)")

        self._built_tabs = set()
        self.setup_productivity_tab()
        self._built_tabs.add("Produtividade por Técnico")

    def _on_tab_change(self):
        current = self.tab_view.get()
        if current in self._built_tabs:
            return
        if current == "Sugestão de Compras":
            self.setup_suggestions_tab()
        elif current == "Vendas por Período":
            self.setup_sales_tab()
        elif current == "Curva ABC (Estoque/Vendas)":
            self.setup_abc_tab()
        self._built_tabs.add(current)

    def setup_productivity_tab(self):
        from erp_frontend.components import ui
        tab = self.tab_productivity
        
        header = ui.PageHeader(tab, title="Produtividade por Técnico", subtitle="Análise de itens e comissões do período")
        header.pack(fill="x", padx=15, pady=(15, 5))

        today = datetime.today()
        start_of_month = today.replace(day=1)

        date_frame = ctk.CTkFrame(header.actions_frame, fg_color="transparent")
        date_frame.pack(side="left")

        ctk.CTkLabel(date_frame, text="De:", font=theme.font_body(12), text_color=theme.TEXT_MUTED).pack(side="left", padx=(10, 5))
        self.prod_start_date = ctk.CTkEntry(date_frame, width=110, **theme.entry_kwargs(height=36, font=theme.font_body(12)))
        self.prod_start_date.insert(0, start_of_month.strftime('%d/%m/%Y'))
        self.prod_start_date.pack(side="left")

        ctk.CTkLabel(date_frame, text="Até:", font=theme.font_body(12), text_color=theme.TEXT_MUTED).pack(side="left", padx=(10, 5))
        self.prod_end_date = ctk.CTkEntry(date_frame, width=110, **theme.entry_kwargs(height=36, font=theme.font_body(12)))
        self.prod_end_date.insert(0, today.strftime('%d/%m/%Y'))
        self.prod_end_date.pack(side="left")

        btn_generate = ctk.CTkButton(date_frame, text="Gerar", command=self.load_productivity_report, height=36, **theme.btn_primary())
        btn_generate.pack(side="left", padx=10)

        card = ui.Card(tab)
        card.pack(fill="both", expand=True, padx=15, pady=15)
        
        self.empty_state_prod = ui.EmptyState(card, icon="users", title="Nenhum dado de produtividade no período")

        columns = ("TÉCNICO / MECÂNICO", "ITENS REALIZADOS", "VALOR TOTAL GERADO", "COMISSÃO (A PAGAR)")
        self.productivity_table = TableComponent(card, columns)
        self.productivity_table.column("TÉCNICO / MECÂNICO", width=250, anchor="w")
        self.productivity_table.column("ITENS REALIZADOS", width=150, anchor="c")
        self.productivity_table.column("VALOR TOTAL GERADO", width=200, anchor="e")
        self.productivity_table.column("COMISSÃO (A PAGAR)", width=200, anchor="e")
        self.productivity_table.pack(fill="both", expand=True, padx=10, pady=10)

    def setup_suggestions_tab(self):
        from erp_frontend.components import ui
        tab = self.tab_suggestions
        
        header = ui.PageHeader(tab, title="Sugestão de Compras", subtitle="Produtos com estoque abaixo do mínimo")
        header.pack(fill="x", padx=15, pady=(15, 5))

        btn_pdf = ctk.CTkButton(header.actions_frame, text="📄 Gerar PDF", command=self.generate_purchase_pdf, **theme.btn_secondary())
        btn_pdf.pack(side="left", padx=5)

        btn_refresh = ctk.CTkButton(header.actions_frame, text="Atualizar Lista", command=self.load_suggestions_report, **theme.btn_primary())
        btn_refresh.pack(side="left", padx=5)

        card = ui.Card(tab)
        card.pack(fill="both", expand=True, padx=15, pady=15)
        
        self.empty_state_sugg = ui.EmptyState(card, icon="box", title="Nenhum produto precisando de reposição")

        columns = ("PRODUTO", "SKU", "ESTOQUE ATUAL", "ESTOQUE MÍNIMO", "SUGESTÃO DE COMPRA")
        self.suggestions_table = TableComponent(card, columns)
        self.suggestions_table.column("PRODUTO", width=400, anchor="w")
        self.suggestions_table.column("SKU", width=150)
        self.suggestions_table.column("ESTOQUE ATUAL", width=150, anchor="c")
        self.suggestions_table.column("ESTOQUE MÍNIMO", width=150, anchor="c")
        self.suggestions_table.column("SUGESTÃO DE COMPRA", width=200, anchor="c")
        self.suggestions_table.pack(fill="both", expand=True, padx=10, pady=10)
        self.suggestions_table.tag_configure("critical", foreground=theme.DANGER)

        self.load_suggestions_report()

    def setup_sales_tab(self):
        from erp_frontend.components import ui
        tab = self.tab_sales
        
        header = ui.PageHeader(tab, title="Vendas por Período", subtitle="Resumo financeiro por forma de pagamento")
        header.pack(fill="x", padx=15, pady=(15, 5))

        today = datetime.today()
        start_of_month = today.replace(day=1)

        date_frame = ctk.CTkFrame(header.actions_frame, fg_color="transparent")
        date_frame.pack(side="left")

        ctk.CTkLabel(date_frame, text="De:", font=theme.font_body(12), text_color=theme.TEXT_MUTED).pack(side="left", padx=(10, 5))
        self.sales_start_date = ctk.CTkEntry(date_frame, width=110, **theme.entry_kwargs(height=36, font=theme.font_body(12)))
        self.sales_start_date.insert(0, start_of_month.strftime('%d/%m/%Y'))
        self.sales_start_date.pack(side="left")

        ctk.CTkLabel(date_frame, text="Até:", font=theme.font_body(12), text_color=theme.TEXT_MUTED).pack(side="left", padx=(10, 5))
        self.sales_end_date = ctk.CTkEntry(date_frame, width=110, **theme.entry_kwargs(height=36, font=theme.font_body(12)))
        self.sales_end_date.insert(0, today.strftime('%d/%m/%Y'))
        self.sales_end_date.pack(side="left")

        btn_generate = ctk.CTkButton(date_frame, text="Gerar", command=self.load_sales_report, height=36, **theme.btn_primary())
        btn_generate.pack(side="left", padx=10)

        card = ui.Card(tab)
        card.pack(fill="both", expand=True, padx=15, pady=15)
        
        self.empty_state_sales = ui.EmptyState(card, icon="trending-up", title="Nenhuma venda registrada no período")

        columns = ("FORMA DE PAGAMENTO", "Nº DE VENDAS", "VALOR TOTAL")
        self.sales_table = TableComponent(card, columns)
        self.sales_table.column("FORMA DE PAGAMENTO", width=300, anchor="w")
        self.sales_table.column("Nº DE VENDAS", width=200, anchor="c")
        self.sales_table.column("VALOR TOTAL", width=200, anchor="e")
        self.sales_table.pack(fill="both", expand=True, padx=10, pady=10)

        self.load_sales_report()

    def load_productivity_report(self):
        try:
            start_date_str = self.prod_start_date.get()
            end_date_str = self.prod_end_date.get()
            start_date = datetime.strptime(start_date_str, '%d/%m/%Y')
            end_date = datetime.strptime(end_date_str, '%d/%m/%Y')
        except ValueError:
            messagebox.showerror("Erro de Formato", "Por favor, insira as datas no formato DD/MM/AAAA.")
            return

        for item in self.productivity_table.get_children():
            self.productivity_table.delete(item)

        report_data = reports_service.get_technician_productivity(start_date, end_date)

        if not report_data:
            self.productivity_table.pack_forget()
            self.empty_state_prod.pack(fill="both", expand=True, pady=40)
            return
            
        self.empty_state_prod.pack_forget()
        self.productivity_table.pack(fill="both", expand=True, padx=15, pady=15)
        
        total_geral = 0.0
        total_comissao = 0.0
        for row in report_data:
            row_dict = dict(row)
            commission_val = row_dict.get('commission_value') or 0.0
            total_val = row_dict.get('total_value') or 0.0
            total_geral += total_val
            total_comissao += commission_val
            self.productivity_table.insert("", "end", values=(
                row_dict['technician_name'].upper(),
                row_dict['total_items'],
                f"R$ {total_val:.2f}",
                f"R$ {commission_val:.2f}"
            ))

        self.productivity_table.insert("", "end", values=("---", "---", "---", "---"))
        self.productivity_table.insert("", "end", values=("TOTAL GERAL", "", f"R$ {total_geral:.2f}", f"R$ {total_comissao:.2f}"), tags=("total",))
        self.productivity_table.tag_configure("total", font=theme.font_bold(14), foreground=theme.PRIMARY)

    def load_suggestions_report(self):
        for item in self.suggestions_table.get_children():
            self.suggestions_table.delete(item)

        suggestions = product_service.get_purchase_suggestions()

        if not suggestions:
            self.suggestions_table.pack_forget()
            self.empty_state_sugg.pack(fill="both", expand=True, pady=40)
            return
            
        self.empty_state_sugg.pack_forget()
        self.suggestions_table.pack(fill="both", expand=True, padx=15, pady=15)

        for row in suggestions:
            suggestion_qty = (row['estoque_minimo'] or 0) - (row['estoque_atual'] or 0)
            suggestion_qty = max(0, suggestion_qty)
            self.suggestions_table.insert("", "end", values=(
                row['nome'],
                row['sku'],
                f"{row['estoque_atual'] or 0:.2f}",
                f"{row['estoque_minimo'] or 0:.2f}",
                f"{suggestion_qty:.2f} unidades"
            ), tags=("critical",))

    def load_sales_report(self):
        try:
            start_date_str = self.sales_start_date.get()
            end_date_str = self.sales_end_date.get()
            start_date = datetime.strptime(start_date_str, '%d/%m/%Y')
            end_date = datetime.strptime(end_date_str, '%d/%m/%Y')
        except ValueError:
            messagebox.showerror("Erro de Formato", "Por favor, insira as datas no formato DD/MM/AAAA.")
            return

        for item in self.sales_table.get_children():
            self.sales_table.delete(item)

        report_data = reports_service.get_sales_by_period(start_date, end_date)

        if not report_data:
            self.sales_table.pack_forget()
            self.empty_state_sales.pack(fill="both", expand=True, pady=40)
            return
            
        self.empty_state_sales.pack_forget()
        self.sales_table.pack(fill="both", expand=True, padx=15, pady=15)

        total_geral = 0.0
        for row in report_data:
            total_geral += row['total_value']
            self.sales_table.insert("", "end", values=(
                row['forma_pagamento'].upper(),
                row['total_sales'],
                f"R$ {row['total_value']:.2f}"
            ))

        self.sales_table.insert("", "end", values=("---", "---", "---"))
        self.sales_table.insert("", "end", values=("TOTAL GERAL", "", f"R$ {total_geral:.2f}"), tags=("total",))
        self.sales_table.tag_configure("total", font=theme.font_bold(14), foreground=theme.PRIMARY)

    def generate_purchase_pdf(self):
        import os
        from fpdf import FPDF
        from erp_backend.utils.db import get_connection
        
        suggestions = product_service.get_purchase_suggestions()
        if not suggestions:
            messagebox.showinfo("Tudo OK", "Não há produtos com estoque baixo para comprar.")
            return
            
        pdf = FPDF()
        pdf.add_page()
        pdf.set_font("Arial", 'B', 16)
        pdf.cell(0, 10, "LISTA DE REPOSICAO SUGERIDA (SMART)", ln=True, align='C')
        pdf.set_font("Arial", '', 10)
        pdf.cell(0, 10, f"Gerado em: {datetime.now().strftime('%d/%m/%Y %H:%M')}", ln=True, align='C')
        pdf.ln(10)
        
        conn = get_connection()
        conn.row_factory = __import__('sqlite3').Row
        cur = conn.cursor()
        
        for row in suggestions:
            suggestion_qty = max(0, (row['estoque_minimo'] or 0) - (row['estoque_atual'] or 0))
            if suggestion_qty == 0: continue
            
            # Busca ultima compra
            cur.execute('''
                SELECT pi.valor_unitario, s.razao_social, p.data_emissao
                FROM purchase_items pi
                JOIN purchases p ON pi.purchase_id = p.id
                JOIN suppliers s ON p.supplier_id = s.id
                WHERE pi.product_id = ?
                ORDER BY p.data_emissao DESC
                LIMIT 1
            ''', (row['id'],))
            last_purchase = cur.fetchone()
            
            pdf.set_font("Arial", 'B', 12)
            # FPDF has issues with unicode sometimes, lets encode replace
            nome_prod = row['nome'].encode('latin-1', 'replace').decode('latin-1')
            pdf.cell(0, 8, f"{nome_prod} (SKU: {row['sku']})", ln=True)
            
            pdf.set_font("Arial", '', 10)
            pdf.cell(0, 6, f"   Sugerido Comprar: {suggestion_qty:.0f} un  (Estoque Atual: {row['estoque_atual'] or 0})", ln=True)
            
            if last_purchase:
                fornecedor = last_purchase['razao_social']
                if fornecedor: fornecedor = fornecedor.encode('latin-1', 'replace').decode('latin-1')
                pdf.cell(0, 6, f"   Ultimo Fornecedor: {fornecedor}", ln=True)
                pdf.cell(0, 6, f"   Ultimo Preco Pago: R$ {last_purchase['valor_unitario']:.2f}", ln=True)
            else:
                pdf.cell(0, 6, f"   Ultimo Fornecedor: Sem historico de XML importado.", ln=True)
                
            pdf.ln(5)
            
        conn.close()
        
        try:
            desktop = os.path.join(os.path.join(os.environ['USERPROFILE']), 'Desktop')
            filename = os.path.join(desktop, f"Lista_Compras_{datetime.now().strftime('%Y%m%d_%H%M')}.pdf")
            pdf.output(filename)
            os.startfile(filename)
        except Exception as e:
            messagebox.showerror("Erro", f"Nao foi possivel gerar o PDF.\n{e}")

    def setup_abc_tab(self):
        from erp_frontend.components import ui
        tab = self.tab_abc
        
        header = ui.PageHeader(tab, title="Curva ABC", subtitle="Top produtos/serviços por lucratividade")
        header.pack(fill="x", padx=15, pady=(15, 5))

        today = datetime.today()
        start_of_month = today.replace(day=1)

        date_frame = ctk.CTkFrame(header.actions_frame, fg_color="transparent")
        date_frame.pack(side="left")

        ctk.CTkLabel(date_frame, text="De:", font=theme.font_body(12), text_color=theme.TEXT_MUTED).pack(side="left", padx=(10, 5))
        self.abc_start_date = ctk.CTkEntry(date_frame, width=110, **theme.entry_kwargs(height=36, font=theme.font_body(12)))
        self.abc_start_date.insert(0, start_of_month.strftime('%d/%m/%Y'))
        self.abc_start_date.pack(side="left")

        ctk.CTkLabel(date_frame, text="Até:", font=theme.font_body(12), text_color=theme.TEXT_MUTED).pack(side="left", padx=(10, 5))
        self.abc_end_date = ctk.CTkEntry(date_frame, width=110, **theme.entry_kwargs(height=36, font=theme.font_body(12)))
        self.abc_end_date.insert(0, today.strftime('%d/%m/%Y'))
        self.abc_end_date.pack(side="left")

        btn_generate = ctk.CTkButton(date_frame, text="Gerar Curva ABC", command=self.load_abc_report, height=36, **theme.btn_primary())
        btn_generate.pack(side="left", padx=10)

        card = ui.Card(tab)
        card.pack(fill="both", expand=True, padx=15, pady=15)
        
        self.empty_state_abc = ui.EmptyState(card, icon="bar-chart", title="Sem dados para curva ABC no período")

        columns = ("RANK", "PRODUTO / SERVIÇO", "SKU", "QTD VENDIDA", "VALOR TOTAL", "CLASSIFICAÇÃO")
        self.abc_table = TableComponent(card, columns)
        self.abc_table.column("RANK", width=80, anchor="c")
        self.abc_table.column("PRODUTO / SERVIÇO", width=300, anchor="w")
        self.abc_table.column("SKU", width=150, anchor="c")
        self.abc_table.column("QTD VENDIDA", width=120, anchor="c")
        self.abc_table.column("VALOR TOTAL", width=150, anchor="e")
        self.abc_table.column("CLASSIFICAÇÃO", width=150, anchor="c")
        self.abc_table.pack(fill="both", expand=True, padx=10, pady=10)
        
        self.abc_table.tag_configure("curva_a", font=theme.font_bold(12), foreground=theme.SUCCESS)
        self.abc_table.tag_configure("curva_b", font=theme.font_bold(12), foreground=theme.WARNING)
        self.abc_table.tag_configure("curva_c", font=theme.font_bold(12), foreground=theme.TEXT_MUTED)

    def load_abc_report(self):
        try:
            start_date_str = self.abc_start_date.get()
            end_date_str = self.abc_end_date.get()
            start_date = datetime.strptime(start_date_str, '%d/%m/%Y')
            end_date = datetime.strptime(end_date_str, '%d/%m/%Y')
        except ValueError:
            messagebox.showerror("Erro de Formato", "Por favor, insira as datas no formato DD/MM/AAAA.")
            return

        for item in self.abc_table.get_children():
            self.abc_table.delete(item)

        report_data = reports_service.get_abc_curve(start_date, end_date)
        if not report_data: return

        # Calculation of ABC logic
        total_global = sum(row['total_value'] for row in report_data)
        if total_global == 0: return
        
        accumulated = 0.0
        for idx, row in enumerate(report_data):
            val = row['total_value']
            accumulated += val
            perc = (accumulated / total_global) * 100
            
            if perc <= 70:
                classe = "CURVA A (70%)"
                tag = "curva_a"
            elif perc <= 90:
                classe = "CURVA B (20%)"
                tag = "curva_b"
            else:
                classe = "CURVA C (10%)"
                tag = "curva_c"
                
            self.abc_table.insert("", "end", values=(
                f"#{idx+1}",
                row['product_name'].upper(),
                row['sku'] or "--",
                f"{row['total_qty']:.2f}",
                f"R$ {val:.2f}",
                classe
            ), tags=(tag,))
