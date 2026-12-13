"""
Design system central do miniERP (customtkinter).

Paleta e tokens extraídos dos mockups de referência (tema dark com destaque âmbar
e geometria arredondada). Todas as telas devem importar as constantes daqui em vez
de usar hex-codes soltos, para manter consistência visual e facilitar manutenção.
"""

# --- Paleta base (dark mode) ---------------------------------------------
BG = "#1e1e1e"                 # fundo geral das telas
SIDEBAR_BG = "#161616"         # fundo da navegação lateral
CARD = "#2a2a2a"               # cards / painéis / cabeçalhos de tabela
CARD_ALT = "#232323"           # variação de card (tabelas, linhas, blocos internos)
CARD_HOVER = "#333333"         # hover em linhas/cards
ROW_STRIPE = "#262626"         # zebra sutil em tabelas
BORDER_SUBTLE = "#333333"      # borda discreta de 1px em cards/containers
SECONDARY = "#404040"          # bordas padrão, superfícies secundárias
SECONDARY_HOVER = "#4d4d4d"
INPUT_BG = "#2a2a2a"

PRIMARY = "#F5B800"            # cor de marca / destaque (âmbar)
PRIMARY_HOVER = "#d9a400"
PRIMARY_FOREGROUND = "#161616" # texto sobre a cor primária
BAR_MUTED = "#9a760b"          # âmbar fosco para barras históricas em gráficos

TEXT = "#ffffff"
TEXT_MUTED = "#a0a0a0"

SUCCESS = "#22c55e"
SUCCESS_HOVER = "#16a34a"
SUCCESS_FOREGROUND = "#0b1f12"
DANGER = "#ef4444"
DANGER_HOVER = "#dc2626"
WARNING = "#F5B800"
INFO = "#3b82f6"

# Cores usadas em badges e chips de ícone (fundo translúcido simulado com tom
# sólido escuro + texto/ícone colorido, pois customtkinter não suporta alpha real)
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

CHIP_SUCCESS_BG = "#14321f"
CHIP_WARNING_BG = "#332a05"
CHIP_DANGER_BG = "#3a1414"
CHIP_INFO_BG = "#132234"
CHIP_NEUTRAL_BG = "#333333"

# Cores Semânticas Adicionais (para consistência global)
SERVICE_PURPLE = "#a855f7"
ATTENTION_ORANGE = "#f39c12"

# --- Tipografia e DPI Awareness --------------------------------------------
import os
import sys
import ctypes

# Controle de animações de modais/janelas (False = abertura instantânea sem lag DWM)
ANIMATIONS_ENABLED = False
FADE_MS = 90


def enable_dpi_awareness():
    """Ativa DPI awareness no Windows antes de criar a janela principal para nitidez em Full HD."""
    if sys.platform != "win32":
        return
    try:
        # 2 = PROCESS_PER_MONITOR_DPI_AWARE
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
        return
    except Exception:
        pass
    try:
        # 1 = PROCESS_SYSTEM_DPI_AWARE
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
        return
    except Exception:
        pass
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


enable_dpi_awareness()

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
RADIUS = 12          # inputs, combos, blocos internos
RADIUS_LG = 16       # cards, painéis, modais
RADIUS_CARD = 16     # alias semântico para cards
RADIUS_PILL = 20     # botões e barras de busca em formato pílula (seguro no CTk 5.2.2)
RADIUS_BADGE = 12    # badges de status em pílula
RADIUS_CHIP = 12     # chip arredondado de ícone nos StatCards

# --- Spacing Scale ---------------------------------------------------------
SP_1 = 4
SP_2 = 8
SP_3 = 12
SP_4 = 16
SP_5 = 20
SP_6 = 24
SP_8 = 32
SP_10 = 40


# --- Helpers de botão ------------------------------------------------------
# Uso: ctk.CTkButton(parent, text="SALVAR", **btn_primary())
def btn_primary(**overrides):
    cfg = dict(
        fg_color=PRIMARY,
        hover_color=PRIMARY_HOVER,
        text_color=PRIMARY_FOREGROUND,
        font=font_bold(14),
        corner_radius=RADIUS_PILL,
    )
    cfg.update(overrides)
    return cfg


def btn_success(**overrides):
    cfg = dict(
        fg_color=SUCCESS,
        hover_color=SUCCESS_HOVER,
        text_color=SUCCESS_FOREGROUND,
        font=font_bold(14),
        corner_radius=RADIUS_PILL,
    )
    cfg.update(overrides)
    return cfg


def btn_danger(**overrides):
    cfg = dict(
        fg_color=DANGER,
        hover_color=DANGER_HOVER,
        text_color="#ffffff",
        font=font_bold(14),
        corner_radius=RADIUS_PILL,
    )
    cfg.update(overrides)
    return cfg


def btn_secondary(**overrides):
    cfg = dict(
        fg_color=SECONDARY,
        hover_color=SECONDARY_HOVER,
        text_color=TEXT,
        font=font_bold(14),
        corner_radius=RADIUS_PILL,
    )
    cfg.update(overrides)
    return cfg


def btn_outline(**overrides):
    cfg = dict(
        fg_color="transparent",
        hover_color=CARD_HOVER,
        text_color=TEXT_MUTED,
        border_width=1,
        border_color=SECONDARY,
        font=font_bold(13),
        corner_radius=RADIUS_PILL,
    )
    cfg.update(overrides)
    return cfg


def btn_ghost(**overrides):
    cfg = dict(
        fg_color="transparent",
        hover_color=CARD_HOVER,
        text_color=TEXT,
        font=font_body(14),
        corner_radius=RADIUS_PILL,
    )
    cfg.update(overrides)
    return cfg


def card_frame_kwargs(border_color=None, **overrides):
    cfg = dict(
        fg_color=CARD,
        corner_radius=RADIUS_CARD,
        border_width=1,
        border_color=border_color or BORDER_SUBTLE,
    )
    cfg.update(overrides)
    return cfg


def entry_kwargs(**overrides):
    cfg = dict(
        fg_color=INPUT_BG,
        border_color=SECONDARY,
        border_width=1,
        text_color=TEXT,
        placeholder_text_color=TEXT_MUTED,
        font=font_body(14),
        corner_radius=RADIUS,
        height=40,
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


def chip_colors(accent_color: str = None):
    """Retorna (fundo_chip, cor_icone) a partir da cor de destaque de um card."""
    if not accent_color:
        return (CHIP_NEUTRAL_BG, TEXT_MUTED)
    color = str(accent_color).lower()
    if color in (SUCCESS.lower(), BADGE_SUCCESS_FG.lower()):
        return (CHIP_SUCCESS_BG, SUCCESS)
    if color in (DANGER.lower(), BADGE_DANGER_FG.lower()):
        return (CHIP_DANGER_BG, DANGER)
    if color in (INFO.lower(), BADGE_INFO_FG.lower()):
        return (CHIP_INFO_BG, INFO)
    if color in (PRIMARY.lower(), WARNING.lower(), ATTENTION_ORANGE.lower()):
        return (CHIP_WARNING_BG, PRIMARY)
    return (CHIP_NEUTRAL_BG, accent_color)


# --- Tamanhos Padrão de Janelas (Modais) -----------------------------------
MODAL_SIZE_SM = (500, 450)
MODAL_SIZE_MD = (750, 600)
MODAL_SIZE_LG = (1000, 700)
MODAL_SIZE_XL = (1500, 850)  # Deprecated, use get_responsive_modal_size


def get_responsive_modal_size(window, size_type="XL"):
    """
    Retorna (width, height) em pixels lógicos (compatíveis com CTkToplevel.geometry)
    considerando a resolução física e a escala DPI do Windows, evitando que modais
    ultrapassem as bordas da tela em 1366x768 ou em Full HD com escala 125%/150%.
    """
    try:
        scale = float(ctk.ScalingTracker.get_window_scaling(window))
        if scale <= 0:
            scale = 1.0
    except Exception:
        scale = 1.0

    logical_w = int(window.winfo_screenwidth() / scale)
    logical_h = int(window.winfo_screenheight() / scale)

    margin_w = min(100, int(logical_w * 0.08))
    margin_h = min(110, int(logical_h * 0.12))

    max_w = max(420, logical_w - margin_w)
    max_h = max(360, logical_h - margin_h)

    if size_type == "SM":
        return (min(520, max_w), min(480, max_h))
    elif size_type == "MD":
        return (min(760, max_w), min(600, max_h))
    elif size_type == "LG":
        return (min(1000, max_w), min(700, max_h))
    elif size_type == "XL":
        return (min(1360, max_w), min(820, max_h))
    return (min(760, max_w), min(600, max_h))


# --- Defaults globais do CustomTkinter (5.2.2) -----------------------------
def apply_ctk_defaults():
    """
    Aplica a paleta dark + âmbar e os raios arredondados diretamente no
    ThemeManager do customtkinter, para que todas as telas e modais existentes
    herdem o novo visual sem precisar editar widget por widget.
    """
    try:
        import customtkinter as ctk
        t = ctk.ThemeManager.theme
        if not isinstance(t, dict):
            return

        if "CTk" in t:
            t["CTk"]["fg_color"] = [BG, BG]
        if "CTkToplevel" in t:
            t["CTkToplevel"]["fg_color"] = [BG, BG]
        if "CTkFrame" in t:
            t["CTkFrame"]["corner_radius"] = RADIUS_CARD
            t["CTkFrame"]["fg_color"] = [CARD, CARD]
            t["CTkFrame"]["top_fg_color"] = [CARD_ALT, CARD_ALT]
            t["CTkFrame"]["border_color"] = [BORDER_SUBTLE, BORDER_SUBTLE]
        if "CTkButton" in t:
            t["CTkButton"]["corner_radius"] = RADIUS_PILL
            t["CTkButton"]["fg_color"] = [PRIMARY, PRIMARY]
            t["CTkButton"]["hover_color"] = [PRIMARY_HOVER, PRIMARY_HOVER]
            t["CTkButton"]["border_color"] = [SECONDARY, SECONDARY]
            t["CTkButton"]["text_color"] = [PRIMARY_FOREGROUND, PRIMARY_FOREGROUND]
            t["CTkButton"]["text_color_disabled"] = [TEXT_MUTED, TEXT_MUTED]
        if "CTkLabel" in t:
            t["CTkLabel"]["text_color"] = [TEXT, TEXT]
        if "CTkEntry" in t:
            t["CTkEntry"]["corner_radius"] = RADIUS
            t["CTkEntry"]["border_width"] = 1
            t["CTkEntry"]["fg_color"] = [INPUT_BG, INPUT_BG]
            t["CTkEntry"]["border_color"] = [SECONDARY, SECONDARY]
            t["CTkEntry"]["text_color"] = [TEXT, TEXT]
            t["CTkEntry"]["placeholder_text_color"] = [TEXT_MUTED, TEXT_MUTED]
        if "CTkOptionMenu" in t:
            t["CTkOptionMenu"]["corner_radius"] = RADIUS
            t["CTkOptionMenu"]["fg_color"] = [INPUT_BG, INPUT_BG]
            t["CTkOptionMenu"]["button_color"] = [SECONDARY, SECONDARY]
            t["CTkOptionMenu"]["button_hover_color"] = [PRIMARY, PRIMARY]
            t["CTkOptionMenu"]["text_color"] = [TEXT, TEXT]
            t["CTkOptionMenu"]["text_color_disabled"] = [TEXT_MUTED, TEXT_MUTED]
        if "CTkComboBox" in t:
            t["CTkComboBox"]["corner_radius"] = RADIUS
            t["CTkComboBox"]["border_width"] = 1
            t["CTkComboBox"]["fg_color"] = [INPUT_BG, INPUT_BG]
            t["CTkComboBox"]["border_color"] = [SECONDARY, SECONDARY]
            t["CTkComboBox"]["button_color"] = [SECONDARY, SECONDARY]
            t["CTkComboBox"]["button_hover_color"] = [PRIMARY, PRIMARY]
            t["CTkComboBox"]["text_color"] = [TEXT, TEXT]
            t["CTkComboBox"]["text_color_disabled"] = [TEXT_MUTED, TEXT_MUTED]
        if "CTkSegmentedButton" in t:
            t["CTkSegmentedButton"]["corner_radius"] = RADIUS_PILL
            t["CTkSegmentedButton"]["border_width"] = 2
            t["CTkSegmentedButton"]["fg_color"] = [CARD_ALT, CARD_ALT]
            t["CTkSegmentedButton"]["selected_color"] = [PRIMARY, PRIMARY]
            t["CTkSegmentedButton"]["selected_hover_color"] = [PRIMARY_HOVER, PRIMARY_HOVER]
            t["CTkSegmentedButton"]["unselected_color"] = [CARD, CARD]
            t["CTkSegmentedButton"]["unselected_hover_color"] = [CARD_HOVER, CARD_HOVER]
            t["CTkSegmentedButton"]["text_color"] = [TEXT, TEXT]
            t["CTkSegmentedButton"]["text_color_disabled"] = [TEXT_MUTED, TEXT_MUTED]
        if "CTkTextbox" in t:
            t["CTkTextbox"]["corner_radius"] = RADIUS
            t["CTkTextbox"]["border_width"] = 1
            t["CTkTextbox"]["fg_color"] = [INPUT_BG, INPUT_BG]
            t["CTkTextbox"]["border_color"] = [SECONDARY, SECONDARY]
            t["CTkTextbox"]["text_color"] = [TEXT, TEXT]
            t["CTkTextbox"]["scrollbar_button_color"] = [SECONDARY, SECONDARY]
            t["CTkTextbox"]["scrollbar_button_hover_color"] = [TEXT_MUTED, TEXT_MUTED]
        if "CTkCheckBox" in t:
            t["CTkCheckBox"]["corner_radius"] = 6
            t["CTkCheckBox"]["border_width"] = 2
            t["CTkCheckBox"]["fg_color"] = [PRIMARY, PRIMARY]
            t["CTkCheckBox"]["hover_color"] = [PRIMARY_HOVER, PRIMARY_HOVER]
            t["CTkCheckBox"]["border_color"] = [SECONDARY, SECONDARY]
            t["CTkCheckBox"]["checkmark_color"] = [PRIMARY_FOREGROUND, PRIMARY_FOREGROUND]
            t["CTkCheckBox"]["text_color"] = [TEXT, TEXT]
            t["CTkCheckBox"]["text_color_disabled"] = [TEXT_MUTED, TEXT_MUTED]
        if "CTkSwitch" in t:
            t["CTkSwitch"]["corner_radius"] = 1000
            t["CTkSwitch"]["fg_color"] = [SECONDARY, SECONDARY]
            t["CTkSwitch"]["progress_color"] = [PRIMARY, PRIMARY]
            t["CTkSwitch"]["button_color"] = [TEXT, TEXT]
            t["CTkSwitch"]["button_hover_color"] = [TEXT_MUTED, TEXT_MUTED]
            t["CTkSwitch"]["text_color"] = [TEXT, TEXT]
        if "CTkScrollbar" in t:
            t["CTkScrollbar"]["corner_radius"] = 1000
            t["CTkScrollbar"]["fg_color"] = [BG, BG]
            t["CTkScrollbar"]["button_color"] = [SECONDARY, SECONDARY]
            t["CTkScrollbar"]["button_hover_color"] = [SECONDARY_HOVER, SECONDARY_HOVER]
        if "CTkScrollableFrame" in t:
            t["CTkScrollableFrame"]["label_fg_color"] = [CARD_ALT, CARD_ALT]
        if "DropdownMenu" in t:
            t["DropdownMenu"]["fg_color"] = [CARD, CARD]
            t["DropdownMenu"]["hover_color"] = [CARD_HOVER, CARD_HOVER]
            t["DropdownMenu"]["text_color"] = [TEXT, TEXT]
    except Exception:
        pass


apply_ctk_defaults()
