"""
Design system central do miniERP (customtkinter).

Paleta e tokens extraídos do protótipo de referência (Next.js + Tailwind,
tema dark com destaque âmbar). Todas as telas devem importar as constantes
daqui em vez de usar hex-codes soltos, para manter consistência visual e
facilitar manutenção futura.
"""

# --- Paleta base (dark mode) ---------------------------------------------
BG = "#1e1e1e"                 # fundo geral das telas
SIDEBAR_BG = "#161616"         # fundo da navegação lateral
CARD = "#2a2a2a"               # cards / painéis / cabeçalhos de tabela
CARD_ALT = "#232323"
CARD_HOVER = "#333333"           # variação de card (tabelas, linhas)
SECONDARY = "#404040"          # bordas, superfícies secundárias, top bar
INPUT_BG = "#2a2a2a"

PRIMARY = "#F5B800"            # cor de marca / destaque (âmbar)
PRIMARY_HOVER = "#d9a400"
PRIMARY_FOREGROUND = "#161616" # texto sobre a cor primária

TEXT = "#ffffff"
TEXT_MUTED = "#a0a0a0"

SUCCESS = "#22c55e"
SUCCESS_HOVER = "#16a34a"
DANGER = "#ef4444"
DANGER_HOVER = "#dc2626"
WARNING = "#F5B800"
INFO = "#3b82f6"

# Cores usadas em badges (fundo translúcido simulado com tom sólido escuro
# + texto colorido, já que customtkinter não suporta opacidade real)
BADGE_SUCCESS_BG = "#14321f"
BADGE_SUCCESS_FG = "#4ade80"
BADGE_WARNING_BG = "#332a05"
BADGE_WARNING_FG = "#F5B800"
BADGE_DANGER_BG = "#3a1414"
BADGE_DANGER_FG = "#f87171"
BADGE_INFO_BG = "#132234"
BADGE_INFO_FG = "#60a5fa"
BADGE_PENDING_BG = "#333333"
BADGE_PENDING_FG = "#a0a0a0"

# --- Tipografia ------------------------------------------------------------
import os
import ctypes

try:
    font_path_reg = os.path.abspath(os.path.join(os.path.dirname(__file__), 'assets', 'fonts', 'Poppins-Regular.ttf'))
    font_path_bold = os.path.abspath(os.path.join(os.path.dirname(__file__), 'assets', 'fonts', 'Poppins-SemiBold.ttf'))
    # FR_PRIVATE = 0x10 -> font available only to this process
    ctypes.windll.gdi32.AddFontResourceExW(font_path_reg, 0x10, 0)
    ctypes.windll.gdi32.AddFontResourceExW(font_path_bold, 0x10, 0)
    FONT_FAMILY = "Poppins"
except Exception as e:
    print("Warning: Could not load custom fonts.", e)
    FONT_FAMILY = "Segoe UI"

FONT_MONO = "Consolas"

def font_title(size=28):
    return (FONT_FAMILY, size, "bold")

def font_heading(size=18):
    return (FONT_FAMILY, size, "bold")

def font_body(size=14):
    return (FONT_FAMILY, size)

def font_bold(size=14):
    return (FONT_FAMILY, size, "bold")

def font_mono(size=16):
    return (FONT_MONO, size, "bold")

# --- Raios / espaçamento padrão --------------------------------------------
RADIUS = 8
RADIUS_LG = 12

# --- Helpers de botão -------------------------------------------------------
# Uso: ctk.CTkButton(parent, text="SALVAR", **btn_primary())
def btn_primary(**overrides):
    cfg = dict(
        fg_color=PRIMARY,
        hover_color=PRIMARY_HOVER,
        text_color=PRIMARY_FOREGROUND,
        font=font_bold(14),
        corner_radius=RADIUS,
    )
    cfg.update(overrides)
    return cfg

def btn_success(**overrides):
    cfg = dict(
        fg_color=SUCCESS,
        hover_color=SUCCESS_HOVER,
        text_color="#0b1f12",
        font=font_bold(14),
        corner_radius=RADIUS,
    )
    cfg.update(overrides)
    return cfg

def btn_danger(**overrides):
    cfg = dict(
        fg_color=DANGER,
        hover_color=DANGER_HOVER,
        text_color="#ffffff",
        font=font_bold(14),
        corner_radius=RADIUS,
    )
    cfg.update(overrides)
    return cfg

def btn_secondary(**overrides):
    cfg = dict(
        fg_color=SECONDARY,
        hover_color="#4d4d4d",
        text_color=TEXT,
        font=font_bold(14),
        corner_radius=RADIUS,
    )
    cfg.update(overrides)
    return cfg

def btn_outline(**overrides):
    cfg = dict(
        fg_color="transparent",
        hover_color=CARD,
        text_color=TEXT_MUTED,
        border_width=2,
        border_color=SECONDARY,
        font=font_bold(13),
        corner_radius=RADIUS,
    )
    cfg.update(overrides)
    return cfg

def card_frame_kwargs(border_color=None, **overrides):
    cfg = dict(
        fg_color=CARD,
        corner_radius=RADIUS_LG,
        border_width=2,
        border_color=border_color or SECONDARY,
    )
    cfg.update(overrides)
    return cfg

def badge_colors(kind: str):
    """Retorna (fundo, texto) para uma badge de status.
    kind: 'success' | 'warning' | 'danger' | 'info' | 'pending'
    """
    return {
        "success": (BADGE_SUCCESS_BG, BADGE_SUCCESS_FG),
        "warning": (BADGE_WARNING_BG, BADGE_WARNING_FG),
        "danger": (BADGE_DANGER_BG, BADGE_DANGER_FG),
        "info": (BADGE_INFO_BG, BADGE_INFO_FG),
        "pending": (BADGE_PENDING_BG, BADGE_PENDING_FG),
    }.get(kind, (BADGE_PENDING_BG, BADGE_PENDING_FG))

# Cores Semânticas Adicionais (para consistência global)
SERVICE_PURPLE = "#a855f7"
ATTENTION_ORANGE = "#f39c12"

# --- Tamanhos Padrão de Janelas (Modais) ---
MODAL_SIZE_SM = (500, 450)
MODAL_SIZE_MD = (750, 600)
MODAL_SIZE_LG = (1000, 700)
MODAL_SIZE_XL = (1500, 850) # Deprecated, use get_responsive_modal_size

def get_responsive_modal_size(window, size_type="XL"):
    """
    Retorna (width, height) baseando-se na resolução atual da tela,
    evitando que modais XL sejam cortados em monitores 1366x768.
    """
    screen_w = window.winfo_screenwidth()
    screen_h = window.winfo_screenheight()
    
    margin_w = min(100, int(screen_w * 0.1))
    margin_h = min(100, int(screen_h * 0.15))
    
    if size_type == "SM": return (500, 450)
    elif size_type == "MD": return (min(750, screen_w - margin_w), min(600, screen_h - margin_h))
    elif size_type == "LG": return (min(1000, screen_w - margin_w), min(700, screen_h - margin_h))
    elif size_type == "XL": return (min(1500, screen_w - margin_w), min(850, screen_h - margin_h))
    return (750, 600)

# --- Spacing Scale ---
SP_1 = 4
SP_2 = 8
SP_3 = 12
SP_4 = 16
SP_5 = 20
SP_6 = 24
SP_8 = 32
SP_10 = 40

def btn_ghost(**overrides):
    cfg = dict(
        fg_color="transparent",
        hover_color=SECONDARY,
        text_color=TEXT,
        font=font_body(14),
        corner_radius=RADIUS,
    )
    cfg.update(overrides)
    return cfg

def entry_kwargs(**overrides):
    cfg = dict(
        fg_color=INPUT_BG,
        border_color=SECONDARY,
        text_color=TEXT,
        font=font_body(14),
        corner_radius=RADIUS,
        height=40,
    )
    cfg.update(overrides)
    return cfg
