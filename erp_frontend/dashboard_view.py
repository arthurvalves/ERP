import customtkinter as ctk
import sqlite3
from datetime import datetime, timedelta
import logging

logger = logging.getLogger(__name__)

from erp_backend.utils.db import get_connection
from erp_backend.services import maintenance_service
from erp_frontend import theme
from erp_frontend.components import ui
from erp_frontend.components.table import TableComponent


def _format_brl(value: float) -> str:
    return f"R$ {value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


class DashboardView(ctk.CTkFrame):
    def __init__(self, master, app_window, **kwargs):
        super().__init__(master, fg_color=theme.BG, corner_radius=0, **kwargs)
        self.app_window = app_window
        self.setup_ui()
        self.refresh()

    def setup_ui(self):
        self.scroll = ui.FastScrollFrame(self, bg=theme.BG)
        self.scroll.pack(fill="both", expand=True)

        body = ctk.CTkFrame(self.scroll.inner, fg_color=theme.BG, corner_radius=0)
        body.pack(fill="both", expand=True, padx=theme.SP_6, pady=theme.SP_5)

        # --- CABEÇALHO ---
        header = ui.PageHeader(
            body,
            title="Dashboard",
            subtitle="Visão geral do autocenter",
        )
        header.pack(fill="x", pady=(0, theme.SP_5))

        refresh_btn = ctk.CTkButton(
            header.actions_frame,
            text="Atualizar",
            width=124,
            height=38,
            command=self.refresh,
            **theme.btn_primary(),
        )
        refresh_btn.pack(side="right")

        # --- 3 STAT CARDS ---
        self.cards_frame = ctk.CTkFrame(body, fg_color="transparent")
        self.cards_frame.pack(fill="x", pady=(0, theme.SP_4))
        self.cards_frame.grid_columnconfigure((0, 1, 2), weight=1, uniform="stat")

        self.card_sales = ui.StatCard(
            self.cards_frame,
            title="FATURAMENTO MENSAL",
            value="R$ 0,00",
            icon="trending-up",
            subtitle="Vendas do mês atual",
            accent_color=theme.SUCCESS,
        )
        self.card_sales.grid(row=0, column=0, sticky="nsew", padx=(0, theme.SP_3))

        self.card_active_os = ui.StatCard(
            self.cards_frame,
            title="O.S. EM ANDAMENTO",
            value="0",
            icon="wrench",
            subtitle="Veículos na oficina",
            accent_color=theme.INFO,
        )
        self.card_active_os.grid(row=0, column=1, sticky="nsew", padx=theme.SP_2)

        self.card_low_stock = ui.StatCard(
            self.cards_frame,
            title="ESTOQUE CRÍTICO",
            value="0 itens",
            icon="warning",
            subtitle="Abaixo do mínimo",
            accent_color=theme.DANGER,
        )
        self.card_low_stock.grid(row=0, column=2, sticky="nsew", padx=(theme.SP_3, 0))

        self.metric_sales = self.card_sales.lbl_value
        self.sub_sales = self.card_sales.lbl_subtitle
        self.metric_active_os = self.card_active_os.lbl_value
        self.sub_active_os = self.card_active_os.lbl_subtitle
        self.metric_low_stock = self.card_low_stock.lbl_value
        self.sub_low_stock = self.card_low_stock.lbl_subtitle

        # --- CENTRAL DE NOTIFICAÇÕES (banner clicável) ---
        self.notif_banner = ui.Card(
            body,
            border_color=theme.PRIMARY,
            fg_color=theme.CARD_ALT,
        )
        self.notif_banner.pack(fill="x", pady=(0, theme.SP_4))
        self.notif_banner.configure(cursor="hand2")

        notif_inner = ctk.CTkFrame(self.notif_banner, fg_color="transparent")
        notif_inner.pack(fill="x", padx=theme.SP_5, pady=theme.SP_3)

        notif_text_col = ctk.CTkFrame(notif_inner, fg_color="transparent")
        notif_text_col.pack(side="left", fill="x", expand=True)

        lbl_notif_title = ctk.CTkLabel(
            notif_text_col,
            text="CENTRAL DE NOTIFICAÇÕES",
            font=theme.font_bold(13),
            text_color=theme.TEXT,
            anchor="w",
        )
        lbl_notif_title.pack(anchor="w")

        self.lbl_notif_summary = ctk.CTkLabel(
            notif_text_col,
            text="Carregando...",
            font=theme.font_body(12),
            text_color=theme.PRIMARY,
            anchor="w",
        )
        self.lbl_notif_summary.pack(anchor="w", pady=(2, 0))
        self.notif_subtitle = self.lbl_notif_summary

        btn_open_notif = ctk.CTkButton(
            notif_inner,
            text="ABRIR →",
            width=90,
            height=32,
            command=self._open_notification_center,
            **theme.btn_ghost(
                text_color=theme.PRIMARY,
                font=theme.font_bold(12),
                hover_color=theme.CARD,
            ),
        )
        btn_open_notif.pack(side="right", padx=(theme.SP_3, 0))

        for widget in (
            self.notif_banner,
            notif_inner,
            notif_text_col,
            lbl_notif_title,
            self.lbl_notif_summary,
        ):
            widget.bind("<Button-1>", lambda e: self._open_notification_center())
            widget.configure(cursor="hand2")

        # --- GRÁFICOS (2 COLUNAS) ---
        self.charts_frame = ctk.CTkFrame(body, fg_color="transparent")
        self.charts_frame.pack(fill="x", pady=(0, theme.SP_4))
        self.charts_frame.grid_columnconfigure((0, 1), weight=1, uniform="charts")

        self.sales_chart_card = ui.Card(self.charts_frame)
        self.sales_chart_card.grid(row=0, column=0, sticky="nsew", padx=(0, theme.SP_2))
        ctk.CTkLabel(
            self.sales_chart_card,
            text="FATURAMENTO · 7 DIAS",
            font=theme.font_bold(12),
            text_color=theme.PRIMARY,
            anchor="w",
        ).pack(anchor="w", padx=theme.SP_5, pady=(theme.SP_4, theme.SP_2))
        self.chart_container = ctk.CTkFrame(
            self.sales_chart_card, fg_color=theme.CARD, height=180
        )
        self.chart_container.pack(
            fill="both", expand=True, padx=theme.SP_3, pady=(0, theme.SP_3)
        )
        self.chart_container.pack_propagate(False)

        self.cf_chart_card = ui.Card(self.charts_frame)
        self.cf_chart_card.grid(row=0, column=1, sticky="nsew", padx=(theme.SP_2, 0))
        ctk.CTkLabel(
            self.cf_chart_card,
            text="FLUXO DE CAIXA · 7 DIAS",
            font=theme.font_bold(12),
            text_color=theme.PRIMARY,
            anchor="w",
        ).pack(anchor="w", padx=theme.SP_5, pady=(theme.SP_4, theme.SP_2))
        self.cf_chart_container = ctk.CTkFrame(
            self.cf_chart_card, fg_color=theme.CARD, height=180
        )
        self.cf_chart_container.pack(
            fill="both", expand=True, padx=theme.SP_3, pady=(0, theme.SP_3)
        )
        self.cf_chart_container.pack_propagate(False)

        # --- TABELAS INFERIORES (ÚLTIMAS O.S. + CONTAS A PAGAR) ---
        bottom = ctk.CTkFrame(body, fg_color="transparent")
        bottom.pack(fill="both", expand=True, pady=(0, theme.SP_3))
        bottom.grid_columnconfigure((0, 1), weight=1, uniform="tables")

        os_panel = ui.Card(bottom, height=250)
        os_panel.grid(row=0, column=0, sticky="nsew", padx=(0, theme.SP_2))
        os_panel.pack_propagate(False)
        ctk.CTkLabel(
            os_panel,
            text="ÚLTIMAS O.S.",
            font=theme.font_bold(12),
            text_color=theme.PRIMARY,
            anchor="w",
        ).pack(anchor="w", padx=theme.SP_5, pady=(theme.SP_4, theme.SP_2))

        self._os_tbl_wrap = ctk.CTkFrame(os_panel, fg_color="transparent")
        self._os_tbl_wrap.pack(fill="both", expand=True, padx=theme.SP_4, pady=(0, theme.SP_4))

        self.tbl_os = TableComponent(self._os_tbl_wrap, ("OS", "PLACA", "VEÍCULO", "STATUS"))
        self.tbl_os.pack(fill="both", expand=True)
        self.tbl_os.column("OS", width=65, anchor="center")
        self.tbl_os.column("PLACA", width=95, anchor="center")
        self.tbl_os.column("VEÍCULO", width=180, anchor="w")
        self.tbl_os.column("STATUS", width=110, anchor="center")

        self._os_empty = ui.EmptyState(
            self._os_tbl_wrap,
            icon="wrench",
            title="Nenhuma O.S. registrada",
            subtitle="As últimas ordens de serviço aparecerão aqui.",
            compact=True,
        )

        pay_panel = ui.Card(bottom, height=250)
        pay_panel.grid(row=0, column=1, sticky="nsew", padx=(theme.SP_2, 0))
        pay_panel.pack_propagate(False)
        ctk.CTkLabel(
            pay_panel,
            text="CONTAS A PAGAR (PRÓXIMAS)",
            font=theme.font_bold(12),
            text_color=theme.DANGER,
            anchor="w",
        ).pack(anchor="w", padx=theme.SP_5, pady=(theme.SP_4, theme.SP_2))

        self._pay_tbl_wrap = ctk.CTkFrame(pay_panel, fg_color="transparent")
        self._pay_tbl_wrap.pack(fill="both", expand=True, padx=theme.SP_4, pady=(0, theme.SP_4))

        self.tbl_payables = TableComponent(
            self._pay_tbl_wrap, ("VENCIMENTO", "FORNECEDOR", "VALOR", "STATUS")
        )
        self.tbl_payables.pack(fill="both", expand=True)
        self.tbl_payables.column("VENCIMENTO", width=95, anchor="center")
        self.tbl_payables.column("FORNECEDOR", width=170, anchor="w")
        self.tbl_payables.column("VALOR", width=105, anchor="e")
        self.tbl_payables.column("STATUS", width=95, anchor="center")

        self._pay_empty = ui.EmptyState(
            self._pay_tbl_wrap,
            icon="money",
            title="Nenhuma conta a pagar",
            subtitle="Sem contas pendentes cadastradas no momento.",
            compact=True,
        )

    def refresh(self):
        conn = get_connection()
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        try:
            # Métricas
            cur.execute(
                "SELECT COALESCE(SUM(total), 0) AS total_sales FROM sales "
                "WHERE strftime('%Y-%m', data, 'localtime') = strftime('%Y-%m', 'now', 'localtime')"
            )
            total_sales = cur.fetchone()["total_sales"] or 0

            cur.execute(
                "SELECT COALESCE(SUM(total), 0) AS last_sales FROM sales "
                "WHERE strftime('%Y-%m', data, 'localtime') = strftime('%Y-%m', 'now', 'localtime', 'start of month', '-1 month')"
            )
            last_sales = cur.fetchone()["last_sales"] or 0

            if last_sales > 0:
                var = ((total_sales - last_sales) / last_sales) * 100
                arrow = "▲" if var >= 0 else "▼"
                color = theme.SUCCESS if var >= 0 else theme.DANGER
                pct_str = f"{abs(var):.1f}%".replace(".", ",")
                self.sub_sales.configure(
                    text=f"{arrow} {pct_str} vs mês anterior", text_color=color
                )
            else:
                self.sub_sales.configure(
                    text="Vendas do mês atual", text_color=theme.TEXT_MUTED
                )

            cur.execute(
                "SELECT COUNT(*) AS active_os FROM service_orders "
                "WHERE status = 'Aberta' OR status = 'Em Andamento'"
            )
            active_os = cur.fetchone()["active_os"] or 0

            cur.execute(
                "SELECT COUNT(*) AS low_stock FROM products "
                "WHERE estoque_atual <= estoque_minimo AND estoque_minimo > 0"
            )
            low_stock = cur.fetchone()["low_stock"] or 0

            self.metric_sales.configure(text=_format_brl(total_sales))
            self.metric_active_os.configure(text=str(active_os))
            self.metric_low_stock.configure(text=f"{low_stock} itens")

            # Dados dos gráficos
            days = []
            values = []
            for i in range(6, -1, -1):
                d = datetime.now() - timedelta(days=i)
                d_str = d.strftime("%Y-%m-%d")
                cur.execute(
                    "SELECT COALESCE(SUM(total), 0) as t FROM sales WHERE date(data, 'localtime') = ?",
                    (d_str,),
                )
                val = cur.fetchone()["t"] or 0
                days.append(d.strftime("%d/%m"))
                values.append(val)

            self._render_chart(days, values)
            self._render_cf_chart(conn=conn)

            # Tabelas
            for row in self.tbl_os.get_children():
                self.tbl_os.delete(row)
            cur.execute(
                """
                SELECT so.id, v.plate, v.brand || ' ' || v.model as veiculo, so.status
                FROM service_orders so
                LEFT JOIN vehicles v ON so.vehicle_id = v.id
                ORDER BY so.data_abertura DESC LIMIT 5
                """
            )
            os_rows = cur.fetchall()
            if os_rows:
                self._os_empty.pack_forget()
                if self.tbl_os.winfo_manager() != "pack":
                    self.tbl_os.pack(fill="both", expand=True)
                for os_row in os_rows:
                    self.tbl_os.insert(
                        "",
                        "end",
                        values=(
                            f"#{os_row['id']:05d}" if isinstance(os_row["id"], int) else f"#{os_row['id']}",
                            os_row["plate"] or "--",
                            os_row["veiculo"] or "--",
                            (os_row["status"] or "").upper(),
                        ),
                    )
            else:
                self.tbl_os.pack_forget()
                if self._os_empty.winfo_manager() != "pack":
                    self._os_empty.pack(fill="both", expand=True)

            for row in self.tbl_payables.get_children():
                self.tbl_payables.delete(row)
            cur.execute(
                "SELECT ap.due_date, s.razao_social, ap.amount, ap.status "
                "FROM accounts_payable ap LEFT JOIN suppliers s ON ap.supplier_id = s.id "
                "WHERE ap.status = 'pending' ORDER BY ap.due_date ASC LIMIT 5"
            )
            pay_rows = cur.fetchall()
            if pay_rows:
                self._pay_empty.pack_forget()
                if self.tbl_payables.winfo_manager() != "pack":
                    self.tbl_payables.pack(fill="both", expand=True)
                for pay_row in pay_rows:
                    try:
                        dt_obj = datetime.strptime(pay_row["due_date"], "%Y-%m-%d")
                        dt_str = dt_obj.strftime("%d/%m/%Y")
                        status_str = (
                            "ATRASADA" if dt_obj.date() < datetime.now().date() else "PENDENTE"
                        )
                    except (ValueError, TypeError) as e:
                        logger.warning("Data de vencimento inválida %r: %s", pay_row["due_date"], e)
                        dt_str = pay_row["due_date"]
                        status_str = "PENDENTE"
                    self.tbl_payables.insert(
                        "",
                        "end",
                        values=(
                            dt_str,
                            pay_row["razao_social"] or "Comissão Técnico",
                            _format_brl(pay_row["amount"] or 0),
                            status_str,
                        ),
                    )
            else:
                self.tbl_payables.pack_forget()
                if self._pay_empty.winfo_manager() != "pack":
                    self._pay_empty.pack(fill="both", expand=True)

            # Central de Notificações
            cur.execute(
                "SELECT COUNT(*) AS cnt FROM accounts_receivable "
                "WHERE status = 'pending' AND due_date <= date('now', 'localtime', '+7 days')"
            )
            parcelas_count = cur.fetchone()["cnt"] or 0

            try:
                manut_alerts = maintenance_service.get_maintenance_alerts()
                manut_count = sum(
                    1
                    for a in manut_alerts
                    if ((a["current_km"] or 0) - (a["km_at_last_change"] or 0)) >= a["interval_km"]
                )
            except Exception as e:
                logger.exception("Erro ao obter alertas de manutenção: %s", e)
                manut_count = 0

            total_notifs = parcelas_count + manut_count
            if total_notifs > 0:
                parts = []
                if parcelas_count > 0:
                    parts.append(f"{parcelas_count} parcela(s) vencendo em até 7 dias")
                if manut_count > 0:
                    parts.append(f"{manut_count} revisão(ões) pendente(s)")
                self.lbl_notif_summary.configure(
                    text=" · ".join(parts), text_color=theme.PRIMARY
                )
            else:
                self.lbl_notif_summary.configure(
                    text="Nenhuma pendência no momento", text_color=theme.TEXT_MUTED
                )

        except Exception as e:
            logger.exception("Erro no refresh do DB: %s", e)
        finally:
            conn.close()

    def _open_notification_center(self):
        from erp_frontend.modals.notification_center_modal import NotificationCenterModal
        NotificationCenterModal(self.winfo_toplevel())

    def _render_chart(self, days, values):
        for widget in self.chart_container.winfo_children():
            widget.destroy()
        data_dict = dict(zip(days, values))
        chart = ui.BarChart(
            self.chart_container,
            data=data_dict,
            bg_color=theme.CARD,
            height=180,
        )
        chart.pack(fill="both", expand=True)

    def _render_cf_chart(self, conn=None):
        for widget in self.cf_chart_container.winfo_children():
            widget.destroy()

        close_conn = False
        try:
            if conn is None:
                conn = get_connection()
                close_conn = True
            cur = conn.cursor()

            days = []
            values = []
            for i in range(7):
                d = datetime.now() + timedelta(days=i)
                d_str = d.strftime("%Y-%m-%d")

                cur.execute(
                    "SELECT COALESCE(SUM(amount), 0) as r FROM accounts_receivable "
                    "WHERE status='pending' AND due_date=?",
                    (d_str,),
                )
                recv = cur.fetchone()["r"] or 0

                cur.execute(
                    "SELECT COALESCE(SUM(amount), 0) as p FROM accounts_payable "
                    "WHERE status='pending' AND due_date=?",
                    (d_str,),
                )
                pay = cur.fetchone()["p"] or 0

                days.append(d.strftime("%d/%m"))
                values.append(recv - pay)

            data_dict = dict(zip(days, values))
            chart = ui.BarChart(
                self.cf_chart_container,
                data=data_dict,
                bg_color=theme.CARD,
                height=180,
            )
            chart.pack(fill="both", expand=True)

        except Exception as e:
            logger.exception("Erro CF chart: %s", e)
        finally:
            if close_conn and conn is not None:
                conn.close()
