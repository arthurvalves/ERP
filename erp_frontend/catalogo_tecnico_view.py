"""
Tela de Catálogo Técnico de Veículos.
Permite consultar especificações técnicas por Marca > Modelo > Versão,
com cards agrupados por categoria e integração com estoque.
"""
import customtkinter as ctk
from erp_frontend import theme
from erp_backend.services import catalogo_tecnico_service as catalogo


class CatalogoTecnicoView(ctk.CTkFrame):
    def __init__(self, master, app_window, on_add_to_os=None, **kwargs):
        super().__init__(master, fg_color=theme.BG, **kwargs)
        self.app_window = app_window
        self.on_add_to_os = on_add_to_os

        # Armazena os dados atuais dos combos para mapear nome → id
        self._marcas = []
        self._modelos = []
        self._versoes = []
        self._versao_selecionada_id = None

        self._setup_ui()
        self._load_marcas()

    # ═══════════════════════════════════════════════════
    # UI SETUP
    # ═══════════════════════════════════════════════════
    def _setup_ui(self):
        from erp_frontend.components import ui

        # ── HEADER ──
        header = ui.PageHeader(
            self,
            title="Catálogo Técnico",
            subtitle="Consulte especificações técnicas por veículo • Óleo, Filtros, Velas",
        )
        header.pack(fill="x", padx=theme.SP_6, pady=(theme.SP_5, theme.SP_4))

        # ── FILTROS (Cascading Dropdowns) ──
        filtros_card = ui.Card(self)
        filtros_card.pack(fill="x", padx=theme.SP_6, pady=(0, theme.SP_4))

        filtros_inner = ctk.CTkFrame(filtros_card, fg_color="transparent")
        filtros_inner.pack(fill="x", padx=theme.SP_5, pady=theme.SP_4)
        filtros_inner.grid_columnconfigure((0, 1, 2), weight=1)

        # Marca
        f_marca = ctk.CTkFrame(filtros_inner, fg_color="transparent")
        f_marca.grid(row=0, column=0, sticky="ew", padx=theme.SP_2)
        ctk.CTkLabel(f_marca, text="🏭  MARCA", font=theme.font_bold(12),
                     text_color=theme.TEXT_MUTED).pack(anchor="w")
        self.combo_marca = ctk.CTkComboBox(
            f_marca, values=["Selecione..."], height=40,
            corner_radius=theme.RADIUS,
            font=theme.font_body(14), dropdown_font=theme.font_body(14),
            fg_color=theme.INPUT_BG, border_color=theme.SECONDARY,
            button_color=theme.PRIMARY, button_hover_color=theme.PRIMARY_HOVER,
            command=self._on_marca_changed
        )
        self.combo_marca.pack(fill="x", pady=(4, 0))

        # Modelo
        f_modelo = ctk.CTkFrame(filtros_inner, fg_color="transparent")
        f_modelo.grid(row=0, column=1, sticky="ew", padx=theme.SP_2)
        ctk.CTkLabel(f_modelo, text="🚗  MODELO", font=theme.font_bold(12),
                     text_color=theme.TEXT_MUTED).pack(anchor="w")
        self.combo_modelo = ctk.CTkComboBox(
            f_modelo, values=["Selecione a marca primeiro"], height=40,
            corner_radius=theme.RADIUS,
            font=theme.font_body(14), dropdown_font=theme.font_body(14),
            fg_color=theme.INPUT_BG, border_color=theme.SECONDARY,
            button_color=theme.PRIMARY, button_hover_color=theme.PRIMARY_HOVER,
            state="disabled", command=self._on_modelo_changed
        )
        self.combo_modelo.pack(fill="x", pady=(4, 0))

        # Versão / Motor
        f_versao = ctk.CTkFrame(filtros_inner, fg_color="transparent")
        f_versao.grid(row=0, column=2, sticky="ew", padx=theme.SP_2)
        ctk.CTkLabel(f_versao, text="⚙️  VERSÃO / MOTOR", font=theme.font_bold(12),
                     text_color=theme.TEXT_MUTED).pack(anchor="w")
        self.combo_versao = ctk.CTkComboBox(
            f_versao, values=["Selecione o modelo primeiro"], height=40,
            corner_radius=theme.RADIUS,
            font=theme.font_body(14), dropdown_font=theme.font_body(14),
            fg_color=theme.INPUT_BG, border_color=theme.SECONDARY,
            button_color=theme.PRIMARY, button_hover_color=theme.PRIMARY_HOVER,
            state="disabled", command=self._on_versao_changed
        )
        self.combo_versao.pack(fill="x", pady=(4, 0))

        # ── PAINEL PRINCIPAL (Scrollable para os Cards) ──
        self.cards_container = ctk.CTkScrollableFrame(
            self, fg_color="transparent",
            scrollbar_button_color=theme.SECONDARY,
            scrollbar_button_hover_color=theme.PRIMARY
        )
        self.cards_container.pack(fill="both", expand=True, padx=theme.SP_6, pady=(0, theme.SP_6))

        # Estado vazio inicial
        self._show_empty_state()

    # ═══════════════════════════════════════════════════
    # CASCADING LOGIC
    # ═══════════════════════════════════════════════════
    def _load_marcas(self):
        self._marcas = catalogo.get_marcas()
        nomes = [row['nome'] for row in self._marcas]
        if nomes:
            self.combo_marca.configure(values=["Selecione..."] + nomes)
        self.combo_marca.set("Selecione...")

    def _on_marca_changed(self, selected):
        # Reseta modelo e versão
        self.combo_modelo.configure(state="normal")
        self.combo_versao.configure(state="disabled")
        self.combo_versao.set("Selecione o modelo primeiro")
        self._modelos = []
        self._versoes = []
        self._clear_cards()
        self._show_empty_state()

        if selected == "Selecione...":
            self.combo_modelo.configure(state="disabled")
            self.combo_modelo.set("Selecione a marca primeiro")
            return

        marca = next((m for m in self._marcas if m['nome'] == selected), None)
        if not marca:
            return

        self._modelos = catalogo.get_modelos(marca['id'])
        nomes = [m['nome'] for m in self._modelos]
        if nomes:
            self.combo_modelo.configure(values=nomes)
            self.combo_modelo.set(nomes[0])
            self._on_modelo_changed(nomes[0])
        else:
            self.combo_modelo.configure(values=["Nenhum modelo encontrado"])
            self.combo_modelo.set("Nenhum modelo encontrado")

    def _on_modelo_changed(self, selected):
        self.combo_versao.configure(state="normal")
        self._versoes = []
        self._clear_cards()
        self._show_empty_state()

        modelo = next((m for m in self._modelos if m['nome'] == selected), None)
        if not modelo:
            return

        self._versoes = catalogo.get_versoes(modelo['id'])
        nomes = [v['nome_amigavel'] for v in self._versoes]
        if nomes:
            self.combo_versao.configure(values=nomes)
            self.combo_versao.set(nomes[0])
            self._on_versao_changed(nomes[0])
        else:
            self.combo_versao.configure(values=["Nenhuma versão encontrada"])
            self.combo_versao.set("Nenhuma versão encontrada")

    def _on_versao_changed(self, selected):
        versao = next((v for v in self._versoes if v['nome_amigavel'] == selected), None)
        if not versao:
            return

        self._versao_selecionada_id = versao['id']
        self._load_ficha_tecnica(versao['id'])

    # ═══════════════════════════════════════════════════
    # RENDER FICHA TÉCNICA
    # ═══════════════════════════════════════════════════
    def _clear_cards(self):
        for widget in self.cards_container.winfo_children():
            widget.destroy()

    def _show_empty_state(self):
        self._clear_cards()
        empty = ctk.CTkFrame(self.cards_container, fg_color="transparent")
        empty.pack(expand=True, pady=80)
        ctk.CTkLabel(empty, text="📖", font=(theme.FONT_FAMILY, 48)).pack()
        ctk.CTkLabel(empty, text="Selecione um veículo acima para ver a ficha técnica",
                     font=theme.font_body(16), text_color=theme.TEXT_MUTED).pack(pady=(8, 0))

    def _load_ficha_tecnica(self, versao_id):
        self._clear_cards()
        ficha = catalogo.get_ficha_tecnica(versao_id)

        if not ficha:
            self._clear_cards()
            empty = ctk.CTkFrame(self.cards_container, fg_color="transparent")
            empty.pack(expand=True, pady=80)
            ctk.CTkLabel(empty, text="🔍", font=(theme.FONT_FAMILY, 48)).pack()
            ctk.CTkLabel(empty, text="Nenhuma especificação cadastrada para esta versão",
                         font=theme.font_body(16), text_color=theme.TEXT_MUTED).pack(pady=(8, 0))
            return

        # Criar um card para cada categoria
        for categoria, dados in ficha.items():
            self._render_category_card(categoria, dados)

    def _render_category_card(self, categoria, dados):
        icone = dados['icone']
        items = dados['items']

        card = ctk.CTkFrame(self.cards_container, **theme.card_frame_kwargs())
        card.pack(fill="x", pady=(0, 12))

        # Header do card
        card_header = ctk.CTkFrame(card, fg_color=theme.CARD_ALT, corner_radius=0)
        card_header.pack(fill="x")
        ctk.CTkLabel(card_header, text=f"  {icone}  {categoria.upper()}",
                     font=theme.font_bold(15), text_color=theme.PRIMARY,
                     anchor="w").pack(fill="x", padx=16, pady=10)

        # Items dentro do card
        for item in items:
            item_frame = ctk.CTkFrame(card, fg_color="transparent")
            item_frame.pack(fill="x", padx=16, pady=(8, 4))

            # Coluna esquerda: specs
            specs_col = ctk.CTkFrame(item_frame, fg_color="transparent")
            specs_col.pack(side="left", fill="x", expand=True)

            if item['descricao_tecnica']:
                row = ctk.CTkFrame(specs_col, fg_color="transparent")
                row.pack(fill="x")
                ctk.CTkLabel(row, text="Especificação:", font=theme.font_bold(12),
                             text_color=theme.TEXT_MUTED, anchor="w").pack(side="left")
                ctk.CTkLabel(row, text=f"  {item['descricao_tecnica']}",
                             font=theme.font_body(13), text_color=theme.TEXT, anchor="w").pack(side="left")

            if item['capacidade']:
                row = ctk.CTkFrame(specs_col, fg_color="transparent")
                row.pack(fill="x")
                ctk.CTkLabel(row, text="Capacidade:", font=theme.font_bold(12),
                             text_color=theme.TEXT_MUTED, anchor="w").pack(side="left")
                ctk.CTkLabel(row, text=f"  {item['capacidade']}",
                             font=theme.font_body(13), text_color=theme.TEXT, anchor="w").pack(side="left")

            if item['referencia_mercado']:
                row = ctk.CTkFrame(specs_col, fg_color="transparent")
                row.pack(fill="x")
                ctk.CTkLabel(row, text="Referência:", font=theme.font_bold(12),
                             text_color=theme.TEXT_MUTED, anchor="w").pack(side="left")
                ctk.CTkLabel(row, text=f"  {item['referencia_mercado']}",
                             font=theme.font_body(13), text_color=theme.PRIMARY, anchor="w").pack(side="left")
                             
                if item['referencia_mercado'].upper() != 'N/A' and item['referencia_mercado'].upper() != 'NÃO ESPECIFICADO OFICIALMENTE':
                    ctk.CTkButton(row, text="🔍 Ver Aplicações", width=120, height=24,
                                  corner_radius=theme.RADIUS_PILL,
                                  fg_color="transparent", text_color=theme.INFO,
                                  hover_color=theme.CARD_HOVER,
                                  command=lambda r=item['referencia_mercado']: self.open_aplicacoes(r)
                                 ).pack(side="left", padx=(10, 0))


            # Coluna direita: estoque (se vinculado)
            if item['produto_interno_id']:
                estoque_col = ctk.CTkFrame(item_frame, fg_color="transparent", width=250)
                estoque_col.pack(side="right", padx=(10, 0))
                estoque_col.pack_propagate(False)

                estoque = item['estoque_atual'] or 0
                if estoque > 0:
                    badge_bg, badge_fg = theme.badge_colors("success")
                    badge_text = f"  {int(estoque)} em estoque  "
                else:
                    badge_bg, badge_fg = theme.badge_colors("danger")
                    badge_text = "  ZERADO  "

                badge = ctk.CTkLabel(estoque_col, text=badge_text,
                                     font=theme.font_bold(11), text_color=badge_fg,
                                     fg_color=badge_bg, corner_radius=theme.RADIUS_BADGE)
                badge.pack(anchor="e", pady=(0, 4))

                ctk.CTkLabel(estoque_col, text=item['produto_nome'] or "",
                             font=theme.font_body(10), text_color=theme.TEXT_MUTED,
                             anchor="e").pack(anchor="e")
                             
                if hasattr(self, 'on_add_to_os') and self.on_add_to_os:
                    ctk.CTkButton(estoque_col, text="➕ Adicionar à OS", width=120, height=28,
                                  command=lambda prod_id=item['produto_interno_id']: self.on_add_to_os(prod_id),
                                  **theme.btn_secondary(font=theme.font_bold(11))).pack(anchor="e", pady=(8, 0))

        # Separador sutil
        ctk.CTkFrame(card, fg_color=theme.SECONDARY, height=1).pack(fill="x", padx=16, pady=(4, 8))

    def open_aplicacoes(self, referencia_texto):
        from erp_frontend.modals.aplicacoes_peca_modal import ModalAplicacoesPeca
        ModalAplicacoesPeca(self.winfo_toplevel(), referencia_texto)
