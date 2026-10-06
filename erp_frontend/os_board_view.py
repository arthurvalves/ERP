import customtkinter as ctk
from erp_frontend import theme
from erp_frontend.components import ui
from erp_frontend.os_view import OSModal
from erp_backend.utils.db import get_connection
import datetime

class OSBoardCard(ctk.CTkFrame):
    def __init__(self, master, os_data, on_click, on_drag_start, **kwargs):
        super().__init__(master, **theme.card_frame_kwargs(), **kwargs)
        self.os_data = os_data
        self.on_click = on_click
        self.on_drag_start = on_drag_start
        
        placa = os_data['plate'] or "--"
        from erp_backend.utils.validators import is_mercosul
        mercosul = is_mercosul(placa)
        
        if mercosul:
            placa_frame = ctk.CTkFrame(self, fg_color="#FFFFFF", border_color="#000000", border_width=1, corner_radius=4)
            placa_frame.pack(fill="x", padx=theme.SP_2, pady=(theme.SP_2, 0))
            
            top_blue = ctk.CTkFrame(placa_frame, fg_color="#003399", height=8, corner_radius=0)
            top_blue.pack(fill="x", side="top")
            
            lbl_placa = ctk.CTkLabel(placa_frame, text=placa, font=theme.font_bold(14), text_color="#000000")
            lbl_placa.pack(pady=(2, 4))
        else:
            placa_frame = ctk.CTkFrame(self, fg_color="#CCCCCC", border_color="#000000", border_width=1, corner_radius=4)
            placa_frame.pack(fill="x", padx=theme.SP_2, pady=(theme.SP_2, 0))
            
            lbl_placa = ctk.CTkLabel(placa_frame, text=placa, font=theme.font_bold(14), text_color="#000000")
            lbl_placa.pack(pady=4)
        
        # Details
        details_frame = ctk.CTkFrame(self, fg_color="transparent")
        details_frame.pack(fill="both", expand=True, padx=theme.SP_2, pady=theme.SP_2)
        
        vehicle = f"{os_data['brand'] or ''} {os_data['model'] or ''}".strip()
        ctk.CTkLabel(details_frame, text=vehicle, font=theme.font_bold(12), text_color=theme.TEXT, anchor="w").pack(fill="x")
        
        ctk.CTkLabel(details_frame, text=os_data['nome_razao_social'] or "--", font=theme.font_body(11), text_color=theme.TEXT_MUTED, anchor="w").pack(fill="x")
        
        # Footer
        footer = ctk.CTkFrame(details_frame, fg_color="transparent")
        footer.pack(fill="x", side="bottom", pady=(theme.SP_2, 0))
        
        val = f"R$ {os_data['total_geral']:.2f}"
        ctk.CTkLabel(footer, text=val, font=theme.font_bold(12), text_color=theme.PRIMARY).pack(side="left")
        
        days = self._calc_days(os_data['data_abertura'])
        ctk.CTkLabel(footer, text=f"{days} dias", font=theme.font_body(11), text_color=theme.TEXT_MUTED).pack(side="right")
        
        self.bind("<Button-1>", self._handle_click)
        for child in self.winfo_children() + placa_frame.winfo_children() + details_frame.winfo_children() + footer.winfo_children():
            child.bind("<Button-1>", self._handle_click)
            child.bind("<B1-Motion>", self._handle_drag)
            
    def _calc_days(self, date_str):
        if not date_str: return 0
        try:
            dt = datetime.datetime.strptime(date_str[:10], "%Y-%m-%d")
            return (datetime.datetime.now() - dt).days
        except:
            return 0
            
    def _handle_click(self, event):
        self.on_click(self.os_data)
        
    def _handle_drag(self, event):
        if self.os_data['status'] == 'Faturada':
            return
        self.on_drag_start(self, event)

class OSBoardColumn(ctk.CTkScrollableFrame):
    def __init__(self, master, title, status_val, on_card_click, on_drop=None, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self.title = title
        self.status_val = status_val
        self.on_card_click = on_card_click
        self.on_drop = on_drop
        
        header = ctk.CTkFrame(self, fg_color=theme.CARD_ALT, corner_radius=theme.RADIUS)
        header.pack(fill="x", pady=(0, theme.SP_2))
        ctk.CTkLabel(header, text=title.upper(), font=theme.font_bold(13), text_color=theme.TEXT).pack(pady=theme.SP_2)
        
        self.cards_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.cards_frame.pack(fill="both", expand=True)

class OSBoardView(ctk.CTkFrame):
    def __init__(self, master, app_window, **kwargs):
        super().__init__(master, fg_color=theme.BG, **kwargs)
        self.app_window = app_window
        
        self.dragging_card = None
        self.drag_window = None
        
        self.setup_ui()
        self.load_data()
        
    def destroy(self):
        self.app_window.unbind("<ButtonRelease-1>")
        super().destroy()

    def setup_ui(self):
        header = ui.PageHeader(self, title="Quadro Kanban de O.S.", subtitle="Arraste os cards para alterar o status")
        header.pack(fill="x", padx=20, pady=(20, 10))
        
        btn_new = ctk.CTkButton(header.actions_frame, text="Nova O.S.", command=self.new_os, **theme.btn_primary())
        btn_new.pack(side="left", padx=5)
        
        btn_refresh = ctk.CTkButton(header.actions_frame, text="Atualizar", command=self.load_data, **theme.btn_secondary())
        btn_refresh.pack(side="left", padx=5)
        
        self.board = ctk.CTkFrame(self, fg_color="transparent")
        self.board.pack(fill="both", expand=True, padx=15, pady=10)
        
        statuses = ["Aberta", "Em Andamento", "Aguardando Peça", "Concluída", "Faturada"]
        self.columns = {}
        
        for status in statuses:
            col = OSBoardColumn(
                self.board, 
                title=status, 
                status_val=status,
                on_card_click=self.edit_os,
                
            )
            col.pack(side="left", fill="both", expand=True, padx=theme.SP_1)
            self.columns[status] = col
            
        self.app_window.bind("<ButtonRelease-1>", self._handle_drag_release)
            
    def load_data(self):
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
                OSBoardCard(
                    self.columns[status].cards_frame, 
                    os_data=dict(row),
                    on_click=self.edit_os,
                    on_drag_start=self._start_drag
                ).pack(fill="x", pady=(0, theme.SP_2))
                
    def _start_drag(self, card, event):
        self.dragging_card = card
        
    def _handle_drag_release(self, event):
        if not self.dragging_card:
            return
            
        x, y = event.x_root, event.y_root
        
        # Check which column it was dropped on
        target_status = None
        for status, col in self.columns.items():
            cx = col.winfo_rootx()
            cy = col.winfo_rooty()
            cw = col.winfo_width()
            ch = col.winfo_height()
            
            if cx <= x <= cx + cw and cy <= y <= cy + ch:
                target_status = status
                break
                
        if target_status and target_status != self.dragging_card.os_data['status'] and target_status != 'Faturada':
            self.update_os_status(self.dragging_card.os_data['id'], target_status)
            
        self.dragging_card = None
        
    def update_os_status(self, os_id, new_status):
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("UPDATE service_orders SET status = ? WHERE id = ?", (new_status, os_id))
        conn.commit()
        conn.close()
        self.load_data()
        
    def edit_os(self, os_data):
        OSModal(self, os_id=os_data['id'], on_save=self.load_data)
        
    def new_os(self):
        OSModal(self, on_save=self.load_data)
