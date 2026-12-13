import customtkinter as ctk
from tkinter import messagebox
from erp_frontend import theme
from erp_backend.services import user_service
from erp_frontend.components import ui_effects

class UserModal(ctk.CTkToplevel):
    def __init__(self, master, user_id=None, on_save=None):
        super().__init__(master)
        self.withdraw()
        self.title("Editar Usuário" if user_id else "Novo Usuário")
        self.configure(fg_color=theme.BG)
        self.transient(master)
        self.grab_set()

        self.user_id = user_id
        self.on_save = on_save

        self.setup_ui()
        if self.user_id:
            self.load_data()

        self.bind("<Escape>", lambda e: self.close())
        self.protocol("WM_DELETE_WINDOW", self.close)
        self._show_window()

    def _show_window(self):
        ui_effects.show_modal(self, *theme.get_responsive_modal_size(self, "XL"))

    def close(self):
        ui_effects.fade_out_and_destroy(self)

    def setup_ui(self):
        frame = ctk.CTkFrame(self, **theme.card_frame_kwargs())
        frame.pack(fill="both", expand=True, padx=theme.SP_5, pady=theme.SP_5)

        ctk.CTkLabel(frame, text="Nome de Usuário:", font=theme.font_bold(13), text_color=theme.TEXT).pack(anchor="w", padx=theme.SP_4, pady=(theme.SP_4, 2))
        self.ent_username = ctk.CTkEntry(frame, **theme.entry_kwargs())
        self.ent_username.pack(fill="x", padx=theme.SP_4, pady=(0, theme.SP_3))

        ctk.CTkLabel(frame, text="Perfil:", font=theme.font_bold(13), text_color=theme.TEXT).pack(anchor="w", padx=theme.SP_4, pady=(0, 2))
        self.cb_profile = ctk.CTkOptionMenu(
            frame,
            values=["gerente", "caixa", "mecanico"],
            height=40,
            corner_radius=theme.RADIUS,
            font=theme.font_body(14),
            fg_color=theme.INPUT_BG,
            button_color=theme.SECONDARY,
            button_hover_color=theme.PRIMARY,
            command=self.on_profile_change,
        )
        self.cb_profile.pack(fill="x", padx=theme.SP_4, pady=(0, theme.SP_3))

        ctk.CTkLabel(frame, text="Comissão Padrão (%) [Ex: 40 para 40%]:", font=theme.font_bold(13), text_color=theme.TEXT).pack(anchor="w", padx=theme.SP_4, pady=(0, 2))
        self.ent_commission = ctk.CTkEntry(frame, **theme.entry_kwargs())
        self.ent_commission.insert(0, "40")
        self.ent_commission.pack(fill="x", padx=theme.SP_4, pady=(0, theme.SP_3))

        self.pass_frame = ctk.CTkFrame(frame, fg_color="transparent")
        self.pass_frame.pack(fill="x", pady=(0, theme.SP_5))

        lbl_pass = "Nova Senha (deixe em branco para não alterar):" if self.user_id else "Senha Inicial:"
        ctk.CTkLabel(self.pass_frame, text=lbl_pass, font=theme.font_bold(13), text_color=theme.TEXT).pack(anchor="w", padx=theme.SP_4, pady=(0, 2))
        self.ent_password = ctk.CTkEntry(self.pass_frame, show="*", **theme.entry_kwargs())
        self.ent_password.pack(fill="x", padx=theme.SP_4)

        self.btn_save = ctk.CTkButton(frame, text="✅ SALVAR USUÁRIO", height=44, command=self.save, **theme.btn_primary())
        self.btn_save.pack(fill="x", padx=theme.SP_4, pady=(0, theme.SP_4))

    def on_profile_change(self, value):
        if value == "mecanico":
            self.pass_frame.pack_forget()
        else:
            self.pass_frame.pack(fill="x", pady=(0, 20), before=self.btn_save)

    def load_data(self):
        from erp_backend.utils.db import fetchone
        user = fetchone("SELECT * FROM users WHERE id = ?", (self.user_id,))
        if user:
            self.ent_username.insert(0, user['username'])
            self.cb_profile.set(user['profile'])
            self.on_profile_change(user['profile'])
            com = (user['commission_rate'] or 0) * 100
            self.ent_commission.delete(0, 'end')
            self.ent_commission.insert(0, f"{com:.0f}")

    def save(self):
        username = self.ent_username.get().strip()
        if not username:
            ui_effects.show_toast(self, "Nome de usuário é obrigatório.", "error")
            return
            
        try:
            commission_val = float(self.ent_commission.get().replace(",", ".")) / 100.0
        except ValueError:
            commission_val = 0.0

        profile = self.cb_profile.get()
        password = self.ent_password.get().strip()
        if not self.user_id and not password and profile != "mecanico":
            ui_effects.show_toast(self, "Senha é obrigatória para novos usuários.", "warning")
            return

        data = {
            "username": username,
            "profile": self.cb_profile.get(),
            "commission_rate": commission_val,
            "password": password
        }

        try:
            user_service.create_or_update_user(data, self.user_id)
            ui_effects.show_toast(self.master, "Usuário salvo com sucesso!", "success")
            if getattr(self, 'on_save', None): self.on_save()
            self.close()
        except Exception as e:
            if 'UNIQUE' in str(e):
                ui_effects.show_toast(self, "Este nome de usuário já existe.", "error")
            else:
                ui_effects.show_toast(self, f"Erro: {e}", "error")
