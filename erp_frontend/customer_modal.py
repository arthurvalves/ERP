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

        self.bind("<Escape>", lambda e: self._close())
        self.protocol("WM_DELETE_WINDOW", self._close)
        self._show_window()

    def _show_window(self):
        from erp_frontend.components import ui_effects
        ui_effects.show_modal(self, *theme.get_responsive_modal_size(self, "XL"))

    def _close(self):
        from erp_frontend.components import ui_effects
        ui_effects.fade_out_and_destroy(self)

    def destroy(self):
        # Override destroy for fade out? Or just call fade_out_and_destroy where needed.
        super().destroy()

    def setup_ui(self):
        from erp_frontend.components import ui

        self.frame = ctk.CTkFrame(self, fg_color="transparent", corner_radius=0)
        self.frame.pack(fill="both", expand=True, padx=theme.SP_6, pady=theme.SP_5)

        # Cabeçalho do modal
        header = ui.PageHeader(
            self.frame,
            title="Editar Cliente" if self.customer_id else "Novo Cliente",
            subtitle="Preencha os dados cadastrais e endereço do cliente",
        )
        header.pack(fill="x", pady=(0, theme.SP_4))

        # Rodapé (empacotado antes das colunas para permanecer sempre visível)
        f_footer = ctk.CTkFrame(self.frame, fg_color="transparent", corner_radius=0)
        f_footer.pack(fill="x", side="bottom", pady=(theme.SP_4, 0))

        btn_salvar = ctk.CTkButton(
            f_footer,
            text="Salvar Cliente",
            height=42,
            width=160,
            command=self.save_customer,
            **theme.btn_primary(),
        )
        btn_salvar.pack(side="right", padx=(theme.SP_2, 0))

        btn_cancel = ctk.CTkButton(
            f_footer,
            text="Cancelar",
            height=42,
            width=120,
            command=self._close,
            **theme.btn_secondary(),
        )
        btn_cancel.pack(side="right")

        # Duas colunas em cards arredondados
        cols_frame = ctk.CTkFrame(self.frame, fg_color="transparent", corner_radius=0)
        cols_frame.pack(fill="both", expand=True)

        self.col_left = ui.Card(cols_frame)
        self.col_left.pack(side="left", fill="both", expand=True, padx=(0, theme.SP_3))

        self.col_right = ui.Card(cols_frame)
        self.col_right.pack(side="right", fill="both", expand=True, padx=(theme.SP_3, 0))

        # --- COLUNA ESQUERDA (Dados Principais) ---
        ctk.CTkLabel(
            self.col_left,
            text="Dados Principais",
            font=theme.font_heading(16),
            text_color=theme.PRIMARY,
        ).pack(anchor="w", padx=theme.SP_5, pady=(theme.SP_5, theme.SP_3))

        f_tipo = ctk.CTkFrame(self.col_left, fg_color="transparent", corner_radius=0)
        f_tipo.pack(fill="x", padx=theme.SP_5, pady=theme.SP_2)
        ctk.CTkLabel(f_tipo, text="Tipo de Cliente", font=theme.font_body(12), text_color=theme.TEXT_MUTED).pack(
            anchor="w", pady=(0, theme.SP_1)
        )
        self.cb_tipo = ctk.CTkOptionMenu(
            f_tipo,
            values=["Física", "Jurídica"],
            height=40,
            corner_radius=theme.RADIUS,
            fg_color=theme.CARD_ALT,
            button_color=theme.SECONDARY,
            button_hover_color=theme.PRIMARY,
            text_color=theme.TEXT,
            font=theme.font_body(14),
        )
        self.cb_tipo.pack(fill="x")

        f_doc = ctk.CTkFrame(self.col_left, fg_color="transparent", corner_radius=0)
        f_doc.pack(fill="x", padx=theme.SP_5, pady=theme.SP_2)
        self.lbl_cpf_cnpj = ctk.CTkLabel(f_doc, text="CPF / CNPJ", font=theme.font_body(12), text_color=theme.TEXT_MUTED)
        self.lbl_cpf_cnpj.pack(anchor="w", pady=(0, theme.SP_1))
        self.cpf_cnpj_entry = ctk.CTkEntry(
            f_doc,
            placeholder_text="000.000.000-00",
            **theme.entry_kwargs(fg_color=theme.CARD_ALT, border_color=theme.BORDER_SUBTLE),
        )
        self.cpf_cnpj_entry.pack(fill="x")
        self.cpf_cnpj_entry.bind("<KeyRelease>", self.on_cpf_cnpj_change)

        f_nome = ctk.CTkFrame(self.col_left, fg_color="transparent", corner_radius=0)
        f_nome.pack(fill="x", padx=theme.SP_5, pady=theme.SP_2)
        self.lbl_nome_razao = ctk.CTkLabel(
            f_nome,
            text="Nome Completo / Razão Social",
            font=theme.font_body(12),
            text_color=theme.TEXT_MUTED,
        )
        self.lbl_nome_razao.pack(anchor="w", pady=(0, theme.SP_1))
        self.nome_entry = ctk.CTkEntry(
            f_nome,
            placeholder_text="Nome do cliente",
            **theme.entry_kwargs(fg_color=theme.CARD_ALT, border_color=theme.BORDER_SUBTLE),
        )
        self.nome_entry.pack(fill="x")

        f_contato = ctk.CTkFrame(self.col_left, fg_color="transparent", corner_radius=0)
        f_contato.pack(fill="x", padx=theme.SP_5, pady=theme.SP_2)

        f_tel = ctk.CTkFrame(f_contato, fg_color="transparent", corner_radius=0)
        f_tel.pack(side="left", fill="x", expand=True, padx=(0, theme.SP_2))
        ctk.CTkLabel(f_tel, text="Telefone", font=theme.font_body(12), text_color=theme.TEXT_MUTED).pack(
            anchor="w", pady=(0, theme.SP_1)
        )
        self.telefone_entry = ctk.CTkEntry(
            f_tel,
            placeholder_text="(00) 00000-0000",
            **theme.entry_kwargs(fg_color=theme.CARD_ALT, border_color=theme.BORDER_SUBTLE),
        )
        self.telefone_entry.pack(fill="x")
        self.telefone_entry.bind("<KeyRelease>", self.on_phone_change)

        f_email = ctk.CTkFrame(f_contato, fg_color="transparent", corner_radius=0)
        f_email.pack(side="left", fill="x", expand=True, padx=(theme.SP_2, 0))
        ctk.CTkLabel(f_email, text="Email", font=theme.font_body(12), text_color=theme.TEXT_MUTED).pack(
            anchor="w", pady=(0, theme.SP_1)
        )
        self.email_entry = ctk.CTkEntry(
            f_email,
            placeholder_text="email@exemplo.com",
            **theme.entry_kwargs(fg_color=theme.CARD_ALT, border_color=theme.BORDER_SUBTLE),
        )
        self.email_entry.pack(fill="x")

        # --- COLUNA DIREITA (Endereço) ---
        ctk.CTkLabel(
            self.col_right,
            text="Endereço",
            font=theme.font_heading(16),
            text_color=theme.PRIMARY,
        ).pack(anchor="w", padx=theme.SP_5, pady=(theme.SP_5, theme.SP_3))

        f_cep = ctk.CTkFrame(self.col_right, fg_color="transparent", corner_radius=0)
        f_cep.pack(fill="x", padx=theme.SP_5, pady=theme.SP_2)

        f_cep_in = ctk.CTkFrame(f_cep, fg_color="transparent", corner_radius=0)
        f_cep_in.pack(side="left", fill="x", expand=True, padx=(0, theme.SP_2))
        ctk.CTkLabel(f_cep_in, text="CEP", font=theme.font_body(12), text_color=theme.TEXT_MUTED).pack(
            anchor="w", pady=(0, theme.SP_1)
        )
        self.cep_entry = ctk.CTkEntry(
            f_cep_in,
            placeholder_text="00000-000",
            **theme.entry_kwargs(fg_color=theme.CARD_ALT, border_color=theme.BORDER_SUBTLE),
        )
        self.cep_entry.pack(fill="x")
        self.cep_entry.bind("<KeyRelease>", self.on_cep_change)

        btn_busca_cep = ctk.CTkButton(
            f_cep,
            text="Buscar",
            width=86,
            height=40,
            command=self.buscar_cep,
            **theme.btn_secondary(),
        )
        btn_busca_cep.pack(side="right", anchor="s")

        f_rua = ctk.CTkFrame(self.col_right, fg_color="transparent", corner_radius=0)
        f_rua.pack(fill="x", padx=theme.SP_5, pady=theme.SP_2)

        f_end = ctk.CTkFrame(f_rua, fg_color="transparent", corner_radius=0)
        f_end.pack(side="left", fill="x", expand=True, padx=(0, theme.SP_2))
        ctk.CTkLabel(f_end, text="Endereço", font=theme.font_body(12), text_color=theme.TEXT_MUTED).pack(
            anchor="w", pady=(0, theme.SP_1)
        )
        self.rua_entry = ctk.CTkEntry(
            f_end,
            placeholder_text="Rua, número",
            **theme.entry_kwargs(fg_color=theme.CARD_ALT, border_color=theme.BORDER_SUBTLE),
        )
        self.rua_entry.pack(fill="x")

        f_num = ctk.CTkFrame(f_rua, fg_color="transparent", corner_radius=0)
        f_num.pack(side="left", fill="x", expand=True, padx=(theme.SP_2, 0))
        ctk.CTkLabel(f_num, text="Referência / Número", font=theme.font_body(12), text_color=theme.TEXT_MUTED).pack(
            anchor="w", pady=(0, theme.SP_1)
        )
        self.ref_entry = ctk.CTkEntry(
            f_num,
            placeholder_text="Complemento ou referência",
            **theme.entry_kwargs(fg_color=theme.CARD_ALT, border_color=theme.BORDER_SUBTLE),
        )
        self.ref_entry.pack(fill="x")

        f_bairro_cid = ctk.CTkFrame(self.col_right, fg_color="transparent", corner_radius=0)
        f_bairro_cid.pack(fill="x", padx=theme.SP_5, pady=theme.SP_2)

        f_bairro = ctk.CTkFrame(f_bairro_cid, fg_color="transparent", corner_radius=0)
        f_bairro.pack(side="left", fill="x", expand=True, padx=(0, theme.SP_2))
        ctk.CTkLabel(f_bairro, text="Bairro", font=theme.font_body(12), text_color=theme.TEXT_MUTED).pack(
            anchor="w", pady=(0, theme.SP_1)
        )
        self.ent_bairro = ctk.CTkEntry(
            f_bairro,
            placeholder_text="Bairro",
            **theme.entry_kwargs(fg_color=theme.CARD_ALT, border_color=theme.BORDER_SUBTLE),
        )
        self.ent_bairro.pack(fill="x")

        f_cid = ctk.CTkFrame(f_bairro_cid, fg_color="transparent", corner_radius=0)
        f_cid.pack(side="left", fill="x", expand=True, padx=(theme.SP_2, 0))
        ctk.CTkLabel(f_cid, text="Cidade / UF", font=theme.font_body(12), text_color=theme.TEXT_MUTED).pack(
            anchor="w", pady=(0, theme.SP_1)
        )
        self.cidade_entry = ctk.CTkEntry(
            f_cid,
            placeholder_text="Bairro, Cidade - UF",
            **theme.entry_kwargs(fg_color=theme.CARD_ALT, border_color=theme.BORDER_SUBTLE),
        )
        self.cidade_entry.pack(fill="x")

    def buscar_cep(self):
        raw = self.cep_entry.get().strip()
        digits = re.sub(r'\D', '', raw)
        if len(digits) == 8:
            formatted = validators.format_cep(digits)
            self.cep_entry.delete(0, 'end')
            self.cep_entry.insert(0, formatted)
            validators.fetch_cep(formatted, self.on_cep_result)

    def open_vehicles(self):
        from erp_frontend.modals.customer_vehicle_modal import CustomerVehiclesModal
        CustomerVehiclesModal(self, customer_id=self.customer_id, customer_name=self.nome_entry.get().strip())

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
            
            endereco = (customer.endereco or "").strip()
            if endereco:
                parts = [p.strip() for p in endereco.split(" | ") if p.strip()]
                positional = []
                cep_val = ""
                ref_val = ""
                for part in parts:
                    if part.startswith("CEP:"):
                        val = part[len("CEP:"):].strip()
                        if val and not cep_val:
                            cep_val = val
                    elif part.startswith("Ref:"):
                        val = part[len("Ref:"):].strip()
                        if val and not ref_val:
                            ref_val = val
                    else:
                        positional.append(part)
                if len(positional) >= 1:
                    self.rua_entry.insert(0, positional[0])
                if len(positional) >= 2:
                    self.cidade_entry.insert(0, positional[1])
                if cep_val:
                    self.cep_entry.insert(0, cep_val)
                if ref_val:
                    self.ref_entry.insert(0, ref_val)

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

        # Junta apenas os pedaços não-vazios do endereço para salvar no banco
        rua = self.rua_entry.get().strip()
        cidade = self.cidade_entry.get().strip()
        cep = self.cep_entry.get().strip()
        ref = self.ref_entry.get().strip()

        parts = []
        if rua:
            parts.append(rua)
        if cidade:
            parts.append(cidade)
        if cep:
            parts.append(f"CEP: {cep}")
        if ref:
            parts.append(f"Ref: {ref}")
        endereco_final = " | ".join(parts)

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
