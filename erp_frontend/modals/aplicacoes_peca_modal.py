import customtkinter as ctk
from erp_frontend import theme
from erp_frontend.components import ui_effects
from erp_backend.services.catalogo_tecnico_service import buscar_aplicacoes_da_peca

class ModalAplicacoesPeca(ctk.CTkToplevel):
    def __init__(self, master, referencia_texto):
        super().__init__(master)
        self.configure(fg_color=theme.BG)
        self.withdraw()
        
        # Limpa o texto da referência primária (antes da barra, se houver) para exibição do título
        codigo_principal = referencia_texto.split('/')[0].strip() if referencia_texto else "Desconhecido"

        self.title(f"Aplicações Compatíveis")
        self.transient(master)
        self.grab_set()

        self.referencia_texto = referencia_texto
        self.codigo_principal = codigo_principal

        self._setup_ui()
        
        self.bind("<Escape>", lambda e: self.close())
        self.after(10, self._show_window)

    def _show_window(self):
        ui_effects.center_window(self, 600, 500)
        ui_effects.fade_in(self)

    def close(self):
        ui_effects.fade_out_and_destroy(self)

    def _setup_ui(self):
        from erp_frontend.components import ui

        # Header
        header_frame = ui.Card(self)
        header_frame.pack(fill="x", padx=theme.SP_4, pady=(theme.SP_4, theme.SP_2))

        ctk.CTkLabel(header_frame, text="🔍", font=(theme.FONT_FAMILY, 34)).pack(side="left", padx=(theme.SP_4, theme.SP_3), pady=theme.SP_3)

        info_frame = ctk.CTkFrame(header_frame, fg_color="transparent")
        info_frame.pack(side="left", fill="x", expand=True, pady=theme.SP_3)

        ctk.CTkLabel(info_frame, text="Veículos Compatíveis com:", font=theme.font_body(13), text_color=theme.TEXT_MUTED, anchor="w").pack(fill="x")
        ctk.CTkLabel(info_frame, text=self.codigo_principal, font=theme.font_title(20), text_color=theme.PRIMARY, anchor="w").pack(fill="x")

        # Buscar do banco de dados
        aplicacoes = buscar_aplicacoes_da_peca(self.referencia_texto)

        # Lista
        scroll_frame = ctk.CTkScrollableFrame(
            self,
            fg_color=theme.CARD,
            corner_radius=theme.RADIUS_CARD,
            border_width=1,
            border_color=theme.BORDER_SUBTLE,
        )
        scroll_frame.pack(fill="both", expand=True, padx=theme.SP_4, pady=(theme.SP_2, theme.SP_3))

        if not aplicacoes:
            ctk.CTkLabel(scroll_frame, text="Nenhuma aplicação encontrada no banco de dados.",
                         font=theme.font_body(14), text_color=theme.TEXT_MUTED).pack(pady=40)
        else:
            ctk.CTkLabel(scroll_frame, text=f"Total: {len(aplicacoes)} veículos",
                         font=theme.font_bold(12), text_color=theme.TEXT_MUTED, anchor="w").pack(fill="x", padx=10, pady=(10, 5))

            for app in aplicacoes:
                item_frame = ctk.CTkFrame(scroll_frame, fg_color="transparent")
                item_frame.pack(fill="x", padx=10, pady=2)

                ctk.CTkLabel(item_frame, text="🚗", font=theme.font_body(16)).pack(side="left", padx=(0, 10))
                ctk.CTkLabel(item_frame, text=app, font=theme.font_body(14), anchor="w").pack(side="left", fill="x", expand=True)

                ctk.CTkFrame(scroll_frame, fg_color=theme.BORDER_SUBTLE, height=1).pack(fill="x", padx=10, pady=2)

        # Botão Fechar
        footer_frame = ctk.CTkFrame(self, fg_color="transparent")
        footer_frame.pack(fill="x", padx=theme.SP_4, pady=(0, theme.SP_4))

        btn_close = ctk.CTkButton(footer_frame, text="FECHAR", width=120, height=38,
                                  command=self.close, **theme.btn_secondary())
        btn_close.pack(side="right")
