import ctypes
import sys
import tkinter as tk
import customtkinter as ctk
from erp_frontend import theme
from erp_frontend import utils_perf


def _apply_windows_rounded_corners(window):
    """Aplica cantos arredondados nativos via DWM no Windows 11 (com fallback silencioso)."""
    if sys.platform != "win32":
        return
    try:
        hwnd = ctypes.windll.user32.GetParent(window.winfo_id())
        if not hwnd:
            hwnd = window.winfo_id()
        DWMWA_WINDOW_CORNER_PREFERENCE = 33
        DWMWCP_ROUND = 2
        pref = ctypes.c_int(DWMWCP_ROUND)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(
            hwnd,
            DWMWA_WINDOW_CORNER_PREFERENCE,
            ctypes.byref(pref),
            ctypes.sizeof(pref),
        )
    except Exception:
        pass


def _get_window_scaling(window) -> float:
    """Retorna o fator de escala de janela do CustomTkinter (ex: 1.0, 1.25, 1.5)."""
    try:
        scale = float(ctk.ScalingTracker.get_window_scaling(window))
        return scale if scale > 0 else 1.0
    except Exception:
        return 1.0


def center_window(window, width, height):
    """Centraliza a janela considerando a escala DPI do CustomTkinter no Windows.

    CTkToplevel.geometry("WxH+X+Y") multiplica W e H por window_scaling, mas
    mantém X e Y em pixels físicos. Portanto:
    - garantimos que W*scale e H*scale caibam na área útil da tela;
    - calculamos X e Y usando a largura/altura física (W*scale, H*scale)
      relativas à janela principal (se visível) ou à tela.
    """
    if not window or not window.winfo_exists():
        return
    try:
        scale = _get_window_scaling(window)
        screen_w = window.winfo_screenwidth()
        screen_h = window.winfo_screenheight()

        # Limita tamanho lógico para que a janela física nunca ultrapasse a tela
        max_logical_w = max(320, int((screen_w - 40) / scale))
        max_logical_h = max(240, int((screen_h - 80) / scale))
        w = min(int(width), max_logical_w)
        h = min(int(height), max_logical_h)

        phys_w = round(w * scale)
        phys_h = round(h * scale)

        # Centraliza em relação à janela principal (MainWindow) se disponível,
        # mantendo sempre dentro dos limites da tela.
        cx = screen_w // 2
        cy = screen_h // 2
        try:
            parent = window.master.winfo_toplevel() if window.master else None
            if parent and parent is not window and parent.winfo_exists() and parent.winfo_viewable():
                pw = parent.winfo_width()
                ph = parent.winfo_height()
                if pw > 100 and ph > 100:
                    cx = parent.winfo_rootx() + (pw // 2)
                    cy = parent.winfo_rooty() + (ph // 2)
        except tk.TclError:
            pass

        x = max(0, min(screen_w - phys_w, cx - (phys_w // 2)))
        y = max(0, min(screen_h - phys_h, cy - (phys_h // 2)))
        window.geometry(f"{w}x{h}+{x}+{y}")
    except tk.TclError:
        pass


def show_modal(window, width, height):
    """Posiciona e exibe um modal já construído em uma única passagem (sem flicker)."""
    if not window or not window.winfo_exists():
        return
    with utils_perf.measure(f"show_modal:{window.__class__.__name__}"):
        center_window(window, width, height)
        fade_in(window)


def fade_in(window, step=None, delay=None):
    """Exibe CTkToplevel instantaneamente (ANIMATIONS_ENABLED=False) ou com fade curto."""
    if not window or not window.winfo_exists():
        return
    with utils_perf.measure(f"fade_in:{window.__class__.__name__}"):
        if not getattr(theme, "ANIMATIONS_ENABLED", False):
            try:
                window.deiconify()
                _apply_windows_rounded_corners(window)
                window.lift()
            except tk.TclError:
                pass
            return

        # Fade curto (<= FADE_MS, ~4 passos) quando habilitado
        fade_ms = max(40, min(120, int(getattr(theme, "FADE_MS", 90))))
        steps = 4
        eff_step = step if step is not None else (1.0 / steps)
        eff_delay = delay if delay is not None else max(10, fade_ms // steps)

        try:
            window.attributes("-alpha", 0.0)
            window.deiconify()
            _apply_windows_rounded_corners(window)
        except tk.TclError:
            return

        def _fade(alpha):
            if not window.winfo_exists():
                return
            try:
                alpha += eff_step
                if alpha >= 1.0:
                    window.attributes("-alpha", 1.0)
                else:
                    window.attributes("-alpha", alpha)
                    window.after(eff_delay, lambda: _fade(alpha))
            except tk.TclError:
                pass

        _fade(0.0)


def fade_out_and_destroy(window, step=None, delay=None):
    """Fecha janela instantaneamente (ANIMATIONS_ENABLED=False) ou com fade curto seguro."""
    if not window or not window.winfo_exists():
        return
    with utils_perf.measure(f"fade_out:{window.__class__.__name__}"):
        if not getattr(theme, "ANIMATIONS_ENABLED", False):
            try:
                window.destroy()
            except tk.TclError:
                pass
            return

        fade_ms = max(40, min(120, int(getattr(theme, "FADE_MS", 90))))
        steps = 4
        eff_step = step if step is not None else (1.0 / steps)
        eff_delay = delay if delay is not None else max(10, fade_ms // steps)

        def _fade(alpha):
            if not window.winfo_exists():
                return
            try:
                alpha -= eff_step
                if alpha <= 0.0:
                    window.destroy()
                else:
                    window.attributes("-alpha", alpha)
                    window.after(eff_delay, lambda: _fade(alpha))
            except tk.TclError:
                pass

        try:
            current_alpha = float(window.attributes("-alpha") or 1.0)
        except (tk.TclError, ValueError, TypeError):
            current_alpha = 1.0
        _fade(current_alpha)


class ToastNotification(ctk.CTkToplevel):
    """Notificação flutuante arredondada com fade seguro."""
    def __init__(self, master, message, type="success", duration=3000):
        super().__init__(master)

        self.overrideredirect(True)
        self.attributes("-topmost", True)

        if type == "success":
            bg_color = theme.SUCCESS
            text_color = theme.SUCCESS_FOREGROUND
            icon = "✅ "
        elif type == "error":
            bg_color = theme.DANGER
            text_color = theme.TEXT
            icon = "❌ "
        elif type == "warning":
            bg_color = theme.WARNING
            text_color = theme.PRIMARY_FOREGROUND
            icon = "⚠️ "
        else:
            bg_color = theme.INFO
            text_color = theme.TEXT
            icon = "ℹ️ "

        self.configure(fg_color=bg_color)

        frame = ctk.CTkFrame(self, fg_color=bg_color, corner_radius=theme.RADIUS_PILL, border_width=0)
        frame.pack(fill="both", expand=True, padx=4, pady=4)

        ctk.CTkLabel(
            frame,
            text=icon + str(message),
            font=theme.font_bold(13),
            text_color=text_color,
        ).pack(padx=20, pady=8)

        self.update_idletasks()
        scale = _get_window_scaling(self)
        phys_w = self.winfo_reqwidth()
        phys_h = self.winfo_reqheight()
        logical_w = max(1, round(phys_w / scale))
        logical_h = max(1, round(phys_h / scale))
        screen_width = self.winfo_screenwidth()
        x = max(0, (screen_width - phys_w) // 2)
        y = 48
        self.geometry(f"{logical_w}x{logical_h}+{x}+{y}")

        _apply_windows_rounded_corners(self)

        if getattr(theme, "ANIMATIONS_ENABLED", False):
            self.attributes("-alpha", 0.0)
            self.fade_in_toast()
            self.after(duration, self.fade_out_toast)
        else:
            self.after(duration, self._destroy_safe)

    def _destroy_safe(self):
        if self.winfo_exists():
            try:
                self.destroy()
            except tk.TclError:
                pass

    def fade_in_toast(self, alpha=0.0):
        if not self.winfo_exists():
            return
        try:
            alpha += 0.25
            if alpha >= 0.96:
                self.attributes("-alpha", 0.96)
            else:
                self.attributes("-alpha", alpha)
                self.after(15, lambda: self.fade_in_toast(alpha))
        except tk.TclError:
            pass

    def fade_out_toast(self, alpha=0.96):
        if not self.winfo_exists():
            return
        try:
            alpha -= 0.25
            if alpha <= 0.0:
                self.destroy()
            else:
                self.attributes("-alpha", alpha)
                self.after(15, lambda: self.fade_out_toast(alpha))
        except tk.TclError:
            pass


def show_toast(master, message, type="success", duration=3000):
    if master and hasattr(master, "winfo_exists") and not master.winfo_exists():
        return
    ToastNotification(master, message, type, duration)
