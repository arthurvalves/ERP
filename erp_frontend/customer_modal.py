import customtkinter as ctk
from tkinter import messagebox
import re
from erp_backend.utils import validators
from erp_backend.services import customer_service
from erp_frontend.modals.vehicle_modal import VehicleModal
from erp_frontend import theme

class CustomerModal(ctk.CTkToplevel):
    def __init__(self, master, customer_id=None, on_save=None):
        super().__init__(master)
        self.customer_id = customer_id
        self.on_save = on_save
        self.configure(fg_color=theme.BG)
        
        # Oculta a janela imediatamente para evitar o "pulo" no canto da tela
        self.withdraw()

        self.title("Editar Cliente" if customer_id else "Novo Cliente")
        self.transient(master)
        self.grab_set()

        self.setup_ui()
        if self.customer_id:
            self.load_customer_data()
            
        self.after(10, self._show_window)

    def _show_window(self):
        from erp_frontend.components import ui_effects
        ui_effects.center_window(self, *theme.get_responsive_modal_size(self, "XL"))
        ui_effects.fade_in(self)

    def destroy(self):
        # Override destroy for fade out? Or just call fade_out_and_destroy where needed.
        super().destroy()

    def setup_ui(self):
        # HEADER / TITLE
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=20, pady=(20, 0))
        ctk.CTkLabel(header, text="👤  " + ("Editar Cliente" if self.customer_id else "Novo Cliente"), 
                     font=theme.font_title(24), text_color=theme.TEXT).pack(side="left")

        # MAIN CARD
        main_frame = ctk.CTkFrame(self, **theme.card_frame_kwargs())
        main_frame.pack(fill="both", expand=True, padx=20, pady=20)

        # LINHA 1 (Nome e CPF)
        row1 = ctk.CTkFrame(main_frame, fg_color="transparent")
        row1.pack(fill="x", padx=20, pady=(20, 10))
        
        col1 = ctk.CTkFrame(row1, fg_color="transparent")
        col1.pack(side="left", fill="x", expand=True, padx=(0, 10))
        ctk.CTkLabel(col1, text="🏢 Nome / Razão Social:", font=theme.font_bold(12), text_color=theme.TEXT_MUTED).pack(anchor="w")
        self.nome_entry = ctk.CTkEntry(col1, height=40, font=theme.font_body(14), fg_color=theme.INPUT_BG, border_color=theme.SECONDARY)
        self.nome_entry.pack(fill="x", pady=(5, 0))

        col2 = ctk.CTkFrame(row1, fg_color="transparent")
        col2.pack(side="left", fill="x", expand=True)
        ctk.CTkLabel(col2, text="📄 CPF / CNPJ (Autocompleta):", font=theme.font_bold(12), text_color=theme.TEXT_MUTED).pack(anchor="w")
        self.cpf_cnpj_entry = ctk.CTkEntry(col2, height=40, font=theme.font_body(14), fg_color=theme.INPUT_BG, border_color=theme.SECONDARY)
        self.cpf_cnpj_entry.pack(fill="x", pady=(5, 0))
        self.cpf_cnpj_entry.bind("<KeyRelease>", self.on_cpf_cnpj_change)

        # LINHA 2 (Telefone e Email)
        row2 = ctk.CTkFrame(main_frame, fg_color="transparent")
        row2.pack(fill="x", padx=20, pady=10)

        col3 = ctk.CTkFrame(row2, fg_color="transparent")
        col3.pack(side="left", fill="x", expand=True, padx=(0, 10))
        ctk.CTkLabel(col3, text="📞 Telefone:", font=theme.font_bold(12), text_color=theme.TEXT_MUTED).pack(anchor="w")
        self.telefone_entry = ctk.CTkEntry(col3, height=40, font=theme.font_body(14), fg_color=theme.INPUT_BG, border_color=theme.SECONDARY)
        self.telefone_entry.pack(fill="x", pady=(5, 0))
        self.telefone_entry.bind("<KeyRelease>", self.on_phone_change)

        col4 = ctk.CTkFrame(row2, fg_color="transparent")
        col4.pack(side="left", fill="x", expand=True)
        ctk.CTkLabel(col4, text="✉️ Email:", font=theme.font_bold(12), text_color=theme.TEXT_MUTED).pack(anchor="w")
        self.email_entry = ctk.CTkEntry(col4, height=40, font=theme.font_body(14), fg_color=theme.INPUT_BG, border_color=theme.SECONDARY)
        self.email_entry.pack(fill="x", pady=(5, 0))

        # --- SEÇÃO DE ENDEREÇO (Sub-grid) ---
        addr_card = ctk.CTkFrame(main_frame, fg_color=theme.CARD_ALT, corner_radius=theme.RADIUS)
        addr_card.pack(fill="x", padx=20, pady=10, ipadx=10, ipady=10)
        
        ctk.CTkLabel(addr_card, text="📍 Localização", font=theme.font_bold(14), text_color=theme.PRIMARY).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 10))

        ctk.CTkLabel(addr_card, text="CEP:", font=theme.font_bold(12), text_color=theme.TEXT_MUTED).grid(row=1, column=0, sticky="w")
        self.cep_entry = ctk.CTkEntry(addr_card, width=120, height=35, fg_color=theme.INPUT_BG, border_color=theme.SECONDARY)
        self.cep_entry.grid(row=2, column=0, sticky="w", padx=(0, 10), pady=(0, 10))
        self.cep_entry.bind("<KeyRelease>", self.on_cep_change)

        ctk.CTkLabel(addr_card, text="Endereço (Rua, Número):", font=theme.font_bold(12), text_color=theme.TEXT_MUTED).grid(row=1, column=1, sticky="w")
        self.rua_entry = ctk.CTkEntry(addr_card, width=380, height=35, fg_color=theme.INPUT_BG, border_color=theme.SECONDARY)
        self.rua_entry.grid(row=2, column=1, sticky="w", pady=(0, 10))

        ctk.CTkLabel(addr_card, text="Bairro / Cidade / UF:", font=theme.font_bold(12), text_color=theme.TEXT_MUTED).grid(row=3, column=0, columnspan=2, sticky="w")
        self.cidade_entry = ctk.CTkEntry(addr_card, width=510, height=35, fg_color=theme.INPUT_BG, border_color=theme.SECONDARY)
        self.cidade_entry.grid(row=4, column=0, columnspan=2, sticky="w", pady=(0, 10))

        ctk.CTkLabel(addr_card, text="Ponto de Referência:", font=theme.font_bold(12), text_color=theme.TEXT_MUTED).grid(row=5, column=0, columnspan=2, sticky="w")
        self.ref_entry = ctk.CTkEntry(addr_card, width=510, height=35, fg_color=theme.INPUT_BG, border_color=theme.SECONDARY)
        self.ref_entry.grid(row=6, column=0, columnspan=2, sticky="w", pady=(0, 5))
        # ------------------------------------

        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.pack(fill="x", padx=20, pady=(0, 20))
        
        if self.customer_id:
            btn_vehicles = ctk.CTkButton(btn_frame, text="🚗 VEÍCULOS", height=45, command=self.open_vehicles, **theme.btn_secondary())
            btn_vehicles.pack(side="left", padx=(0, 5))
            
        cancel_button = ctk.CTkButton(btn_frame, text="CANCELAR", height=45, command=self.destroy, **theme.btn_secondary())
        cancel_button.pack(side="left", expand=True, fill="x", padx=(0, 5))

        save_button = ctk.CTkButton(btn_frame, text="✅ SALVAR CLIENTE", height=45, command=self.save_customer, **theme.btn_primary())
        save_button.pack(side="right", expand=True, fill="x", padx=(5, 0))

        self.nome_entry.focus()

    def open_vehicles(self):
        from erp_frontend.modals.customer_vehicle_modal import CustomerVehiclesModal
        CustomerVehiclesModal(self, self.customer_id)

    def on_cpf_cnpj_change(self, event):
        if event.keysym in ('BackSpace', 'Delete', 'Left', 'Right'): return
        raw = self.cpf_cnpj_entry.get()
        formatted = validators.format_cpf_cnpj(raw)
        self.cpf_cnpj_entry.delete(0, 'end')
        self.cpf_cnpj_entry.insert(0, formatted)

        if len(formatted) == 18:
            validators.fetch_cnpj(formatted, self.on_cnpj_result)

    def on_cnpj_result(self, data, err):
        if err or not data: return
        self.after(0, lambda: self.nome_entry.delete(0, 'end'))
        self.after(0, lambda: self.nome_entry.insert(0, data.get('razao_social', '')))
        
        rua_str = f"{data.get('logradouro', '')}, {data.get('numero', '')}"
        cidade_str = f"{data.get('bairro', '')}, {data.get('municipio', '')} - {data.get('uf', '')}"
        
        self.after(0, lambda: self.cep_entry.delete(0, 'end'))
        self.after(0, lambda: self.cep_entry.insert(0, data.get('cep', '')))
        
        self.after(0, lambda: self.rua_entry.delete(0, 'end'))
        self.after(0, lambda: self.rua_entry.insert(0, rua_str))
        
        self.after(0, lambda: self.cidade_entry.delete(0, 'end'))
        self.after(0, lambda: self.cidade_entry.insert(0, cidade_str))

    def on_phone_change(self, event):
        if event.keysym in ('BackSpace', 'Delete', 'Left', 'Right'): return
        raw = self.telefone_entry.get()
        formatted = validators.format_phone(raw)
        self.telefone_entry.delete(0, 'end')
        self.telefone_entry.insert(0, formatted)

    def on_cep_change(self, event):
        if event.keysym in ('BackSpace', 'Delete', 'Left', 'Right'): return
        raw = self.cep_entry.get()
        if len(re.sub(r'\D', '', raw)) == 8 and "-" not in raw:
            formatted = validators.format_cep(raw)
            self.cep_entry.delete(0, 'end')
            self.cep_entry.insert(0, formatted)
            validators.fetch_cep(formatted, self.on_cep_result)

    def on_cep_result(self, data, err):
        if err or not data: return
        rua = data.get('logradouro', '')
        cidade = f"{data.get('bairro', '')}, {data.get('localidade', '')} - {data.get('uf', '')}"
        
        self.after(0, lambda: self.rua_entry.delete(0, 'end'))
        self.after(0, lambda: self.rua_entry.insert(0, rua + ", N "))
        self.after(0, lambda: self.cidade_entry.delete(0, 'end'))
        self.after(0, lambda: self.cidade_entry.insert(0, cidade))

    def load_customer_data(self):
        customer = customer_service.get_customer_by_id(self.customer_id)
        if customer:
            self.nome_entry.insert(0, customer.nome_razao_social or "")
            self.cpf_cnpj_entry.insert(0, customer.cpf_cnpj or "")
            self.telefone_entry.insert(0, customer.telefone or "")
            self.email_entry.insert(0, customer.email or "")
            
            # Tenta preencher a rua inteira com o endereço legado
            # Clientes novos salvos terão a string formatada
            self.rua_entry.insert(0, customer.endereco or "")

    def save_customer(self):
        from erp_frontend.components import ui_effects
        nome = self.nome_entry.get().strip()
        cpf_cnpj_raw = self.cpf_cnpj_entry.get().strip()
        telefone_raw = self.telefone_entry.get().strip()

        if not nome:
            ui_effects.show_toast(self, "O campo 'Nome / Razão Social' é obrigatório.", "error")
            return

        cpf_cnpj_limpo = re.sub(r'[^0-9]', '', cpf_cnpj_raw)
        telefone_limpo = re.sub(r'[^0-9]', '', telefone_raw)

        # Junta os pedaços do endereço para salvar no banco
        endereco_final = f"{self.rua_entry.get().strip()} | {self.cidade_entry.get().strip()} | CEP: {self.cep_entry.get().strip()} | Ref: {self.ref_entry.get().strip()}"
        
        # Limpa barras sobrando caso o usuário não tenha preenchido tudo
        endereco_final = endereco_final.replace(" |  | ", " | ").strip(" |")

        data = {
            "id": self.customer_id,
            "nome_razao_social": nome,
            "cpf_cnpj": cpf_cnpj_limpo,
            "telefone": telefone_limpo,
            "email": self.email_entry.get(),
            "endereco": endereco_final
        }

        try:
            new_or_updated_customer_id = customer_service.create_or_update_customer(data)

            if not self.customer_id:
                ui_effects.show_toast(self.master, "Cliente salvo com sucesso!", "success")
                if messagebox.askyesno("Veículo", "Deseja cadastrar um veículo para este cliente agora?"):
                    VehicleModal(self.master, customer_id=new_or_updated_customer_id).get_input()
            else:
                ui_effects.show_toast(self.master, "Cliente atualizado com sucesso!", "success")

            if self.on_save:
                self.on_save()

            ui_effects.fade_out_and_destroy(self)

        except ValueError as e:
            ui_effects.show_toast(self, str(e), "warning")
        except Exception as e:
            ui_effects.show_toast(self, f"Ocorreu um erro: {e}", "error")
