import customtkinter as ctk
from tkinter import messagebox
import re

from erp_backend.models.vehicle import Vehicle
from erp_backend.services import vehicle_service
from erp_frontend import theme


class VehicleModal(ctk.CTkToplevel):
    def __init__(self, master, customer_id, vehicle_id=None, initial_plate=""):
        super().__init__(master)
        self.title("Novo Veículo" if not vehicle_id else "Editar Veículo")
        self.configure(fg_color=theme.BG)
        self.transient(master)
        self.grab_set()

        self.customer_id = customer_id
        self.vehicle_id = vehicle_id
        self.result = None
        
        self.withdraw() # Evita o pulo

        self.protocol("WM_DELETE_WINDOW", self._cancel)
        self._setup_ui(initial_plate)
        self._load_vehicle()
        self._show_window()

    def _show_window(self):
        from erp_frontend.components import ui_effects
        ui_effects.show_modal(self, *theme.get_responsive_modal_size(self, "XL"))


    def _setup_ui(self, initial_plate):
        # HEADER / TITLE
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=20, pady=(20, 0))
        ctk.CTkLabel(header, text="🚗  " + ("Editar Veículo" if self.vehicle_id else "Novo Veículo"), 
                     font=theme.font_title(24), text_color=theme.TEXT).pack(side="left")

        # MAIN CARD
        form = ctk.CTkFrame(self, **theme.card_frame_kwargs())
        form.pack(fill="both", expand=True, padx=20, pady=20)

        # Usando um frame interno para as grids
        grid_frame = ctk.CTkFrame(form, fg_color="transparent")
        grid_frame.pack(fill="both", expand=True, padx=20, pady=20)

        self.plate_entry = self._add_field(grid_frame, "🏷️ Placa", 0)
        self.plate_entry.insert(0, initial_plate)
        self.plate_entry.bind("<KeyRelease>", self._format_plate)

        ctk.CTkLabel(grid_frame, text="🏭 Marca (FIPE)", font=theme.font_bold(12), text_color=theme.TEXT_MUTED).grid(row=1, column=0, sticky="w", pady=(0, 10))
        self.brand_entry = ctk.CTkComboBox(
            grid_frame,
            height=38,
            corner_radius=theme.RADIUS,
            font=theme.font_body(14),
            values=["Carregando marcas..."],
            fg_color=theme.INPUT_BG,
            border_color=theme.SECONDARY,
        )
        self.brand_entry.grid(row=1, column=1, sticky="ew", pady=(0, 10), padx=(12, 0))
        
        # Inicia a busca na API
        from erp_backend.utils import validators
        validators.fetch_fipe_brands(self.on_fipe_brands_loaded)

        self.model_entry = self._add_field(grid_frame, "🚘 Modelo", 2)
        self.year_entry = self._add_field(grid_frame, "📅 Ano/Modelo", 3)
        self.color_entry = self._add_field(grid_frame, "🎨 Cor", 4)
        self.km_entry = self._add_field(grid_frame, "⏱️ KM Atual", 5)

        # BUTTONS
        buttons = ctk.CTkFrame(self, fg_color="transparent")
        buttons.pack(fill="x", padx=20, pady=(0, 20))

        cancel_button = ctk.CTkButton(buttons, text="CANCELAR", height=45, command=self._cancel, **theme.btn_secondary())
        cancel_button.pack(side="left", expand=True, fill="x", padx=(0, 5))

        save_button = ctk.CTkButton(buttons, text="✅ SALVAR VEÍCULO", height=45, command=self._save, **theme.btn_primary())
        save_button.pack(side="right", expand=True, fill="x", padx=(5, 0))

    def on_fipe_brands_loaded(self, brands, err):
        if not err and brands:
            self.after(0, lambda: self.brand_entry.configure(values=brands))
            # Se for novo, não seleciona nada por padrão
            if not self.vehicle_id:
                self.after(0, lambda: self.brand_entry.set("Selecione..."))

    def _format_plate(self, event=None):
        if event and event.keysym in ('BackSpace', 'Delete', 'Left', 'Right'): return
        from erp_backend.utils import validators
        raw = self.plate_entry.get()
        formatted = validators.format_plate(raw)
        self.plate_entry.delete(0, 'end')
        self.plate_entry.insert(0, formatted)

    def _add_field(self, parent, label, row):
        ctk.CTkLabel(parent, text=label, font=theme.font_bold(12), text_color=theme.TEXT_MUTED).grid(row=row, column=0, sticky="w", pady=(0, 10))
        entry = ctk.CTkEntry(parent, **theme.entry_kwargs(height=38))
        entry.grid(row=row, column=1, sticky="ew", pady=(0, 10), padx=(12, 0))
        parent.grid_columnconfigure(1, weight=1)
        return entry

    def _load_vehicle(self):
        if not self.vehicle_id: return
        vehicle = vehicle_service.get_vehicle_by_id(self.vehicle_id)
        if not vehicle: return

        self.plate_entry.delete(0, "end")
        self.plate_entry.insert(0, vehicle.plate)
        self.brand_entry.set(vehicle.brand or "")
        self.model_entry.insert(0, vehicle.model or "")
        self.year_entry.insert(0, vehicle.year or "")
        self.color_entry.insert(0, vehicle.color or "")
        self.km_entry.insert(0, str(vehicle.current_km or ""))

    def _save(self):
        from erp_frontend.components import ui_effects
        plate = self.plate_entry.get().strip().upper()
        brand = self.brand_entry.get().strip()
        if brand in ["Carregando marcas...", "Selecione..."]: brand = ""
        model = self.model_entry.get().strip()
        year_text = self.year_entry.get().strip()
        color = self.color_entry.get().strip()
        km_text = self.km_entry.get().strip()

        if not plate:
            ui_effects.show_toast(self, "O campo 'Placa' é obrigatório.", "error")
            return

        if km_text and not km_text.isdigit():
            ui_effects.show_toast(self, "O campo 'KM Atual' deve conter apenas números.", "error")
            return

        if year_text and not year_text.isdigit():
            ui_effects.show_toast(self, "O campo 'Ano/Modelo' deve conter apenas números.", "error")
            return

        try:
            year = int(year_text) if year_text else None
            if year and year < 1970:
                ui_effects.show_toast(self, "O ano do veículo não pode ser anterior a 1970.", "error")
                return
        except ValueError:
            year = None
        try:
            km = int(km_text) if km_text else None
        except ValueError:
            km = None

        vehicle = Vehicle(
            plate=plate,
            brand=brand,
            model=model,
            year=year,
            color=color,
            current_km=km,
            customer_id=self.customer_id,
            id=self.vehicle_id,
        )
        self.result = vehicle_service.create_or_update_vehicle(vehicle)
        
        ui_effects.show_toast(self.master, "Veículo salvo com sucesso!", "success")
        self._close()

    def _cancel(self):
        self.result = None
        self._close()

    def _close(self):
        from erp_frontend.components import ui_effects
        ui_effects.fade_out_and_destroy(self)

    def get_input(self):
        self.wait_window()
        return self.result
