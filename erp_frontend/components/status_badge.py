import customtkinter as ctk
from erp_frontend import theme

class StatusBadge(ctk.CTkFrame):
    \"\"\"
    Um componente de badge reutilizável para exibir status (ex: OK, BAIXO, ABERTA).
    \"\"\"
    def __init__(self, master, text: str, kind: str = "pending", **kwargs):
        bg_color, fg_color = theme.badge_colors(kind)
        
        super().__init__(
            master, 
            fg_color=bg_color,
            corner_radius=4,
            **kwargs
        )
        
        self.label = ctk.CTkLabel(
            self,
            text=text.upper(),
            font=theme.font_bold(11),
            text_color=fg_color
        )
        self.label.pack(padx=8, pady=2)

    def set_status(self, text: str, kind: str):
        bg_color, fg_color = theme.badge_colors(kind)
        self.configure(fg_color=bg_color)
        self.label.configure(text=text.upper(), text_color=fg_color)
