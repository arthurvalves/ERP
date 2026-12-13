import customtkinter as ctk
from datetime import datetime, timedelta
from erp_backend.services import schedule_service
from erp_frontend.os_view import OSModal
from erp_frontend import theme

class ScheduleView(ctk.CTkFrame):
    def __init__(self, master, app_window, **kwargs):
        super().__init__(master, fg_color=theme.BG, **kwargs)
        self.app_window = app_window
        self.current_date = datetime.today()
        self.setup_ui()
        self.load_schedule()

    def setup_ui(self):
        from erp_frontend.components import ui
        
        self.header = ui.PageHeader(self, title="Agenda da Oficina", subtitle="Agendamentos da semana")
        self.header.pack(fill="x", padx=theme.SP_6, pady=(theme.SP_5, theme.SP_4))

        btn_prev = ctk.CTkButton(self.header.actions_frame, text="<< Anterior", command=self.prev_week, height=36, **theme.btn_secondary())
        btn_prev.pack(side="left", padx=(0, theme.SP_2))

        self.week_label = ctk.CTkLabel(self.header.actions_frame, text="", font=theme.font_heading(14), text_color=theme.TEXT)
        self.week_label.pack(side="left", padx=theme.SP_3)

        btn_next = ctk.CTkButton(self.header.actions_frame, text="Próxima >>", command=self.next_week, height=36, **theme.btn_secondary())
        btn_next.pack(side="left", padx=(theme.SP_2, 0))

        self.schedule_container = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.schedule_container.pack(fill="both", expand=True, padx=theme.SP_6, pady=(0, theme.SP_6))

    def load_schedule(self):
        for widget in self.schedule_container.winfo_children():
            widget.destroy()

        start_of_week = self.current_date - timedelta(days=self.current_date.weekday())
        end_of_week = start_of_week + timedelta(days=6)
        self.week_label.configure(text=f"Semana de {start_of_week.strftime('%d/%m')} a {end_of_week.strftime('%d/%m/%Y')}")

        scheduled_orders = schedule_service.get_scheduled_orders_for_period(start_of_week, end_of_week)

        days_translation = {
            "MONDAY": "SEGUNDA-FEIRA",
            "TUESDAY": "TERÇA-FEIRA",
            "WEDNESDAY": "QUARTA-FEIRA",
            "THURSDAY": "QUINTA-FEIRA",
            "FRIDAY": "SEXTA-FEIRA",
            "SATURDAY": "SÁBADO",
            "SUNDAY": "DOMINGO"
        }

        days_of_week = [(start_of_week + timedelta(days=i)) for i in range(7)]
        today_date = datetime.today().date()
        
        for i, day in enumerate(days_of_week):
            d_date = day.date()
            if d_date == today_date:
                bg_color = theme.CARD
                border_color = theme.PRIMARY
                txt_color = theme.PRIMARY
            elif d_date < today_date:
                bg_color = theme.CARD_ALT
                border_color = theme.BORDER_SUBTLE
                txt_color = theme.TEXT_MUTED
            else:
                bg_color = theme.CARD
                border_color = theme.BORDER_SUBTLE
                txt_color = theme.TEXT

            day_frame = ctk.CTkFrame(
                self.schedule_container,
                fg_color=bg_color,
                corner_radius=theme.RADIUS_CARD,
                border_width=1,
                border_color=border_color,
            )
            day_frame.grid(row=0, column=i, sticky="nsew", padx=theme.SP_1, pady=theme.SP_1)
            self.schedule_container.grid_columnconfigure(i, weight=1)

            day_in_english = day.strftime("%A").upper()
            day_str = days_translation.get(day_in_english, day_in_english)
            date_str = day.strftime("%d/%m")
            ctk.CTkLabel(day_frame, text=f"{day_str}\n{date_str}", font=theme.font_bold(14), text_color=txt_color).pack(fill="x", pady=5)

            orders_for_day = [
                order for order in scheduled_orders
                if datetime.strptime(order['scheduled_start_time'], '%Y-%m-%d %H:%M:%S').date() == day.date()
            ]

            if not orders_for_day:
                ctk.CTkLabel(day_frame, text="Nenhum agendamento", text_color=theme.TEXT_MUTED).pack(pady=20)
            else:
                for order in orders_for_day:
                    self.create_os_card(day_frame, order)

    def create_os_card(self, parent_frame, order_data):
        start_time = datetime.strptime(order_data['scheduled_start_time'], '%Y-%m-%d %H:%M:%S').strftime('%H:%M')

        card_color = theme.BADGE_INFO_BG
        border_color = theme.INFO
        accent_fg = theme.BADGE_INFO_FG
        if order_data['status'] == 'Concluída':
            card_color = theme.BADGE_SUCCESS_BG
            border_color = theme.SUCCESS
            accent_fg = theme.BADGE_SUCCESS_FG
        elif order_data['status'] == 'Cancelada':
            card_color = theme.CARD_ALT
            border_color = theme.SECONDARY
            accent_fg = theme.TEXT_MUTED

        card = ctk.CTkFrame(
            parent_frame,
            fg_color=card_color,
            corner_radius=theme.RADIUS,
            border_width=1,
            border_color=border_color,
        )
        card.pack(fill="x", padx=theme.SP_2, pady=theme.SP_1)

        time_label = ctk.CTkLabel(card, text=start_time, font=theme.font_bold(15), text_color=accent_fg)
        time_label.pack(anchor="w", padx=10, pady=(6, 0))

        plate_label = ctk.CTkLabel(card, text=f"Placa: {order_data['plate']}", font=theme.font_bold(13), text_color=theme.TEXT)
        plate_label.pack(anchor="w", padx=10)

        customer_label = ctk.CTkLabel(card, text=f"Cliente: {order_data['nome_razao_social'][:15]}...", font=theme.font_body(12), text_color=theme.TEXT_MUTED)
        customer_label.pack(anchor="w", padx=10, pady=(0, 6))

        card.bind("<Button-1>", lambda e, oid=order_data['id']: self.open_os(oid))
        time_label.bind("<Button-1>", lambda e, oid=order_data['id']: self.open_os(oid))
        plate_label.bind("<Button-1>", lambda e, oid=order_data['id']: self.open_os(oid))
        customer_label.bind("<Button-1>", lambda e, oid=order_data['id']: self.open_os(oid))

    def open_os(self, os_id):
        OSModal(self, os_id=os_id, on_save=self.load_schedule)

    def prev_week(self):
        self.current_date -= timedelta(weeks=1)
        self.load_schedule()

    def next_week(self):
        self.current_date += timedelta(weeks=1)
        self.load_schedule()
