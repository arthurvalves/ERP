import customtkinter as ctk
import sqlite3
from datetime import datetime, timedelta
from erp_backend.utils.db import get_connection
from erp_backend.services import maintenance_service, whatsapp_service, finance_service
from erp_frontend import theme
from erp_frontend.components import ui_effects
from erp_frontend.components.table import TableComponent


class NotificationCenterModal(ctk.CTkToplevel):
    """Tela secundária: lista detalhada de parcelas a vencer e revisões pendentes,
    com botão de WhatsApp em cada linha."""

    def __init__(self, master):
        super().__init__(master)
        self.configure(fg_color=theme.BG)
        self.withdraw()
        self.title("Central de Notificações")
        self.transient(master)
        self.grab_set()

        self._setup_ui()
        self._load_all()
        self.bind("<Escape>", lambda e: self._close())
        self._show_window()

    def _show_window(self):
        w, h = theme.get_responsive_modal_size(self, "XL")
        ui_effects.show_modal(self, w, h)

    def _close(self):
        ui_effects.fade_out_and_destroy(self)

    # ── UI ──────────────────────────────────────────────
    def _setup_ui(self):
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=20, pady=(20, 0))
        ctk.CTkLabel(header, text="📬  Central de Notificações",
                     font=theme.font_title(24), text_color=theme.TEXT).pack(side="left")
        ctk.CTkButton(header, text="FECHAR", command=self._close,
                      **theme.btn_secondary()).pack(side="right")

        self.tabview = ctk.CTkTabview(
            self,
            fg_color=theme.CARD,
            corner_radius=theme.RADIUS_CARD,
            border_width=1,
            border_color=theme.BORDER_SUBTLE,
            segmented_button_fg_color=theme.CARD_ALT,
            segmented_button_selected_color=theme.PRIMARY,
            segmented_button_selected_hover_color=theme.PRIMARY_HOVER,
            segmented_button_unselected_color=theme.SECONDARY,
            segmented_button_unselected_hover_color=theme.CARD_HOVER,
        )
        self.tabview.pack(fill="both", expand=True, padx=theme.SP_5, pady=theme.SP_5)

        # ── Aba 1: Parcelas ──
        tab_parcelas = self.tabview.add("💳  Parcelas a Vencer")

        cols_p = ("CLIENTE", "TELEFONE", "PARCELA", "VENCIMENTO", "VALOR", "DIAS")
        self.tbl_parcelas = TableComponent(tab_parcelas, cols_p)
        self.tbl_parcelas.column("CLIENTE", width=250, anchor="w")
        self.tbl_parcelas.column("TELEFONE", width=150)
        self.tbl_parcelas.column("PARCELA", width=100)
        self.tbl_parcelas.column("VENCIMENTO", width=120)
        self.tbl_parcelas.column("VALOR", width=120)
        self.tbl_parcelas.column("DIAS", width=120)
        self.tbl_parcelas.tag_configure("atrasada", foreground=theme.BADGE_DANGER_FG)
        self.tbl_parcelas.tag_configure("hoje", foreground=theme.BADGE_WARNING_FG)
        self.tbl_parcelas.tag_configure("proxima", foreground=theme.BADGE_SUCCESS_FG)
        self.tbl_parcelas.pack(fill="both", expand=True, padx=10, pady=(10, 5))

        btn_frame_p = ctk.CTkFrame(tab_parcelas, fg_color="transparent")
        btn_frame_p.pack(fill="x", padx=10, pady=(5, 10))
        ctk.CTkButton(btn_frame_p, text="📲  Enviar WhatsApp (Parcela selecionada)",
                      command=self._send_parcela_whatsapp,
                      height=42, **theme.btn_success(font=theme.font_bold(14))
                      ).pack(side="left", padx=5)

        # ── Aba 2: Manutenções ──
        tab_manut = self.tabview.add("🔧  Revisões Pendentes")

        cols_m = ("CLIENTE", "TELEFONE", "PLACA", "VEÍCULO", "TIPO", "STATUS")
        self.tbl_manut = TableComponent(tab_manut, cols_m)
        self.tbl_manut.column("CLIENTE", width=200, anchor="w")
        self.tbl_manut.column("TELEFONE", width=150)
        self.tbl_manut.column("PLACA", width=100)
        self.tbl_manut.column("VEÍCULO", width=200, anchor="w")
        self.tbl_manut.column("TIPO", width=180)
        self.tbl_manut.column("STATUS", width=180)
        self.tbl_manut.tag_configure("vencida", foreground=theme.BADGE_DANGER_FG)
        self.tbl_manut.pack(fill="both", expand=True, padx=10, pady=(10, 5))

        btn_frame_m = ctk.CTkFrame(tab_manut, fg_color="transparent")
        btn_frame_m.pack(fill="x", padx=10, pady=(5, 10))
        ctk.CTkButton(btn_frame_m, text="📲  Enviar WhatsApp (Revisão selecionada)",
                      command=self._send_manut_whatsapp,
                      height=42, **theme.btn_success(font=theme.font_bold(14))
                      ).pack(side="left", padx=5)

    # ── DATA ────────────────────────────────────────────
    def _load_all(self):
        self._load_parcelas()
        self._load_manutencoes()

    def _load_parcelas(self):
        for item in self.tbl_parcelas.get_children():
            self.tbl_parcelas.delete(item)

        self._parcelas_data = []
        conn = get_connection()
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        try:
            cur.execute('''
                SELECT ar.id, ar.amount, ar.installment_number, ar.total_installments,
                       ar.due_date, c.nome_razao_social, c.telefone
                FROM accounts_receivable ar
                JOIN customers c ON ar.customer_id = c.id
                WHERE ar.status = 'pending'
                ORDER BY ar.due_date ASC
                LIMIT 100
            ''')
            today = datetime.now().date()
            for row in cur.fetchall():
                r = dict(row)
                self._parcelas_data.append(r)
                try:
                    dt = datetime.strptime(r['due_date'], '%Y-%m-%d').date()
                    dt_str = dt.strftime('%d/%m/%Y')
                    diff = (dt - today).days
                    if diff < 0:
                        tag = "atrasada"
                        dias_str = f"🔴 ATRASADA {abs(diff)}d"
                    elif diff == 0:
                        tag = "hoje"
                        dias_str = "🟡 VENCE HOJE"
                    elif diff <= 7:
                        tag = "proxima"
                        dias_str = f"🟢 em {diff} dia(s)"
                    else:
                        tag = ""
                        dias_str = f"em {diff} dias"
                except:
                    dt_str = r['due_date']
                    dias_str = "--"
                    tag = ""

                self.tbl_parcelas.insert("", "end", iid=str(len(self._parcelas_data) - 1), values=(
                    r['nome_razao_social'],
                    r['telefone'] or "SEM TELEFONE",
                    f"{r['installment_number']}/{r['total_installments']}",
                    dt_str,
                    f"R$ {r['amount']:.2f}",
                    dias_str
                ), tags=(tag,) if tag else ())
        finally:
            conn.close()

    def _load_manutencoes(self):
        for item in self.tbl_manut.get_children():
            self.tbl_manut.delete(item)

        self._manut_data = []
        try:
            alerts = maintenance_service.get_maintenance_alerts()
        except:
            alerts = []

        for alert in alerts:
            km_diff = (alert['current_km'] or 0) - (alert['km_at_last_change'] or 0)
            vencida = km_diff >= alert['interval_km']
            if vencida:
                status_str = f"🔴 PASSOU {km_diff - alert['interval_km']} KM"
                tag = "vencida"
            else:
                status_str = f"🟢 Faltam {alert['interval_km'] - km_diff} KM"
                tag = ""

            self._manut_data.append(alert)
            self.tbl_manut.insert("", "end", iid=str(len(self._manut_data) - 1), values=(
                alert['customer_name'],
                alert['customer_phone'] or "SEM TELEFONE",
                alert['plate'],
                alert['model'] or "--",
                alert.get('alert_type', 'Revisão'),
                status_str
            ), tags=(tag,) if tag else ())

    # ── WHATSAPP ────────────────────────────────────────
    def _send_parcela_whatsapp(self):
        selected = self.tbl_parcelas.selection()
        if not selected:
            ui_effects.show_toast(self, "Selecione uma parcela primeiro.", "warning")
            return

        idx = int(selected[0])
        r = self._parcelas_data[idx]

        if not r['telefone']:
            ui_effects.show_toast(self, "Cliente sem telefone cadastrado.", "error")
            return

        try:
            due_date_obj = datetime.strptime(r['due_date'], '%Y-%m-%d')
            whatsapp_service.send_installment_due_date_whatsapp(
                telefone=r['telefone'],
                customer_name=r['nome_razao_social'],
                due_date=due_date_obj,
                amount=r['amount'],
                installment_str=f"{r['installment_number']}/{r['total_installments']}"
            )
            ui_effects.show_toast(self, f"WhatsApp aberto para {r['nome_razao_social'].split(' ')[0]}!", "success")
        except Exception as e:
            ui_effects.show_toast(self, f"Erro: {e}", "error")

    def _send_manut_whatsapp(self):
        selected = self.tbl_manut.selection()
        if not selected:
            ui_effects.show_toast(self, "Selecione uma revisão primeiro.", "warning")
            return

        idx = int(selected[0])
        alert = self._manut_data[idx]

        if not alert['customer_phone']:
            ui_effects.show_toast(self, "Cliente sem telefone cadastrado.", "error")
            return

        try:
            whatsapp_service.send_maintenance_alert_whatsapp(
                telefone=alert['customer_phone'],
                customer_name=alert['customer_name'],
                vehicle_plate=alert['plate'],
                vehicle_model=alert['model'],
                alert_type=alert.get('alert_type', 'revisão periódica')
            )
            ui_effects.show_toast(self, f"WhatsApp aberto para {alert['customer_name'].split(' ')[0]}!", "success")
        except Exception as e:
            ui_effects.show_toast(self, f"Erro: {e}", "error")
