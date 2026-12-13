import customtkinter as ctk
from erp_frontend.components.table import TableComponent
from erp_backend.services import vehicle_service
from .vehicle_modal import VehicleModal
from erp_frontend import theme
from erp_frontend.components import ui_effects

class CustomerVehiclesModal(ctk.CTkToplevel):
    def __init__(self, master, customer_id, customer_name):
        super().__init__(master)
        self.withdraw()
        self.customer_id = customer_id
        self.customer_name = customer_name
        self.configure(fg_color=theme.BG)

        self.title(f"🚗 Veículos de {self.customer_name}")
        self.transient(master)
        self.grab_set()

        self.setup_ui()
        self.load_vehicles()
        self.protocol("WM_DELETE_WINDOW", self._close)
        self.after(10, self._show_window)
        
    def _show_window(self):
        ui_effects.center_window(self, *theme.MODAL_SIZE_MD)
        ui_effects.fade_in(self)

    def _close(self):
        ui_effects.fade_out_and_destroy(self)

    def setup_ui(self):
        from erp_frontend.components import ui

        main_frame = ctk.CTkFrame(self, fg_color="transparent")
        main_frame.pack(fill="both", expand=True, padx=theme.SP_5, pady=theme.SP_5)

        actions_frame = ctk.CTkFrame(main_frame, fg_color="transparent")
        actions_frame.pack(fill="x", pady=(0, theme.SP_3))

        btn_new = ctk.CTkButton(actions_frame, text="🚗 NOVO VEÍCULO", command=self.new_vehicle, height=38, **theme.btn_primary())
        btn_new.pack(side="left", padx=(0, theme.SP_3))

        btn_edit = ctk.CTkButton(actions_frame, text="✏️ EDITAR VEÍCULO", command=self.edit_selected_vehicle, height=38, **theme.btn_secondary())
        btn_edit.pack(side="left")

        card = ui.Card(main_frame)
        card.pack(fill="both", expand=True)

        columns = ("PLACA", "MARCA", "MODELO", "ANO", "COR", "KM ATUAL")
        self.table = TableComponent(card, columns)
        self.table.column("PLACA", width=120)
        self.table.column("MARCA", width=150, anchor="w")
        self.table.column("MODELO", width=180, anchor="w")
        self.table.column("ANO", width=80)
        self.table.column("COR", width=100)
        self.table.column("KM ATUAL", width=120)
        self.table.pack(fill="both", expand=True, padx=theme.SP_3, pady=theme.SP_3)
        self.table.bind("<Double-1>", lambda e: self.edit_selected_vehicle())

    def load_vehicles(self):
        for item in self.table.get_children():
            self.table.delete(item)

        vehicles = vehicle_service.get_vehicles_by_customer(self.customer_id)
        for vehicle in vehicles:
            self.table.insert("", "end", iid=str(vehicle.id), values=(
                vehicle.plate,
                vehicle.brand or "--",
                vehicle.model or "--",
                vehicle.year or "--",
                vehicle.color or "--",
                vehicle.current_km or "--"
            ))

    def new_vehicle(self):
        modal = VehicleModal(self, customer_id=self.customer_id)
        modal.get_input()
        self.load_vehicles()

    def edit_selected_vehicle(self):
        selected = self.table.selection()
        if not selected:
            ui_effects.show_toast(self, "Selecione um veículo para editar.", "warning")
            return

        vehicle_id = int(selected[0])
        modal = VehicleModal(self, customer_id=self.customer_id, vehicle_id=vehicle_id)
        modal.get_input()
        self.load_vehicles()
