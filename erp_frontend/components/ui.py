import customtkinter as ctk
from typing import Optional, Callable
from erp_frontend import theme

# Map of common icons to Windows Segoe Fluent Icons or simple texts
ICONS = {
    "search": "🔍",
    "add": "➕",
    "edit": "✏️",
    "delete": "🗑️",
    "save": "💾",
    "close": "❌",
    "back": "⬅️",
    "forward": "➡️",
    "check": "✅",
    "warning": "⚠️",
    "info": "ℹ️",
    "filter": "🎛️",
    "print": "🖨️",
    "export": "📤",
    "refresh": "🔄",
    "settings": "⚙️",
    "user": "👤",
    "vehicle": "🚘",
    "money": "💵",
    "cart": "🛒",
    "box": "📦",
    "wrench": "🔧",
    "calendar": "📅",
}

def icon_font(size=14):
    return ("Segoe UI Emoji", size)

def icon_glyph(icon_name: str) -> str:
    return ICONS.get(icon_name, "")

class Card(ctk.CTkFrame):
    """Container padronizado para agrupamento de informações."""
    def __init__(self, master, border_color=None, **kwargs):
        super().__init__(master, **theme.card_frame_kwargs(border_color=border_color), **kwargs)

class PageHeader(ctk.CTkFrame):
    """Cabeçalho padronizado para as telas de lista."""
    def __init__(self, master, title: str, subtitle: Optional[str] = None, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        
        self.left_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.left_frame.pack(side="left", fill="y")
        
        self.lbl_title = ctk.CTkLabel(self.left_frame, text=title, font=theme.font_title(24), text_color=theme.TEXT)
        self.lbl_title.pack(anchor="w")
        
        if subtitle:
            self.lbl_subtitle = ctk.CTkLabel(self.left_frame, text=subtitle, font=theme.font_body(14), text_color=theme.TEXT_MUTED)
            self.lbl_subtitle.pack(anchor="w", pady=(theme.SP_1, 0))
            
        self.actions_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.actions_frame.pack(side="right", fill="y", pady=(theme.SP_2, 0))

class StatCard(Card):
    """Card compacto de estatísticas."""
    def __init__(self, master, title: str, value: str, icon: str = "", **kwargs):
        super().__init__(master, **kwargs)
        self.configure(height=80)
        self.pack_propagate(False)
        
        content = ctk.CTkFrame(self, fg_color="transparent")
        content.pack(fill="both", expand=True, padx=theme.SP_4, pady=theme.SP_3)
        
        top_frame = ctk.CTkFrame(content, fg_color="transparent")
        top_frame.pack(fill="x")
        
        lbl_title = ctk.CTkLabel(top_frame, text=title.upper(), font=theme.font_bold(11), text_color=theme.TEXT_MUTED)
        lbl_title.pack(side="left")
        
        if icon:
            lbl_icon = ctk.CTkLabel(top_frame, text=icon_glyph(icon), font=icon_font(12), text_color=theme.TEXT_MUTED)
            lbl_icon.pack(side="right")
            
        self.lbl_value = ctk.CTkLabel(content, text=value, font=theme.font_title(20), text_color=theme.TEXT)
        self.lbl_value.pack(side="left", pady=(theme.SP_1, 0))

class Badge(ctk.CTkFrame):
    """Badge colorido para status."""
    def __init__(self, master, text: str, kind: str = "pending", **kwargs):
        bg, fg = theme.badge_colors(kind)
        super().__init__(master, fg_color=bg, corner_radius=theme.RADIUS, **kwargs)
        self.lbl = ctk.CTkLabel(self, text=text.upper(), font=theme.font_bold(11), text_color=fg)
        self.lbl.pack(padx=theme.SP_2, pady=theme.SP_1)

class EmptyState(ctk.CTkFrame):
    """Estado vazio padronizado para listas/tabelas."""
    def __init__(self, master, icon: str = "box", title: str = "Nenhum registro encontrado", subtitle: str = "Tente ajustar sua busca ou criar um novo item.", **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        
        lbl_icon = ctk.CTkLabel(self, text=icon_glyph(icon), font=icon_font(48), text_color=theme.SECONDARY)
        lbl_icon.pack(pady=(theme.SP_6, theme.SP_3))
        
        lbl_title = ctk.CTkLabel(self, text=title, font=theme.font_heading(16), text_color=theme.TEXT)
        lbl_title.pack(pady=(0, theme.SP_1))
        
        lbl_subtitle = ctk.CTkLabel(self, text=subtitle, font=theme.font_body(14), text_color=theme.TEXT_MUTED)
        lbl_subtitle.pack()

class SearchEntry(ctk.CTkEntry):
    """Barra de busca com debounce integrado."""
    def __init__(self, master, on_search: Callable[[str], None], delay_ms: int = 300, placeholder_text: str = "Buscar...", **kwargs):
        super().__init__(master, placeholder_text=placeholder_text, **theme.entry_kwargs(), **kwargs)
        self.on_search = on_search
        self.delay_ms = delay_ms
        self._timer = None
        self.bind("<KeyRelease>", self._schedule_search)
        
    def _schedule_search(self, event=None):
        if self._timer:
            self.after_cancel(self._timer)
        self._timer = self.after(self.delay_ms, self._execute_search)
        
    def _execute_search(self):
        val = self.get().strip()
        self.on_search(val)

class NavItem(ctk.CTkButton):
    """Item de navegação lateral padronizado."""
    def __init__(self, master, text: str, command, icon: str = "", active: bool = False, **kwargs):
        fg_color = theme.PRIMARY if active else "transparent"
        text_color = theme.PRIMARY_FOREGROUND if active else theme.TEXT_MUTED
        hover_color = theme.PRIMARY_HOVER if active else theme.SECONDARY
        
        prefix = f"{icon_glyph(icon)}  " if icon else ""
        super().__init__(
            master, 
            text=f"{prefix}{text}", 
            command=command,
            fg_color=fg_color,
            text_color=text_color,
            hover_color=hover_color,
            font=theme.font_bold(14),
            anchor="w",
            height=40,
            corner_radius=theme.RADIUS,
            **kwargs
        )
        
class BarChart(ctk.CTkFrame):
    """Placeholder de gráfico de barras em CTk puro (sem matplotlib)."""
    def __init__(self, master, data, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        # Implementação minimalista de barras
        if not data:
            EmptyState(self, title="Sem dados", subtitle="Nenhum dado para o período").pack(expand=True)
            return
            
        max_val = max(v for k, v in data.items()) or 1
        for key, val in data.items():
            f = ctk.CTkFrame(self, fg_color="transparent")
            f.pack(fill="x", pady=theme.SP_1)
            
            ctk.CTkLabel(f, text=str(key), font=theme.font_body(12), width=60, anchor="e").pack(side="left", padx=(0, theme.SP_2))
            
            bar_w = int((val / max_val) * 200)
            if bar_w > 0:
                bar = ctk.CTkFrame(f, fg_color=theme.PRIMARY, height=12, width=bar_w, corner_radius=2)
                bar.pack(side="left")
                bar.pack_propagate(False)
            
            ctk.CTkLabel(f, text=f"{val}", font=theme.font_body(11), text_color=theme.TEXT_MUTED).pack(side="left", padx=(theme.SP_2, 0))

class LineChart(ctk.CTkFrame):
    """Placeholder de gráfico de linha em CTk puro (usando Canvas)."""
    def __init__(self, master, data, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        if not data:
            EmptyState(self, title="Sem dados").pack(expand=True)
            return
        # Simple rendering for now to replace matplotlib dependency
        ctk.CTkLabel(self, text="(Gráfico de Linha Simplificado)", text_color=theme.TEXT_MUTED).pack(pady=theme.SP_4)
