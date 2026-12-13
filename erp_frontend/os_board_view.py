import customtkinter as ctk
from erp_frontend import theme
from erp_frontend.components import ui
from erp_frontend.os_view import OSModal
from erp_backend.utils.db import get_connection
import datetime

class OSBoardCard(ui.Card):
    def __init__(self, master, os_data, on_click, on_drag_start, **kwargs):
        super().__init__(
            master,
            corner_radius=theme.RADIUS_CARD,
            border_width=1,
            border_color=theme.BORDER_SUBTLE,
            **kwargs,
        )
        self.os_data = os_data
        self.on_click = on_click
        self.on_drag_start = on_drag_start

        body = ctk.CTkFrame(self, fg_color="transparent", corner_radius=0)
        body.pack(fill="both", expand=True, padx=theme.SP_3, pady=theme.SP_3)

        # Mini Mercosul plate badge at top-left
        placa = (os_data.get('plate') or "--").strip().upper()
        plate_row = ctk.CTkFrame(body, fg_color="transparent", corner_radius=0)
        plate_row.pack(fill="x", pady=(0, theme.SP_2))

        placa_frame = ctk.CTkFrame(
            plate_row,
            fg_color="#FFFFFF",
            border_color="#000000",
            border_width=1,
            corner_radius=6,
            width=96,
            height=28,
        )
        placa_frame.pack_propagate(False)
        placa_frame.pack(side="left")

        top_blue = ctk.CTkFrame(placa_frame, fg_color="#003399", height=6, corner_radius=2)
        top_blue.pack(fill="x", side="top", padx=1, pady=(1, 0))

        lbl_placa = ctk.CTkLabel(
            placa_frame,
            text=placa,
            font=(theme.FONT_MONO, 10, "bold"),
            text_color="#000000",
        )
        lbl_placa.pack(fill="both", expand=True)

        # Vehicle model (bold) & Customer name (muted)
        vehicle = f"{os_data.get('brand') or ''} {os_data.get('model') or ''}".strip() or "--"
        ctk.CTkLabel(
            body,
            text=vehicle,
            font=theme.font_bold(13),
            text_color=theme.TEXT,
            anchor="w",
        ).pack(fill="x")

        ctk.CTkLabel(
            body,
            text=os_data.get('nome_razao_social') or "--",
            font=theme.font_body(12),
            text_color=theme.TEXT_MUTED,
            anchor="w",
        ).pack(fill="x", pady=(1, 0))

        # Bottom row: amber total on left, muted "X dias" on right
        footer = ctk.CTkFrame(body, fg_color="transparent", corner_radius=0)
        footer.pack(fill="x", side="bottom", pady=(theme.SP_3, 0))

        total_val = os_data.get('total_geral') or 0.0
        val = f"R$ {total_val:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        ctk.CTkLabel(
            footer,
            text=val,
            font=theme.font_bold(12),
            text_color=theme.PRIMARY,
        ).pack(side="left")

        days = self._calc_days(os_data.get('data_abertura'))
        ctk.CTkLabel(
            footer,
            text=f"{days} dias",
            font=theme.font_body(11),
            text_color=theme.TEXT_MUTED,
        ).pack(side="right")

        self._bind_recursive(self)

    def _bind_recursive(self, widget):
        widget.bind("<Double-Button-1>", self._handle_click)
        widget.bind("<B1-Motion>", self._handle_drag)
        for child in widget.winfo_children():
            self._bind_recursive(child)

    def _calc_days(self, date_str):
        if not date_str:
            return 0
        try:
            dt = datetime.datetime.strptime(date_str[:10], "%Y-%m-%d")
            return max(0, (datetime.datetime.now() - dt).days)
        except Exception:
            return 0

    def _handle_click(self, event):
        self.on_click(self.os_data)

    def _handle_drag(self, event):
        if self.os_data.get('status') == 'Faturada':
            return
        self.on_drag_start(self, event)


class OSBoardColumn(ctk.CTkFrame):
    def __init__(self, master, title, status_val, on_card_click, on_drop=None, **kwargs):
        super().__init__(master, fg_color="transparent", corner_radius=0, **kwargs)
        self.title = title
        self.status_val = status_val
        self.on_card_click = on_card_click
        self.on_drop = on_drop

        self.header = ctk.CTkFrame(
            self,
            fg_color=theme.CARD_ALT,
            border_color=theme.BORDER_SUBTLE,
            border_width=1,
            corner_radius=theme.RADIUS,
            height=38,
        )
        self.header.pack(fill="x", pady=(0, theme.SP_2))
        self.header.pack_propagate(False)

        self.lbl_header = ctk.CTkLabel(
            self.header,
            text=f"{title.upper()} · 0",
            font=theme.font_bold(12),
            text_color=theme.TEXT,
        )
        self.lbl_header.pack(expand=True, padx=theme.SP_2)

        self._cards_scroll = ui.FastScrollFrame(self, bg=theme.BG)
        self._cards_scroll.pack(fill="both", expand=True)
        self.cards_frame = self._cards_scroll.inner

    def set_count(self, count: int):
        self.lbl_header.configure(text=f"{self.title.upper()} · {count}")


class OSBoardView(ctk.CTkFrame):
    def __init__(self, master, app_window, **kwargs):
        super().__init__(master, fg_color=theme.BG, corner_radius=0, **kwargs)
        self.app_window = app_window

        self.dragging_card = None
        self.drag_window = None

        self.setup_ui()
        self.load_data()

    def destroy(self):
        try:
            self.app_window.unbind("<ButtonRelease-1>")
        except Exception:
            pass
        super().destroy()

    def setup_ui(self):
        header = ui.PageHeader(
            self,
            title="Quadro Kanban de O.S.",
            subtitle="Arraste os cards para alterar o status",
        )
        header.pack(fill="x", padx=theme.SP_6, pady=(theme.SP_5, theme.SP_3))

        btn_new = ctk.CTkButton(
            header.actions_frame,
            text="Nova O.S.",
            command=self.new_os,
            height=38,
            width=120,
            **theme.btn_primary(),
        )
        btn_new.pack(side="left", padx=(0, theme.SP_2))

        btn_refresh = ctk.CTkButton(
            header.actions_frame,
            text="Atualizar",
            command=self.load_data,
            height=38,
            width=110,
            **theme.btn_secondary(),
        )
        btn_refresh.pack(side="left")

        self.board = ctk.CTkFrame(self, fg_color="transparent", corner_radius=0)
        self.board.pack(fill="both", expand=True, padx=theme.SP_5, pady=(0, theme.SP_4))

        statuses = ["Aberta", "Em Andamento", "Aguardando Peça", "Concluída", "Faturada"]
        self.columns = {}

        for status in statuses:
            col = OSBoardColumn(
                self.board,
                title=status,
                status_val=status,
                on_card_click=self.edit_os,
                on_drop=self.handle_drop,
            )
            col.pack(side="left", fill="both", expand=True, padx=theme.SP_1)
            self.columns[status] = col

        self.app_window.bind("<ButtonRelease-1>", self._handle_drag_release)

    def load_data(self):
        counts = {status: 0 for status in self.columns}
        for col in self.columns.values():
            for child in col.cards_frame.winfo_children():
                child.destroy()

        conn = get_connection()
        cur = conn.cursor()
        cur.execute("""
            SELECT so.*, v.plate, v.brand, v.model, c.nome_razao_social
            FROM service_orders so
            LEFT JOIN vehicles v ON so.vehicle_id = v.id
            LEFT JOIN customers c ON so.customer_id = c.id
            WHERE so.status != 'Cancelada'
            ORDER BY so.data_abertura DESC LIMIT 200
        """)
        rows = cur.fetchall()
        conn.close()

        for row in rows:
            status = row['status']
            if status in self.columns:
                counts[status] += 1
                OSBoardCard(
                    self.columns[status].cards_frame,
                    os_data=dict(row),
                    on_click=self.edit_os,
                    on_drag_start=self._start_drag,
                ).pack(fill="x", pady=(0, theme.SP_2), padx=2)

        for status, col in self.columns.items():
            col.set_count(counts.get(status, 0))

    def _start_drag(self, card, event):
        if card.os_data.get('status') == 'Faturada':
            return
        if self.dragging_card is None:
            self.dragging_card = card
            try:
                card.configure(border_color=theme.PRIMARY)
            except Exception:
                pass

    def _handle_drag_release(self, event):
        if not self.dragging_card:
            return

        card = self.dragging_card
        self.dragging_card = None
        try:
            if card.winfo_exists():
                card.configure(border_color=theme.BORDER_SUBTLE)
        except Exception:
            pass

        x, y = event.x_root, event.y_root

        target_status = None
        for status, col in self.columns.items():
            cx = col.winfo_rootx()
            cy = col.winfo_rooty()
            cw = col.winfo_width()
            ch = col.winfo_height()

            if cx <= x <= cx + cw and cy <= y <= cy + ch:
                target_status = status
                break

        if target_status and target_status != card.os_data['status'] and target_status != 'Faturada':
            self.handle_drop(card.os_data['id'], target_status)

    def handle_drop(self, os_id, new_status):
        from erp_frontend.components import ui_effects

        conn = get_connection()
        try:
            row = conn.execute(
                "SELECT status, customer_id, vehicle_id FROM service_orders WHERE id = ?",
                (os_id,),
            ).fetchone()
        finally:
            conn.close()

        prev_status = row["status"] if row else None
        customer_id = row["customer_id"] if row else None
        vehicle_id = row["vehicle_id"] if row else None

        try:
            self.update_os_status(os_id, new_status)
        except ValueError as e:
            ui_effects.show_toast(self, str(e), "warning")
            return

        if new_status == "Concluída" and prev_status != "Concluída":
            self._prompt_vehicle_ready_whatsapp(os_id, customer_id, vehicle_id)

    def _prompt_vehicle_ready_whatsapp(self, os_id, customer_id, vehicle_id):
        from tkinter import messagebox
        from erp_backend.services import customer_service, notification_service, vehicle_service, whatsapp_service
        from erp_frontend.components import ui_effects

        if not os_id or notification_service.was_sent("os_ready", os_id):
            return
        if not messagebox.askyesno("Veículo Pronto", "Avisar o cliente no WhatsApp que o veículo está pronto?"):
            return

        customer = customer_service.get_customer_by_id(customer_id)
        vehicle = vehicle_service.get_vehicle_by_id(vehicle_id)
        if not customer or not customer.telefone:
            ui_effects.show_toast(self, "Telefone inválido", "warning")
            return
        try:
            whatsapp_service.send_vehicle_ready_whatsapp(
                telefone=customer.telefone,
                customer_name=customer.nome_razao_social,
                vehicle_model=(vehicle.model if vehicle else ""),
                vehicle_plate=(vehicle.plate if vehicle else ""),
                os_id=os_id,
            )
            ui_effects.show_toast(self, "WhatsApp aberto para avisar cliente!", "success")
        except ValueError as e:
            ui_effects.show_toast(self, str(e), "warning")
        except Exception as e:
            ui_effects.show_toast(self, f"Não foi possível abrir o WhatsApp: {e}", "warning")

    def update_os_status(self, os_id, new_status):
        from erp_backend.services import os_service
        os_service.update_os_status(os_id, new_status)
        self.load_data()

    def edit_os(self, os_data):
        OSModal(self, os_id=os_data['id'], on_save=self.load_data)

    def new_os(self):
        OSModal(self, on_save=self.load_data)
