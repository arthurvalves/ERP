import tkinter as tk
import customtkinter as ctk
from tkinter import ttk
import datetime
import os
from PIL import Image

from erp_frontend import theme
from erp_frontend import utils_perf
from erp_frontend.components import ui
from erp_frontend.dashboard_view import DashboardView
from erp_frontend.pdv_view import PDVView
from erp_frontend.nfe_view import NFeView
from erp_frontend.products_view import ProductsView
from erp_frontend.customers_view import CustomersView
from erp_frontend.services_view import ServicesView
from erp_frontend.printer_view import PrinterView
from erp_frontend.os_view import OSView
from erp_frontend.os_board_view import OSBoardView
from erp_frontend.quotes_view import QuotesView
from erp_frontend.history_view import HistoryView
from erp_frontend.accounts_receivable_view import AccountsReceivableView
from erp_frontend.accounts_payable_view import AccountsPayableView
from erp_frontend.schedule_view import ScheduleView
from erp_frontend.maintenance_alerts_view import MaintenanceAlertsView
from erp_frontend.reports_view import ReportsView
from erp_frontend.session import get_current_user
from erp_frontend.users_view import UsersView
from erp_frontend.catalogo_tecnico_view import CatalogoTecnicoView

ctk.set_appearance_mode("dark")
theme.apply_ctk_defaults()


class MainWindow(ctk.CTk):
    SIDEBAR_EXPANDED_W = 238
    SIDEBAR_COLLAPSED_W = 68

    LEGACY_KEY_MAP = {
        "operational": "os",
        "support": "history",
    }

    def __init__(self):
        super().__init__()
        self.title("Odair AutoCenter - ERP")
        self.configure(fg_color=theme.BG)
        self.current_user = get_current_user()
        self.current_view = None
        self.active_screen = None
        self._sidebar_collapsed = False

        self._nav_buttons = {}
        self._nav_sections = []
        self._screen_titles = {}
        self._view_to_key = {}

        self.setup_styles()
        self.setup_main_ui()
        self.show_view(DashboardView, screen_key="dashboard")

    # ------------------------------------------------------------------ #
    # Estilos globais de tabela (alinhados ao TableComponent)
    # ------------------------------------------------------------------ #
    def setup_styles(self):
        from erp_frontend.components.table import configure_dark_scrollbars
        style = ttk.Style()
        if style.theme_use() in ("vista", "xpnative", "winnative"):
            style.theme_use("default")
        configure_dark_scrollbars(style)

        for style_name, rowheight, font_size, head_size in (
            ("Customers.Treeview", 48, 12, 11),
            ("Products.Treeview", 38, 11, 10),
            ("PDV.Treeview", 44, 13, 11),
        ):
            style.configure(
                style_name,
                rowheight=rowheight,
                font=(theme.FONT_FAMILY, font_size),
                background=theme.CARD_ALT,
                foreground=theme.TEXT,
                fieldbackground=theme.CARD_ALT,
                borderwidth=0,
                relief="flat",
            )
            style.configure(
                f"{style_name}.Heading",
                font=(theme.FONT_FAMILY, head_size, "bold"),
                background=theme.CARD,
                foreground=theme.TEXT_MUTED,
                relief="flat",
                borderwidth=0,
                padding=(8, 8),
            )
            style.map(
                f"{style_name}.Heading",
                background=[("active", theme.CARD_HOVER)],
                foreground=[("active", theme.TEXT)],
            )
            style.map(
                style_name,
                background=[("selected", theme.PRIMARY)],
                foreground=[("selected", theme.PRIMARY_FOREGROUND)],
            )

        style.map(
            "Treeview",
            background=[("selected", theme.PRIMARY)],
            foreground=[("selected", theme.PRIMARY_FOREGROUND)],
        )

    # ------------------------------------------------------------------ #
    # Layout principal: sidebar (esquerda) + top bar + conteúdo
    # ------------------------------------------------------------------ #
    def setup_main_ui(self):
        root = ctk.CTkFrame(self, fg_color=theme.BG, corner_radius=0)
        root.pack(fill="both", expand=True)

        self._build_sidebar(root)

        # Divisória vertical sutil de 1px entre sidebar e conteúdo
        ctk.CTkFrame(root, width=1, fg_color=theme.BORDER_SUBTLE, corner_radius=0).pack(
            side="left", fill="y"
        )

        right = ctk.CTkFrame(root, fg_color=theme.BG, corner_radius=0)
        right.pack(side="left", fill="both", expand=True)

        self._build_top_bar(right)

        self.content_frame = ctk.CTkFrame(right, corner_radius=0, fg_color=theme.BG)
        self.content_frame.pack(side="top", fill="both", expand=True)

    def _build_sidebar(self, parent):
        self.sidebar = ctk.CTkFrame(
            parent,
            width=self.SIDEBAR_EXPANDED_W,
            fg_color=theme.SIDEBAR_BG,
            corner_radius=0,
            border_width=0,
        )
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        # --- Cabeçalho da marca ---
        self._brand_frame = ctk.CTkFrame(
            self.sidebar, fg_color=theme.SIDEBAR_BG, corner_radius=0
        )
        self._brand_frame.pack(fill="x", padx=14, pady=(16, 12))

        self._logo_badge = ctk.CTkFrame(
            self._brand_frame,
            width=40,
            height=40,
            corner_radius=theme.RADIUS,
            fg_color=theme.PRIMARY,
            border_width=0,
        )
        self._logo_badge.pack(side="left")
        self._logo_badge.pack_propagate(False)

        logo_loaded = False
        try:
            logo_path = os.path.join(os.path.dirname(__file__), "assets", "logo.png")
            if os.path.exists(logo_path):
                img = Image.open(logo_path)
                self._logo_image = ctk.CTkImage(img, size=(34, 34))
                ctk.CTkLabel(self._logo_badge, image=self._logo_image, text="").place(
                    relx=0.5, rely=0.5, anchor="center"
                )
                logo_loaded = True
        except Exception:
            logo_loaded = False

        if not logo_loaded:
            ctk.CTkLabel(
                self._logo_badge,
                text="O",
                font=theme.font_title(20),
                text_color=theme.PRIMARY_FOREGROUND,
            ).place(relx=0.5, rely=0.5, anchor="center")

        self._brand_label = ctk.CTkLabel(
            self._brand_frame,
            text="Odair\nAutoCenter",
            font=theme.font_bold(14),
            text_color=theme.TEXT,
            justify="left",
            anchor="w",
        )
        self._brand_label.pack(side="left", padx=(10, 0), fill="x", expand=True)

        # --- Corpo de navegação rolável leve (FastScrollFrame sem CTkScrollbar._draw) ---
        self._nav_scroll_wrap = ui.FastScrollFrame(self.sidebar, bg=theme.SIDEBAR_BG)
        self._nav_scroll_wrap.pack(fill="both", expand=True, padx=(4, 2), pady=(0, 8))
        self._nav_scroll = self._nav_scroll_wrap.inner

        sections = [
            (
                "VENDAS",
                [
                    ("pdv", "cart", "PDV", PDVView, "PDV"),
                    ("nfe", "file", "NF-e", NFeView, "NF-e"),
                ],
            ),
            (
                "CADASTROS",
                [
                    ("products", "box", "Produtos", ProductsView, "Produtos"),
                    ("customers", "users", "Clientes", CustomersView, "Clientes"),
                    ("services", "wrench", "Serviços", ServicesView, "Serviços"),
                    ("users", "user", "Equipe / Técnicos", UsersView, "Equipe / Técnicos"),
                ],
            ),
            (
                "OPERACIONAL",
                [
                    ("dashboard", "dashboard", "Dashboard", DashboardView, "Dashboard"),
                    ("os", "wrench", "Ordens de Serviço", OSView, "Ordens de Serviço"),
                    ("board", "board", "Quadro de OS", OSBoardView, "Quadro de OS"),
                    ("quotes", "quote", "Orçamentos", QuotesView, "Orçamentos"),
                    ("catalogo", "book", "Catálogo Técnico", CatalogoTecnicoView, "Catálogo Técnico"),
                    ("schedule", "calendar", "Agenda", ScheduleView, "Agenda"),
                ],
            ),
            (
                "ANÁLISE",
                [
                    ("reports", "bar-chart", "Relatórios", ReportsView, "Relatórios"),
                    ("alerts", "bell", "Alertas", MaintenanceAlertsView, "Alertas"),
                    ("history", "history", "Histórico", HistoryView, "Histórico"),
                ],
            ),
            (
                "FINANCEIRO",
                [
                    ("receivable", "money", "Contas a Receber", AccountsReceivableView, "Contas a Receber"),
                    ("payable", "wallet", "Contas a Pagar", AccountsPayableView, "Contas a Pagar"),
                ],
            ),
            (
                "ADMINISTRATIVO",
                [
                    ("printer", "print", "Impressoras", PrinterView, "Impressoras"),
                ],
            ),
        ]

        for idx, (section_title, items) in enumerate(sections):
            sec_frame = tk.Frame(self._nav_scroll, bg=theme.SIDEBAR_BG, bd=0, highlightthickness=0)
            sec_frame.pack(fill="x", pady=(0 if idx == 0 else 8, 0))

            sec_label = tk.Label(
                sec_frame,
                text=section_title,
                font=theme.font_bold(9),
                bg=theme.SIDEBAR_BG,
                fg=theme.TEXT_MUTED,
                anchor="w",
                bd=0,
            )
            sec_label.pack(fill="x", padx=12, pady=(6 if idx == 0 else 4, 4))

            first_btn = None
            for key, icon, label, view_cls, page_title in items:
                self._screen_titles[key] = page_title
                self._view_to_key[view_cls] = key
                btn = ui.NavItem(
                    sec_frame,
                    text=label,
                    icon=icon,
                    command=lambda vc=view_cls, k=key: self.show_view(vc, k),
                )
                btn.pack(fill="x", padx=(4, 8), pady=2)
                self._nav_buttons[key] = btn
                if first_btn is None:
                    first_btn = btn

            self._nav_sections.append((sec_label, first_btn))

        # --- Botão Sair no rodapé ---
        logout_wrap = ctk.CTkFrame(
            self.sidebar, fg_color=theme.SIDEBAR_BG, corner_radius=0
        )
        logout_wrap.pack(fill="x", padx=10, pady=(4, 14))

        self._logout_btn = ctk.CTkButton(
            logout_wrap,
            text=f"{ui.icon_glyph('logout')}  Sair",
            height=36,
            fg_color="transparent",
            hover_color=theme.BADGE_DANGER_BG,
            text_color=theme.BADGE_DANGER_FG,
            border_width=1,
            border_color=theme.BADGE_DANGER_BG,
            font=theme.font_bold(12),
            corner_radius=theme.RADIUS_PILL,
            command=self._logout,
        )
        self._logout_btn.pack(fill="x")

    def _toggle_sidebar(self):
        self._sidebar_collapsed = not self._sidebar_collapsed
        collapsed = self._sidebar_collapsed

        new_w = self.SIDEBAR_COLLAPSED_W if collapsed else self.SIDEBAR_EXPANDED_W
        self.sidebar.configure(width=new_w)

        if collapsed:
            self._brand_label.pack_forget()
            self._brand_frame.pack_configure(padx=14)
            self._logo_badge.pack_configure(side="top")
            for sec_label, _ in self._nav_sections:
                sec_label.pack_forget()
            self._logout_btn.configure(text=ui.icon_glyph("logout"))
            self._toggle_btn.configure(text=ui.icon_glyph("chevron-right"))
        else:
            self._logo_badge.pack_configure(side="left")
            self._brand_label.pack(side="left", padx=(10, 0), fill="x", expand=True)
            for sec_label, first_btn in self._nav_sections:
                if first_btn is not None:
                    sec_label.pack(before=first_btn, fill="x", padx=12, pady=(4, 4))
                else:
                    sec_label.pack(fill="x", padx=12, pady=(4, 4))
            self._logout_btn.configure(text=f"{ui.icon_glyph('logout')}  Sair")
            self._toggle_btn.configure(text=ui.icon_glyph("menu"))

        for btn in self._nav_buttons.values():
            btn.set_collapsed(collapsed)

    def _resolve_screen_key(self, screen_key, view_class=None):
        if screen_key:
            return self.LEGACY_KEY_MAP.get(screen_key, screen_key)
        if view_class in self._view_to_key:
            return self._view_to_key[view_class]
        return None

    def _set_active_nav(self, screen_key):
        resolved = self.LEGACY_KEY_MAP.get(screen_key, screen_key)
        for key, btn in self._nav_buttons.items():
            btn.set_active(key == resolved)

    def _logout(self):
        from erp_frontend.session import clear_session
        clear_session()
        self.destroy()

    def _build_top_bar(self, parent):
        bar = ctk.CTkFrame(
            parent, fg_color=theme.BG, corner_radius=0, height=56, border_width=0
        )
        bar.pack(side="top", fill="x")
        bar.pack_propagate(False)

        left = ctk.CTkFrame(bar, fg_color="transparent")
        left.pack(side="left", padx=16, pady=8)

        self._toggle_btn = ctk.CTkButton(
            left,
            text=ui.icon_glyph("menu"),
            width=34,
            height=34,
            fg_color="transparent",
            hover_color=theme.CARD,
            text_color=theme.TEXT_MUTED,
            font=theme.font_bold(15),
            corner_radius=theme.RADIUS,
            border_width=0,
            command=self._toggle_sidebar,
        )
        self._toggle_btn.pack(side="left", padx=(0, 10))

        self._page_title_label = ctk.CTkLabel(
            left,
            text="Dashboard",
            font=theme.font_bold(15),
            text_color=theme.TEXT,
        )
        self._page_title_label.pack(side="left")

        right = ctk.CTkFrame(bar, fg_color="transparent")
        right.pack(side="right", padx=20, pady=6)

        user_name = (
            (self.current_user or {}).get("username", "Operador")
            if self.current_user
            else "Operador"
        )
        user_box = ctk.CTkFrame(right, fg_color="transparent")
        user_box.pack(side="right", padx=(20, 0))
        ctk.CTkLabel(
            user_box,
            text=user_name,
            font=theme.font_bold(13),
            text_color=theme.TEXT,
        ).pack(anchor="e")
        ctk.CTkLabel(
            user_box,
            text="OPERADOR",
            font=(theme.FONT_FAMILY, 9, "bold"),
            text_color=theme.TEXT_MUTED,
        ).pack(anchor="e")

        clock_box = ctk.CTkFrame(right, fg_color="transparent")
        clock_box.pack(side="right", padx=(0, 4))
        self._clock_label = ctk.CTkLabel(
            clock_box,
            text="--:--:--",
            font=theme.font_mono(15),
            text_color=theme.PRIMARY,
        )
        self._clock_label.pack(anchor="e")
        ctk.CTkLabel(
            clock_box,
            text="HORÁRIO LOCAL",
            font=(theme.FONT_FAMILY, 9, "bold"),
            text_color=theme.TEXT_MUTED,
        ).pack(anchor="e")
        self._tick_clock()

        # Borda inferior discreta de 1px
        ctk.CTkFrame(parent, height=1, fg_color=theme.BORDER_SUBTLE, corner_radius=0).pack(
            side="top", fill="x"
        )

    def _tick_clock(self):
        now = datetime.datetime.now().strftime("%H:%M:%S")
        if hasattr(self, "_clock_label") and self._clock_label.winfo_exists():
            self._clock_label.configure(text=now)
        self.after(1000, self._tick_clock)

    def show_view(self, view_class, screen_key=None):
        with utils_perf.measure(f"show_view:{screen_key or view_class.__name__}"):
            if self.current_view:
                self.current_view.destroy()
            self.current_view = view_class(self.content_frame, self)
            self.current_view.pack(fill="both", expand=True)

            resolved_key = self._resolve_screen_key(screen_key, view_class)
            if resolved_key:
                self.active_screen = resolved_key
                self._set_active_nav(resolved_key)
                title = self._screen_titles.get(resolved_key, view_class.__name__)
            else:
                title = view_class.__name__

            if hasattr(self, "_page_title_label") and self._page_title_label.winfo_exists():
                self._page_title_label.configure(text=title)


if __name__ == "__main__":
    app = MainWindow()
    try:
        app.state("zoomed")
    except Exception:
        pass
    app.mainloop()
