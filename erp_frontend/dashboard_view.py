import customtkinter as ctk
import sqlite3
from datetime import datetime, timedelta
import matplotlib
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

from erp_backend.utils.db import get_connection
from erp_frontend import theme

class DashboardView(ctk.CTkFrame):
    def __init__(self, master, app_window, **kwargs):
        super().__init__(master, fg_color=theme.BG, **kwargs)
        self.app_window = app_window
        self.setup_ui()
        self.refresh()

    def setup_ui(self):
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=32, pady=(32, 8))

        title = ctk.CTkLabel(header, text="DASHBOARD", font=theme.font_title(32), text_color=theme.PRIMARY)
        title.pack(side="left", anchor="w")

        refresh_btn = ctk.CTkButton(header, text="ATUALIZAR", width=130, height=38, command=self.refresh, **theme.btn_primary())
        refresh_btn.pack(side="right")

        subtitle = ctk.CTkLabel(self, text="Visão geral do autocenter", font=theme.font_body(13), text_color=theme.TEXT_MUTED)
        subtitle.pack(anchor="w", padx=32, pady=(0, 20))

        # TOP CARDS
        self.cards_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.cards_frame.pack(fill="x", padx=32, pady=(0, 20))
        self.cards_frame.grid_columnconfigure((0, 1, 2), weight=1)

        self.metric_sales, self.sub_sales = self._create_card(self.cards_frame, 0, "Faturamento Mensal", "R$ 0,00", theme.SUCCESS, "💰", subtitle_text="Vendas e O.S. no mês")
        self.metric_active_os, self.sub_active_os = self._create_card(self.cards_frame, 1, "O.S. em Andamento", "0", theme.INFO, "🛠️", subtitle_text="Veículos na oficina")
        self.metric_low_stock, self.sub_low_stock = self._create_card(self.cards_frame, 2, "Estoque Crítico", "0 itens", theme.DANGER, "⚠️", subtitle_text="Abaixo do estoque mínimo")

        # CHARTS FRAME
        self.charts_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.charts_frame.pack(fill="x", padx=32, pady=(0, 20))
        
        self.sales_chart_card = ctk.CTkFrame(self.charts_frame, **theme.card_frame_kwargs())
        self.sales_chart_card.pack(side="left", fill="both", expand=True, padx=(0, 10))
        ctk.CTkLabel(self.sales_chart_card, text="📊 FATURAMENTO (ÚLTIMOS 7 DIAS)", font=theme.font_heading(14), text_color=theme.PRIMARY).pack(anchor="w", padx=20, pady=(20, 10))
        self.chart_container = ctk.CTkFrame(self.sales_chart_card, fg_color="transparent")
        self.chart_container.pack(fill="both", expand=True, padx=10, pady=10)

        self.cf_chart_card = ctk.CTkFrame(self.charts_frame, **theme.card_frame_kwargs())
        self.cf_chart_card.pack(side="right", fill="both", expand=True, padx=(10, 0))
        ctk.CTkLabel(self.cf_chart_card, text="📈 FLUXO DE CAIXA PROJETADO (30 DIAS)", font=theme.font_heading(14), text_color=theme.WARNING).pack(anchor="w", padx=20, pady=(20, 10))
        self.cf_chart_container = ctk.CTkFrame(self.cf_chart_card, fg_color="transparent")
        self.cf_chart_container.pack(fill="both", expand=True, padx=10, pady=10)

        # BOTTOM TABLES
        bottom = ctk.CTkFrame(self, fg_color="transparent")
        bottom.pack(fill="both", expand=True, padx=32, pady=(0, 32))
        
        left_panel = ctk.CTkFrame(bottom, **theme.card_frame_kwargs())
        left_panel.pack(side="left", fill="both", expand=True, padx=(0, 10))
        ctk.CTkLabel(left_panel, text="💸 CONTAS A PAGAR", font=theme.font_heading(14), text_color=theme.DANGER).pack(anchor="w", padx=20, pady=(20, 10))
        
        from erp_frontend.components.table import TableComponent
        self.tbl_payables = TableComponent(left_panel, ("VENCIMENTO", "FORNECEDOR", "VALOR", "STATUS"))
        self.tbl_payables.pack(fill="both", expand=True, padx=20, pady=(0, 20))
        self.tbl_payables.column("VENCIMENTO", width=100)
        self.tbl_payables.column("FORNECEDOR", width=200, anchor="w")
        self.tbl_payables.column("VALOR", width=120)
        self.tbl_payables.column("STATUS", width=100)

        right_panel = ctk.CTkFrame(bottom, **theme.card_frame_kwargs())
        right_panel.pack(side="right", fill="both", expand=True, padx=(10, 0))
        ctk.CTkLabel(right_panel, text="📋 ÚLTIMAS O.S.", font=theme.font_heading(14), text_color=theme.PRIMARY).pack(anchor="w", padx=20, pady=(20, 10))
        
        self.tbl_os = TableComponent(right_panel, ("ID", "PLACA", "VEÍCULO", "STATUS"))
        self.tbl_os.pack(fill="both", expand=True, padx=20, pady=(0, 20))
        self.tbl_os.column("ID", width=60)
        self.tbl_os.column("PLACA", width=100)
        self.tbl_os.column("VEÍCULO", width=200, anchor="w")
        self.tbl_os.column("STATUS", width=100)

    def _create_card(self, parent, column, label_text, value_text, accent_color, icon, subtitle_text=""):
        card = ctk.CTkFrame(parent, **theme.card_frame_kwargs(border_color=accent_color))
        card.grid(row=0, column=column, sticky="nsew", padx=8, pady=8)
        top = ctk.CTkFrame(card, fg_color="transparent")
        top.pack(fill="x", padx=20, pady=(18, 4))
        text_col = ctk.CTkFrame(top, fg_color="transparent")
        text_col.pack(side="left", fill="x", expand=True)
        label = ctk.CTkLabel(text_col, text=label_text.upper(), font=(theme.FONT_FAMILY, 12, "bold"), text_color=theme.TEXT_MUTED)
        label.pack(anchor="w")
        value = ctk.CTkLabel(text_col, text=value_text, font=theme.font_title(30), text_color=accent_color)
        value.pack(anchor="w", pady=(4, 0))
        icon_lbl = ctk.CTkLabel(top, text=icon, font=(theme.FONT_FAMILY, 26), fg_color=theme.CARD_ALT, text_color=accent_color, corner_radius=theme.RADIUS, width=48, height=48)
        icon_lbl.pack(side="right")
        sub = ctk.CTkLabel(card, text=subtitle_text, font=(theme.FONT_FAMILY, 12, "bold"), text_color=theme.TEXT_MUTED)
        sub.pack(anchor="w", padx=20, pady=(0, 18))
        return value, sub

    def refresh(self):
        conn = get_connection()
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        try:
            # Metrics
            cur.execute("SELECT COALESCE(SUM(total), 0) AS total_sales FROM sales WHERE strftime('%Y-%m', data) = strftime('%Y-%m', 'now')")
            total_sales = cur.fetchone()["total_sales"] or 0
            
            cur.execute("SELECT COALESCE(SUM(total), 0) AS last_sales FROM sales WHERE strftime('%Y-%m', data) = strftime('%Y-%m', 'now', '-1 month')")
            last_sales = cur.fetchone()["last_sales"] or 0
            
            if last_sales > 0:
                var = ((total_sales - last_sales) / last_sales) * 100
                icon = "⬆️" if var >= 0 else "⬇️"
                color = theme.SUCCESS if var >= 0 else theme.DANGER
                self.sub_sales.configure(text=f"{icon} {abs(var):.1f}% vs mês anterior", text_color=color)
            else:
                self.sub_sales.configure(text="Sem dados no mês anterior")
                
            cur.execute("SELECT COUNT(*) AS active_os FROM service_orders WHERE status = 'Aberta' OR status = 'Em Andamento'")
            active_os = cur.fetchone()["active_os"] or 0
            cur.execute("SELECT COUNT(*) AS low_stock FROM products WHERE estoque_atual <= estoque_minimo AND estoque_minimo > 0")
            low_stock = cur.fetchone()["low_stock"] or 0

            self.metric_sales.configure(text=f"R$ {total_sales:.2f}")
            self.metric_active_os.configure(text=str(active_os))
            self.metric_low_stock.configure(text=f"{low_stock} itens")

            # Chart Data
            days = []
            values = []
            for i in range(6, -1, -1):
                d = datetime.now() - timedelta(days=i)
                d_str = d.strftime('%Y-%m-%d')
                cur.execute("SELECT COALESCE(SUM(total), 0) as t FROM sales WHERE date(data) = ?", (d_str,))
                val = cur.fetchone()["t"] or 0
                days.append(d.strftime('%d/%m'))
                values.append(val)
            
            self._render_chart(days, values)
            self._render_cf_chart()

            # Tables
            for row in self.tbl_os.get_children(): self.tbl_os.delete(row)
            cur.execute("SELECT id, placa, veiculo, status FROM service_orders ORDER BY data_abertura DESC LIMIT 5")
            for os_row in cur.fetchall():
                self.tbl_os.insert("", "end", values=(f"#{os_row['id']}", os_row['placa'], os_row['veiculo'], os_row['status'].upper()))

            for row in self.tbl_payables.get_children(): self.tbl_payables.delete(row)
            cur.execute("SELECT ap.due_date, s.razao_social, ap.amount, ap.status FROM accounts_payable ap LEFT JOIN suppliers s ON ap.supplier_id = s.id WHERE ap.status = 'pending' ORDER BY ap.due_date ASC LIMIT 5")
            for pay_row in cur.fetchall():
                try: 
                    dt_obj = datetime.strptime(pay_row['due_date'], "%Y-%m-%d")
                    dt_str = dt_obj.strftime("%d/%m/%Y")
                    status_str = "ATRASADA" if dt_obj.date() < datetime.now().date() else "PENDENTE"
                except: 
                    dt_str = pay_row['due_date']
                    status_str = "PENDENTE"
                self.tbl_payables.insert("", "end", values=(dt_str, pay_row['razao_social'] or 'Comissão Técnico', f"R$ {pay_row['amount']:.2f}", status_str))

        except Exception as e:
            print("Erro no refresh do DB:", e)
        finally:
            conn.close()

    def _render_chart(self, days, values):
        for widget in self.chart_container.winfo_children():
            widget.destroy()

        plt.style.use('dark_background')
        fig, ax = plt.subplots(figsize=(8, 2.5), dpi=100)
        fig.patch.set_facecolor(theme.CARD)
        ax.set_facecolor(theme.CARD)
        
        bars = ax.bar(days, values, color=theme.PRIMARY, alpha=0.8, width=0.5)
        
        ax.spines['top'].set_visible(False)
        ax.spines['right'].set_visible(False)
        ax.spines['left'].set_visible(False)
        ax.spines['bottom'].set_color(theme.SECONDARY)
        ax.tick_params(axis='x', colors=theme.TEXT_MUTED)
        ax.tick_params(axis='y', colors=theme.TEXT_MUTED)
        
        for bar in bars:
            yval = bar.get_height()
            if yval > 0:
                ax.text(bar.get_x() + bar.get_width()/2, yval + (max(values)*0.02), f'R${yval:.0f}', ha='center', va='bottom', color=theme.TEXT, fontsize=9)
        
        canvas = FigureCanvasTkAgg(fig, master=self.chart_container)
        canvas.draw()
        canvas.get_tk_widget().pack(fill="x", expand=True)
        plt.close(fig)

    def _render_cf_chart(self):
        for widget in self.cf_chart_container.winfo_children():
            widget.destroy()

        from erp_backend.services.reports_service import get_cash_flow_projection
        data = get_cash_flow_projection()
        
        # We need to plot a line chart of cumulative cash flow or daily balance
        days = []
        balances = []
        cum_balance = 0
        
        # To make it readable, maybe just take the next 7-14 points
        data = data[:15]

        for row in data:
            dt = datetime.strptime(row['dt'], '%Y-%m-%d').strftime('%d/%m')
            days.append(dt)
            cum_balance += row['saldo_dia']
            balances.append(cum_balance)

        if not days:
            days = ['Hoje']
            balances = [0]

        plt.style.use('dark_background')
        fig, ax = plt.subplots(figsize=(8, 2.5), dpi=100)
        fig.patch.set_facecolor(theme.CARD)
        ax.set_facecolor(theme.CARD)

        ax.plot(days, balances, color=theme.WARNING, marker='o', linewidth=2)
        ax.fill_between(days, balances, alpha=0.2, color=theme.WARNING)

        ax.spines['top'].set_visible(False)
        ax.spines['right'].set_visible(False)
        ax.spines['left'].set_visible(False)
        ax.spines['bottom'].set_color(theme.SECONDARY)
        ax.tick_params(axis='x', colors=theme.TEXT_MUTED)
        ax.tick_params(axis='y', colors=theme.TEXT_MUTED)

        canvas = FigureCanvasTkAgg(fig, master=self.cf_chart_container)
        canvas.draw()
        canvas.get_tk_widget().pack(fill="x", expand=True)
        plt.close(fig)
