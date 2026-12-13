import customtkinter as ctk
from tkinter import messagebox
from erp_frontend.components.table import TableComponent
from erp_backend.services import maintenance_service, notification_service, whatsapp_service
from erp_frontend import theme

class MaintenanceAlertsView(ctk.CTkFrame):
    def __init__(self, master, app_window, **kwargs):
        super().__init__(master, fg_color=theme.BG, **kwargs)
        self.app_window = app_window
        self.setup_ui()
        self.load_data()

    def setup_ui(self):
        from erp_frontend.components import ui
        
        header = ui.PageHeader(self, title="Alertas de Manutenção", subtitle="Monitoramento preventivo da frota dos clientes")
        header.pack(fill="x", padx=theme.SP_6, pady=(theme.SP_5, theme.SP_4))

        btn_notify = ctk.CTkButton(header.actions_frame, text="Notificar Cliente", command=self.notify_customer, height=38, **theme.btn_primary())
        btn_notify.pack(side="left", padx=(0, theme.SP_3))

        btn_refresh = ctk.CTkButton(header.actions_frame, text="Atualizar", command=self.load_data, height=38, **theme.btn_secondary())
        btn_refresh.pack(side="left")

        card = ui.Card(self)
        card.pack(fill="both", expand=True, padx=theme.SP_6, pady=(0, theme.SP_6))

        self.empty_state = ui.EmptyState(card, icon="warning", title="Nenhum alerta de manutenção no momento")

        columns = ("PLACA", "VEÍCULO", "CLIENTE", "TIPO DE REVISÃO", "KM ATUAL", "KM ÚLTIMA", "STATUS")
        self.table = TableComponent(card, columns)
        self.table.column("PLACA", width=100)
        self.table.column("VEÍCULO", width=200, anchor="w")
        self.table.column("CLIENTE", width=250, anchor="w")
        self.table.column("TIPO DE REVISÃO", width=180)
        self.table.column("KM ATUAL", width=100)
        self.table.column("KM ÚLTIMA", width=100)
        self.table.column("STATUS", width=150)
        self.table.pack(fill="both", expand=True, padx=theme.SP_5, pady=theme.SP_5)
        self.table.tag_configure("due", foreground=theme.BADGE_DANGER_FG, font=theme.font_bold(12))

    def load_data(self):
        for item in self.table.get_children():
            self.table.delete(item)

        alerts = maintenance_service.get_maintenance_alerts()
        if not alerts:
            self.table.pack_forget()
            self.empty_state.pack(fill="both", expand=True, pady=40)
            return
            
        self.empty_state.pack_forget()
        self.table.pack(fill="both", expand=True, padx=15, pady=15)
        for i, row in enumerate(alerts):
            km_diff = (row['current_km'] or 0) - (row['km_at_last_change'] or 0)
            self.table.insert("", "end", iid=f"{row['vehicle_id']}_{i}", values=(
                row['plate'],
                row['model'] or "--",
                row['customer_name'],
                row['alert_type'],
                row['current_km'] or "N/A",
                row['km_at_last_change'] or "NUNCA",
                f"PASSOU DE {km_diff - row['interval_km']} KM" if km_diff > row['interval_km'] else f"VENCE EM {row['interval_km'] - km_diff} KM"
            ), tags=("due",) if km_diff >= row['interval_km'] else ())

    def notify_customer(self):
        selected = self.table.selection()
        if not selected:
            messagebox.showwarning("Aviso", "Selecione um veículo para notificar o cliente.")
            return

        iid = selected[0]
        vehicle_id = int(iid.split('_')[0])
        alert_idx = int(iid.split('_')[1])
        
        alerts = maintenance_service.get_maintenance_alerts()
        alert_data = alerts[alert_idx]

        if not alert_data or not alert_data['customer_phone']:
            messagebox.showerror("Erro", "Cliente não possui um número de telefone cadastrado.")
            return

        if messagebox.askyesno("Confirmar Envio", f"Enviar alerta de manutenção via WhatsApp para {alert_data['customer_name']}?"):
            try:
                whatsapp_service.send_maintenance_alert_whatsapp(
                    telefone=alert_data['customer_phone'],
                    customer_name=alert_data['customer_name'],
                    vehicle_plate=alert_data['plate'],
                    vehicle_model=alert_data['model'],
                    alert_type=alert_data['alert_type']
                )
                km_last = alert_data.get('km_at_last_change') or 0
                phone_norm = whatsapp_service.normalize_phone(alert_data['customer_phone'])
                msg = whatsapp_service.build_maintenance_message(
                    alert_data['customer_name'],
                    alert_data['plate'],
                    alert_data['model'],
                    alert_data['alert_type'],
                )
                notification_service.mark_sent_by_ref(
                    f"maintenance_{km_last}",
                    vehicle_id,
                    telefone=phone_norm,
                    mensagem=msg,
                    cliente_nome=alert_data['customer_name'],
                )
            except ValueError as e:
                messagebox.showerror("Erro", str(e))
            except Exception as e:
                messagebox.showerror("Erro", f"Falha ao tentar abrir o WhatsApp.\n\nDetalhes: {e}")
