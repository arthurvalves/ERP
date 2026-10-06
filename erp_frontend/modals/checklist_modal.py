import customtkinter as ctk
from tkinter import messagebox
from erp_frontend import theme
from erp_frontend.components import ui_effects
from erp_backend.utils.db import get_connection, fetchone

class ChecklistModal(ctk.CTkToplevel):
    def __init__(self, master, service_order_id):
        super().__init__(master)
        self.os_id = service_order_id
        self.withdraw()
        self.title("📋 Checklist de Entrada Veicular")
        
        self.setup_ui()
        self.load_data()
        
        self.after(10, self._show_window)

    def _show_window(self):
        ui_effects.center_window(self, 500, 600)
        ui_effects.fade_in(self)

    def close(self):
        ui_effects.fade_out_and_destroy(self)

    def setup_ui(self):
        self.frame = ctk.CTkFrame(self, fg_color=theme.BG)
        self.frame.pack(fill="both", expand=True, padx=20, pady=20)
        
        ctk.CTkLabel(self.frame, text="📋 Checklist do Veículo", font=theme.font_title(24), text_color=theme.PRIMARY).pack(pady=(0, 20))
        
        f_grid = ctk.CTkFrame(self.frame, fg_color="transparent")
        f_grid.pack(fill="x", pady=10)
        
        # Combustível
        ctk.CTkLabel(f_grid, text="Nível de Combustível:", font=theme.font_bold(14)).grid(row=0, column=0, sticky="w", pady=5)
        self.cb_fuel = ctk.CTkComboBox(f_grid, values=["Vazio", "1/4", "1/2", "3/4", "Cheio"], font=theme.font_body(14))
        self.cb_fuel.grid(row=0, column=1, sticky="ew", padx=10, pady=5)
        self.cb_fuel.set("1/2")
        
        # Switches
        self.var_estepe = ctk.IntVar(value=0)
        self.var_macaco = ctk.IntVar(value=0)
        self.var_chave = ctk.IntVar(value=0)
        self.var_triangulo = ctk.IntVar(value=0)
        self.var_radio = ctk.IntVar(value=0)
        
        switches = [
            ("Pneu Estepe", self.var_estepe, 1),
            ("Macaco", self.var_macaco, 2),
            ("Chave de Roda", self.var_chave, 3),
            ("Triângulo", self.var_triangulo, 4),
            ("Som / Rádio (Frente)", self.var_radio, 5)
        ]
        
        for text, var, row in switches:
            ctk.CTkLabel(f_grid, text=text, font=theme.font_body(14)).grid(row=row, column=0, sticky="w", pady=10)
            ctk.CTkSwitch(f_grid, text="", variable=var, onvalue=1, offvalue=0).grid(row=row, column=1, sticky="w", padx=10, pady=10)
            
        f_grid.columnconfigure(1, weight=1)
        
        # Avarias
        ctk.CTkLabel(self.frame, text="Avarias pré-existentes (arranhões, amassados, etc):", font=theme.font_bold(14)).pack(anchor="w", pady=(10, 5))
        self.txt_avarias = ctk.CTkTextbox(self.frame, height=80, font=theme.font_body(14), fg_color=theme.INPUT_BG, border_width=1, border_color=theme.SECONDARY)
        self.txt_avarias.pack(fill="x", pady=(0, 20))
        
        # Botoes
        f_btn = ctk.CTkFrame(self.frame, fg_color="transparent")
        f_btn.pack(fill="x")
        
        self.btn_save = ctk.CTkButton(f_btn, text="✅ SALVAR CHECKLIST", height=40, command=self.save, **theme.btn_success())
        self.btn_save.pack(side="right", padx=5)
        
        self.btn_cancel = ctk.CTkButton(f_btn, text="CANCELAR", height=40, command=self.close, **theme.btn_secondary())
        self.btn_cancel.pack(side="right", padx=5)

    def load_data(self):
        row = fetchone("SELECT * FROM vehicle_checklists WHERE service_order_id = ?", (self.os_id,))
        if row:
            # sqlite3.Row behaves like a dictionary but does not have .get()
            def get_val(r, key, default):
                return r[key] if key in r.keys() and r[key] is not None else default
                
            self.cb_fuel.set(get_val(row, 'combustivel', '1/2'))
            self.var_estepe.set(get_val(row, 'estepe', 0))
            self.var_macaco.set(get_val(row, 'macaco', 0))
            self.var_chave.set(get_val(row, 'chave_roda', 0))
            self.var_triangulo.set(get_val(row, 'triangulo', 0))
            self.var_radio.set(get_val(row, 'radio', 0))
            if get_val(row, 'avarias', ''):
                self.txt_avarias.insert("1.0", row['avarias'])

    def save(self):
        fuel = self.cb_fuel.get()
        estepe = self.var_estepe.get()
        macaco = self.var_macaco.get()
        chave = self.var_chave.get()
        triangulo = self.var_triangulo.get()
        radio = self.var_radio.get()
        avarias = self.txt_avarias.get("1.0", "end").strip()
        
        conn = get_connection()
        cur = conn.cursor()
        
        try:
            # Check if exists
            row = cur.execute("SELECT id FROM vehicle_checklists WHERE service_order_id = ?", (self.os_id,)).fetchone()
            if row:
                cur.execute("""
                    UPDATE vehicle_checklists 
                    SET combustivel=?, estepe=?, macaco=?, chave_roda=?, triangulo=?, radio=?, avarias=?
                    WHERE service_order_id=?
                """, (fuel, estepe, macaco, chave, triangulo, radio, avarias, self.os_id))
            else:
                cur.execute("""
                    INSERT INTO vehicle_checklists (service_order_id, combustivel, estepe, macaco, chave_roda, triangulo, radio, avarias)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (self.os_id, fuel, estepe, macaco, chave, triangulo, radio, avarias))
                
            conn.commit()
            ui_effects.show_toast(self.master, "Checklist salvo com sucesso!", "success")
            self.close()
        except Exception as e:
            conn.rollback()
            ui_effects.show_toast(self, f"Erro: {e}", "error")
        finally:
            conn.close()
