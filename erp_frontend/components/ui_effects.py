import customtkinter as ctk
from erp_frontend import theme

def center_window(window, width, height):
    """Centraliza a janela e esconde ela temporariamente para evitar flicker."""
    window.withdraw()
    window.update_idletasks()
    
    screen_width = window.winfo_screenwidth()
    screen_height = window.winfo_screenheight()
    
    x = (screen_width // 2) - (width // 2)
    y = (screen_height // 2) - (height // 2)
    
    window.geometry(f'{width}x{height}+{x}+{y}')

def fade_in(window, step=0.05, delay=10):
    """Animação de fade-in para CTkToplevel."""
    window.attributes("-alpha", 0.0)
    window.deiconify()
    
    def _fade(alpha):
        alpha += step
        if alpha >= 1.0:
            window.attributes("-alpha", 1.0)
        else:
            window.attributes("-alpha", alpha)
            window.after(delay, lambda: _fade(alpha))
            
    _fade(0.0)

def fade_out_and_destroy(window, step=0.1, delay=10):
    """Animação de fade-out antes de destruir a janela."""
    def _fade(alpha):
        alpha -= step
        if alpha <= 0.0:
            window.destroy()
        else:
            window.attributes("-alpha", alpha)
            window.after(delay, lambda: _fade(alpha))
            
    current_alpha = window.attributes("-alpha")
    _fade(current_alpha if current_alpha else 1.0)

class ToastNotification(ctk.CTkToplevel):
    """Notificação não bloqueante que desce do topo da tela."""
    def __init__(self, master, message, type="success", duration=3000):
        super().__init__(master)
        
        # Configurações para fazer a janela flutuar sem bordas
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.attributes("-alpha", 0.0)
        
        # Escolhe a cor baseada no tipo
        if type == "success":
            bg_color = theme.SUCCESS
            text_color = "#000000"
            icon = "✅ "
        elif type == "error":
            bg_color = theme.DANGER
            text_color = "#ffffff"
            icon = "❌ "
        elif type == "warning":
            bg_color = theme.WARNING
            text_color = "#000000"
            icon = "⚠️ "
        else:
            bg_color = theme.INFO
            text_color = "#ffffff"
            icon = "ℹ️ "
            
        self.configure(fg_color=bg_color)
        
        frame = ctk.CTkFrame(self, fg_color=bg_color, corner_radius=8)
        frame.pack(fill="both", expand=True, padx=10, pady=10)
        
        ctk.CTkLabel(frame, text=icon + message, font=theme.font_bold(14), text_color=text_color).pack(padx=20, pady=5)
        
        # Posicionamento no topo da tela
        self.update_idletasks()
        width = self.winfo_reqwidth()
        height = self.winfo_reqheight()
        screen_width = self.winfo_screenwidth()
        x = (screen_width // 2) - (width // 2)
        y = 50 # 50 pixels do topo
        self.geometry(f'{width}x{height}+{x}+{y}')
        
        # Inicia a animação de entrada
        self.fade_in_toast()
        
        # Agenda a destruição
        self.after(duration, self.fade_out_toast)

    def fade_in_toast(self, alpha=0.0):
        alpha += 0.1
        if alpha >= 0.95: # Ligeiramente translúcido
            self.attributes("-alpha", 0.95)
        else:
            self.attributes("-alpha", alpha)
            self.after(15, lambda: self.fade_in_toast(alpha))

    def fade_out_toast(self, alpha=0.95):
        alpha -= 0.1
        if alpha <= 0.0:
            self.destroy()
        else:
            self.attributes("-alpha", alpha)
            self.after(15, lambda: self.fade_out_toast(alpha))

def show_toast(master, message, type="success", duration=3000):
    ToastNotification(master, message, type, duration)
