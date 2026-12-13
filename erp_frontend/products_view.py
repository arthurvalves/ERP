import customtkinter as ctk
from tkinter import messagebox, Menu
from erp_backend.services import categorization_service
from erp_backend.utils.db import get_connection
from erp_frontend import theme
from erp_frontend.components import ui, ui_effects
from erp_frontend.components.data_list import DataList


def _fmt_int(value: int) -> str:
    return f"{int(value):,}".replace(",", ".")


def _fmt_brl(value: float) -> str:
    return f"R$ {value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


class ProductModal(ctk.CTkToplevel):
    def __init__(self, master, product_id=None, initial_data=None, on_save=None):
        super().__init__(master)
        self.withdraw()
        self.title("Editar Produto" if product_id else "Novo Produto")
        self.configure(fg_color=theme.BG)
        self.transient(master)
        self.grab_set()

        self.product_id = product_id
        self.initial_data = initial_data or {}
        self.on_save = on_save
        self._updating = False

        self.setup_ui()
        self.load_data()
        self.bind("<Escape>", lambda e: self._close())
        self.protocol("WM_DELETE_WINDOW", self._close)
        self._show_window()

    def _show_window(self):
        ui_effects.show_modal(self, *theme.get_responsive_modal_size(self, "LG"))

    def _close(self):
        ui_effects.fade_out_and_destroy(self)

    def get_categorias(self):
        return [
            "A Definir", "Motor", "Alimentação", "Ignição", "Arrefecimento", "Lubrificação",
            "Admissão e Escape", "Transmissão", "Freios", "Suspensão", "Direção",
            "Rodas e Cubos", "Sistema Elétrico", "Iluminação", "Sensores e Eletrônica",
            "Climatização", "Carroceria", "Vidros", "Limpadores", "Interior",
            "Fechaduras e Segurança", "Borrachas e Vedação", "Fixação",
            "Fluidos e Produtos Químicos", "Acessórios"
        ]

    def _option_menu_kwargs(self):
        return dict(
            fg_color=theme.INPUT_BG,
            button_color=theme.SECONDARY,
            button_hover_color=theme.PRIMARY,
            text_color=theme.TEXT,
            font=theme.font_body(14),
            dropdown_font=theme.font_body(13),
            corner_radius=theme.RADIUS,
            height=40,
        )

    def setup_ui(self):
        self.frame = ctk.CTkFrame(self, fg_color="transparent")
        self.frame.pack(fill="both", expand=True, padx=theme.SP_6, pady=theme.SP_5)

        # Header
        header = ctk.CTkFrame(self.frame, fg_color="transparent")
        header.pack(fill="x", pady=(0, theme.SP_4))

        ctk.CTkLabel(
            header,
            text="EDITAR PRODUTO" if self.product_id else "NOVO PRODUTO",
            font=theme.font_title(20),
            text_color=theme.PRIMARY,
        ).pack(anchor="w")
        ctk.CTkLabel(
            header,
            text="Configure dados fiscais, precificação e controle de estoque",
            font=theme.font_body(12),
            text_color=theme.TEXT_MUTED,
        ).pack(anchor="w", pady=(2, 0))

        # Body (2 cards)
        body = ctk.CTkFrame(self.frame, fg_color="transparent")
        body.pack(fill="both", expand=True)
        body.grid_columnconfigure(0, weight=1, uniform="prod_col")
        body.grid_columnconfigure(1, weight=1, uniform="prod_col")
        body.grid_rowconfigure(0, weight=1)

        left_card = ui.Card(body)
        left_card.grid(row=0, column=0, sticky="nsew", padx=(0, theme.SP_2))

        self.col_left = ctk.CTkFrame(left_card, fg_color="transparent")
        self.col_left.pack(fill="both", expand=True, padx=theme.SP_5, pady=theme.SP_4)

        ctk.CTkLabel(
            self.col_left,
            text="IDENTIFICAÇÃO E FISCAL",
            font=theme.font_bold(11),
            text_color=theme.TEXT_MUTED,
        ).pack(anchor="w", pady=(0, theme.SP_3))

        ctk.CTkLabel(self.col_left, text="Categoria", font=theme.font_body(12), text_color=theme.TEXT_MUTED).pack(anchor="w")
        self.cb_categoria = ctk.CTkOptionMenu(
            self.col_left,
            values=self.get_categorias(),
            command=self.aplicar_margem_categoria,
            **self._option_menu_kwargs(),
        )
        self.cb_categoria.pack(fill="x", pady=(theme.SP_1, theme.SP_3))

        ctk.CTkLabel(self.col_left, text="Nome do Produto", font=theme.font_bold(13), text_color=theme.TEXT).pack(anchor="w")
        self.ent_nome = ctk.CTkEntry(self.col_left, **theme.entry_kwargs())
        self.ent_nome.pack(fill="x", pady=(theme.SP_1, theme.SP_3))

        row1 = ctk.CTkFrame(self.col_left, fg_color="transparent")
        row1.pack(fill="x", pady=(0, theme.SP_3))

        f_sku = ctk.CTkFrame(row1, fg_color="transparent")
        f_sku.pack(side="left", fill="x", expand=True, padx=(0, theme.SP_2))
        ctk.CTkLabel(f_sku, text="SKU / Referência", font=theme.font_body(12), text_color=theme.TEXT_MUTED).pack(anchor="w")
        self.ent_sku = ctk.CTkEntry(f_sku, **theme.entry_kwargs())
        self.ent_sku.pack(fill="x", pady=(theme.SP_1, 0))

        f_ean = ctk.CTkFrame(row1, fg_color="transparent")
        f_ean.pack(side="left", fill="x", expand=True, padx=theme.SP_1)
        ctk.CTkLabel(f_ean, text="EAN", font=theme.font_body(12), text_color=theme.TEXT_MUTED).pack(anchor="w")
        self.ent_ean = ctk.CTkEntry(f_ean, **theme.entry_kwargs())
        self.ent_ean.pack(fill="x", pady=(theme.SP_1, 0))

        f_ncm = ctk.CTkFrame(row1, fg_color="transparent")
        f_ncm.pack(side="left", fill="x", expand=True, padx=(theme.SP_2, 0))
        ctk.CTkLabel(f_ncm, text="NCM", font=theme.font_body(12), text_color=theme.TEXT_MUTED).pack(anchor="w")
        self.ent_ncm = ctk.CTkEntry(f_ncm, state='readonly', **theme.entry_kwargs(fg_color=theme.CARD_ALT))
        self.ent_ncm.pack(fill="x", pady=(theme.SP_1, 0))

        row1_5 = ctk.CTkFrame(self.col_left, fg_color="transparent")
        row1_5.pack(fill="x", pady=(0, theme.SP_2))

        f_cfop = ctk.CTkFrame(row1_5, fg_color="transparent")
        f_cfop.pack(side="left", fill="x", expand=True, padx=(0, theme.SP_2))
        ctk.CTkLabel(f_cfop, text="CFOP Padrão", font=theme.font_body(12), text_color=theme.TEXT_MUTED).pack(anchor="w")
        self.ent_cfop = ctk.CTkEntry(f_cfop, **theme.entry_kwargs())
        self.ent_cfop.pack(fill="x", pady=(theme.SP_1, 0))

        f_tipo = ctk.CTkFrame(row1_5, fg_color="transparent")
        f_tipo.pack(side="left", fill="x", expand=True, padx=(theme.SP_2, 0))
        ctk.CTkLabel(f_tipo, text="Tipo de Item", font=theme.font_body(12), text_color=theme.TEXT_MUTED).pack(anchor="w")
        self.cb_tipo = ctk.CTkOptionMenu(
            f_tipo,
            values=["Produto", "Serviço"],
            **self._option_menu_kwargs(),
        )
        self.cb_tipo.pack(fill="x", pady=(theme.SP_1, 0))

        # Right card
        right_card = ui.Card(body)
        right_card.grid(row=0, column=1, sticky="nsew", padx=(theme.SP_2, 0))

        self.col_right = ctk.CTkFrame(right_card, fg_color="transparent")
        self.col_right.pack(fill="both", expand=True, padx=theme.SP_5, pady=theme.SP_4)

        ctk.CTkLabel(
            self.col_right,
            text="PRECIFICAÇÃO E ESTOQUE",
            font=theme.font_bold(11),
            text_color=theme.TEXT_MUTED,
        ).pack(anchor="w", pady=(0, theme.SP_3))

        row_cost = ctk.CTkFrame(self.col_right, fg_color="transparent")
        row_cost.pack(fill="x", pady=(0, theme.SP_3))

        f_custo = ctk.CTkFrame(row_cost, fg_color="transparent")
        f_custo.pack(side="left", fill="x", expand=True, padx=(0, theme.SP_2))
        ctk.CTkLabel(f_custo, text="Custo Unitário (R$)", font=theme.font_bold(12), text_color=theme.TEXT).pack(anchor="w")
        self.ent_custo = ctk.CTkEntry(f_custo, **theme.entry_kwargs())
        self.ent_custo.pack(fill="x", pady=(theme.SP_1, 0))
        self.ent_custo.bind("<KeyRelease>", self.on_cost_change)

        f_atacado = ctk.CTkFrame(row_cost, fg_color="transparent")
        f_atacado.pack(side="left", fill="x", expand=True, padx=(theme.SP_2, 0))
        ctk.CTkLabel(f_atacado, text="Preço Atacado (R$)", font=theme.font_bold(12), text_color=theme.PRIMARY).pack(anchor="w")
        self.ent_atacado = ctk.CTkEntry(f_atacado, **theme.entry_kwargs(font=theme.font_bold(15)))
        self.ent_atacado.pack(fill="x", pady=(theme.SP_1, 0))

        row2 = ctk.CTkFrame(self.col_right, fg_color="transparent")
        row2.pack(fill="x", pady=(0, theme.SP_3))

        f_preco_container = ctk.CTkFrame(row2, fg_color="transparent")
        f_preco_container.pack(side="left", fill="x", expand=True, padx=(0, theme.SP_2))
        ctk.CTkLabel(f_preco_container, text="Preço Varejo (R$)", font=theme.font_bold(13), text_color=theme.SUCCESS).pack(anchor="w")
        self.ent_preco = ctk.CTkEntry(
            f_preco_container,
            **theme.entry_kwargs(font=theme.font_title(20), height=46, border_color=theme.SUCCESS),
        )
        self.ent_preco.pack(fill="x", pady=(theme.SP_1, 0))
        self.ent_preco.bind("<KeyRelease>", self.on_price_change)

        f_margem_container = ctk.CTkFrame(row2, fg_color="transparent")
        f_margem_container.pack(side="left", fill="x", expand=True, padx=(theme.SP_2, 0))
        ctk.CTkLabel(f_margem_container, text="Margem Lucro (%)", font=theme.font_bold(13), text_color=theme.INFO).pack(anchor="w")
        self.ent_margem = ctk.CTkEntry(
            f_margem_container,
            **theme.entry_kwargs(font=theme.font_bold(16), height=46),
        )
        self.ent_margem.pack(fill="x", pady=(theme.SP_1, 0))
        self.ent_margem.bind("<KeyRelease>", self.on_margin_change)

        row3 = ctk.CTkFrame(self.col_right, fg_color="transparent")
        row3.pack(fill="x", pady=(0, theme.SP_3))

        f_min_stock = ctk.CTkFrame(row3, fg_color="transparent")
        f_min_stock.pack(side="left", fill="x", expand=True, padx=(0, theme.SP_2))
        ctk.CTkLabel(f_min_stock, text="Estoque Mínimo", font=theme.font_body(12), text_color=theme.TEXT_MUTED).pack(anchor="w")
        self.ent_min_stock = ctk.CTkEntry(f_min_stock, **theme.entry_kwargs())
        self.ent_min_stock.pack(fill="x", pady=(theme.SP_1, 0))

        f_max_stock = ctk.CTkFrame(row3, fg_color="transparent")
        f_max_stock.pack(side="left", fill="x", expand=True, padx=theme.SP_1)
        ctk.CTkLabel(f_max_stock, text="Estoque Máximo", font=theme.font_body(12), text_color=theme.TEXT_MUTED).pack(anchor="w")
        self.ent_max_stock = ctk.CTkEntry(f_max_stock, **theme.entry_kwargs())
        self.ent_max_stock.pack(fill="x", pady=(theme.SP_1, 0))

        f_garantia = ctk.CTkFrame(row3, fg_color="transparent")
        f_garantia.pack(side="left", fill="x", expand=True, padx=(theme.SP_2, 0))
        ctk.CTkLabel(f_garantia, text="Garantia (Dias)", font=theme.font_body(12), text_color=theme.WARNING).pack(anchor="w")
        self.ent_garantia = ctk.CTkEntry(f_garantia, **theme.entry_kwargs())
        self.ent_garantia.pack(fill="x", pady=(theme.SP_1, 0))

        row4 = ctk.CTkFrame(self.col_right, fg_color="transparent")
        row4.pack(fill="x")

        f_medida = ctk.CTkFrame(row4, fg_color="transparent")
        f_medida.pack(side="left", fill="x", expand=True, padx=(0, theme.SP_2))
        ctk.CTkLabel(f_medida, text="Medida Pneu (Ex: 185/65 R15)", font=theme.font_body(12), text_color=theme.TEXT_MUTED).pack(anchor="w")
        self.ent_medida_pneu = ctk.CTkEntry(f_medida, **theme.entry_kwargs())
        self.ent_medida_pneu.pack(fill="x", pady=(theme.SP_1, 0))

        f_dot = ctk.CTkFrame(row4, fg_color="transparent")
        f_dot.pack(side="left", fill="x", expand=True, padx=(theme.SP_2, 0))
        ctk.CTkLabel(f_dot, text="DOT Pneu", font=theme.font_body(12), text_color=theme.TEXT_MUTED).pack(anchor="w")
        self.ent_dot = ctk.CTkEntry(f_dot, **theme.entry_kwargs())
        self.ent_dot.pack(fill="x", pady=(theme.SP_1, 0))

        # Footer buttons
        footer = ctk.CTkFrame(self.frame, fg_color="transparent")
        footer.pack(fill="x", side="bottom", pady=(theme.SP_4, 0))

        ctk.CTkButton(
            footer,
            text="SALVAR PRODUTO",
            command=self.save,
            height=42,
            width=180,
            **theme.btn_primary(font=theme.font_bold(14)),
        ).pack(side="right", padx=(theme.SP_3, 0))

        ctk.CTkButton(
            footer,
            text="CANCELAR",
            command=self._close,
            height=42,
            width=140,
            **theme.btn_danger(font=theme.font_bold(13)),
        ).pack(side="right")

    def aplicar_margem_categoria(self, nome_categoria):
        try:
            custo = float(self.ent_custo.get().replace(",", "."))
            if custo <= 0:
                return
            conn = get_connection()
            cur = conn.cursor()
            cur.execute("SELECT margem_padrao FROM categories WHERE nome = ?", (nome_categoria,))
            row = cur.fetchone()
            conn.close()
            if row and row['margem_padrao']:
                margem = float(row['margem_padrao'])
                novo_preco = custo * (1 + (margem / 100))

                self.ent_preco.delete(0, 'end')
                self.ent_preco.insert(0, f"{novo_preco:.2f}")
                self.on_price_change()
        except ValueError:
            pass

    def load_data(self):
        if not self.product_id:
            self.ent_nome.insert(0, self.initial_data.get('nome', ''))
            self.ent_sku.insert(0, self.initial_data.get('sku', ''))
            self.ent_ean.insert(0, self.initial_data.get('codigo_barras', ''))
            self.ent_ncm.configure(state='normal')
            self.ent_ncm.insert(0, self.initial_data.get('ncm', ''))
            self.ent_ncm.configure(state='readonly')
            self.ent_cfop.insert(0, self.initial_data.get('cfop_padrao', ''))
            self.ent_atacado.insert(0, f"{self.initial_data.get('preco_atacado', 0.0):.2f}")
            self.ent_min_stock.insert(0, f"{self.initial_data.get('estoque_minimo', 0.0):.2f}")
            self.ent_max_stock.insert(0, f"{self.initial_data.get('estoque_maximo', 0.0):.2f}")
            self.ent_garantia.insert(0, str(self.initial_data.get('dias_garantia', 0)))
            self.cb_tipo.set("Serviço" if self.initial_data.get('is_servico') else "Produto")

            custo = self.initial_data.get('custo', 0.0)
            self.ent_custo.insert(0, f"{custo:.2f}")
            self.ent_preco.insert(0, "0.00")

            # Pré-seleciona a categoria se ela foi adivinhada na tela de NF-e
            categoria_id = self.initial_data.get('categoria_id')
            if categoria_id:
                conn = get_connection()
                cat_row = conn.cursor().execute("SELECT nome FROM categories WHERE id = ?", (categoria_id,)).fetchone()
                conn.close()
                if cat_row:
                    self.cb_categoria.set(cat_row['nome'])

            # Se o produto novo tem NCM (veio da NF-e), bloqueia a edição da categoria.
            if self.initial_data.get('ncm'):
                self.cb_categoria.configure(state='disabled')

            self.ent_margem.insert(0, "0.00")
            self._update_margin_color(0.0)
            return

        conn = get_connection()
        cur = conn.cursor()
        cur.execute("SELECT * FROM products WHERE id = ?", (self.product_id,))
        row = cur.fetchone()

        if row:
            self.ent_nome.insert(0, row['nome'] or "")
            self.ent_sku.insert(0, row['sku'] or "")
            self.ent_ean.insert(0, row['codigo_barras'] or "")
            self.ent_ncm.configure(state='normal')
            self.ent_ncm.insert(0, row['ncm'] or "")
            self.ent_ncm.configure(state='readonly')
            self.ent_cfop.insert(0, row['cfop_padrao'] or "")
            self.ent_min_stock.insert(0, f"{row['estoque_minimo'] or 0.0:.2f}")
            self.ent_max_stock.insert(0, f"{row['estoque_maximo'] or 0.0:.2f}")
            self.ent_garantia.insert(0, str(row['dias_garantia'] if 'dias_garantia' in row.keys() and row['dias_garantia'] is not None else 0))

            medida = row['medida_pneu'] if 'medida_pneu' in row.keys() and row['medida_pneu'] is not None else ''
            self.ent_medida_pneu.insert(0, str(medida))

            dot = row['dot'] if 'dot' in row.keys() and row['dot'] is not None else ''
            self.ent_dot.insert(0, str(dot))
            self.ent_atacado.insert(0, f"{row['preco_atacado'] or 0.0:.2f}")
            self.cb_tipo.set("Serviço" if row['is_servico'] else "Produto")

            custo = row['custo'] or 0.0
            preco = row['preco_venda'] or 0.0
            self.ent_custo.insert(0, f"{custo:.2f}")
            self.ent_preco.insert(0, f"{preco:.2f}")

            if row['categoria_id']:
                cur.execute("SELECT nome FROM categories WHERE id = ?", (row['categoria_id'],))
                cat_row = cur.fetchone()
                if cat_row:
                    self.cb_categoria.set(cat_row['nome'])

            # Se o produto existente tem NCM, bloqueia a edição da categoria.
            if row['ncm']:
                self.cb_categoria.configure(state='disabled')

        conn.close()
        self.on_price_change()

    def _update_margin_color(self, margem: float):
        if margem < 0:
            self.ent_margem.configure(text_color=theme.DANGER)
        else:
            self.ent_margem.configure(text_color=theme.TEXT)

    def on_cost_change(self, event=None):
        self.on_margin_change()

    def on_price_change(self, event=None):
        if self._updating:
            return
        self._updating = True
        try:
            custo = float(self.ent_custo.get().replace(",", "."))
            preco = float(self.ent_preco.get().replace(",", "."))
            if custo > 0:
                margem = ((preco - custo) / custo) * 100
            else:
                margem = 100.0 if preco > 0 else 0.0
            self.ent_margem.delete(0, "end")
            self.ent_margem.insert(0, f"{margem:.2f}")
            self._update_margin_color(margem)
        except ValueError:
            pass
        self._updating = False

    def on_margin_change(self, event=None):
        if self._updating:
            return
        self._updating = True
        try:
            custo = float(self.ent_custo.get().replace(",", "."))
            margem = float(self.ent_margem.get().replace(",", "."))
            preco = custo + (custo * (margem / 100))
            self.ent_preco.delete(0, "end")
            self.ent_preco.insert(0, f"{preco:.2f}")
            self._update_margin_color(margem)
        except ValueError:
            pass
        self._updating = False

    def save(self):
        nome = self.ent_nome.get().strip()
        sku = self.ent_sku.get().strip()
        ean = self.ent_ean.get().strip()
        prev_ncm_state = self.ent_ncm.cget('state')
        self.ent_ncm.configure(state='normal')
        ncm = self.ent_ncm.get().strip()
        self.ent_ncm.configure(state=prev_ncm_state)
        cfop = self.ent_cfop.get().strip()
        is_servico = 1 if self.cb_tipo.get() == "Serviço" else 0
        categoria_nome = self.cb_categoria.get()

        try:
            custo = float(self.ent_custo.get().replace(",", "."))
            preco = float(self.ent_preco.get().replace(",", "."))
            atacado = float(self.ent_atacado.get().replace(",", "."))
            min_stock = float(self.ent_min_stock.get().replace(",", "."))
            max_stock = float(self.ent_max_stock.get().replace(",", "."))
            dias_garantia = int(self.ent_garantia.get().strip() or 0)
        except ValueError:
            ui_effects.show_toast(self, "Valores numéricos inválidos.", "error")
            return

        if not nome:
            ui_effects.show_toast(self, "Nome é obrigatório.", "error")
            return

        # Validação do Preço de Varejo
        if preco <= 0:
            ui_effects.show_toast(self, "O Preço de Varejo deve ser maior que zero.", "error")
            return

        conn = get_connection()
        cur = conn.cursor()

        categoria_id = None  # Default para nulo
        if categoria_nome:
            cur.execute("SELECT id FROM categories WHERE nome = ?", (categoria_nome,))
            cat_row = cur.fetchone()
            if cat_row:
                categoria_id = cat_row['id']

        # Lógica de aprendizado: se o usuário definiu uma categoria e o produto tem NCM, o sistema aprende.
        if categoria_id and ncm:
            categorization_service.learn_ncm_category(ncm, categoria_id, conn=conn)

        try:
            if self.product_id:
                cur.execute(
                    "UPDATE products SET nome=?, sku=?, codigo_barras=?, ncm=?, custo=?, preco_venda=?, cfop_padrao=?, preco_atacado=?, is_servico=?, estoque_minimo=?, estoque_maximo=?, categoria_id=?, dias_garantia=?, medida_pneu=?, dot=? WHERE id=?",
                    (
                        nome, sku, ean, ncm, custo, preco, cfop, atacado, is_servico,
                        min_stock, max_stock, categoria_id, dias_garantia,
                        self.ent_medida_pneu.get().strip(), self.ent_dot.get().strip(),
                        self.product_id,
                    ),
                )
            else:
                try:
                    from erp_backend.core.normalizer import normalize
                    nome_norm = normalize(nome)
                except ImportError:
                    nome_norm = nome.upper()
                referencia = self.initial_data.get('referencia')
                fornecedor_id = self.initial_data.get('fornecedor_id')
                cur.execute(
                    "INSERT INTO products (nome, nome_normalizado, sku, codigo_barras, ncm, referencia, fornecedor_id, custo, preco_venda, estoque_atual, cfop_padrao, preco_atacado, is_servico, estoque_minimo, estoque_maximo, categoria_id, dias_garantia, medida_pneu, dot) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        nome, nome_norm, sku, ean, ncm, referencia, fornecedor_id,
                        custo, preco, cfop, atacado, is_servico, min_stock, max_stock,
                        categoria_id, dias_garantia,
                        self.ent_medida_pneu.get().strip(), self.ent_dot.get().strip(),
                    ),
                )
            conn.commit()
            if self.on_save:
                self.on_save()
            ui_effects.show_toast(self.master, "Produto salvo com sucesso!", "success")
            self._close()
        except Exception as e:
            conn.rollback()
            ui_effects.show_toast(self, str(e), "error")
        finally:
            conn.close()


class ProductsView(ctk.CTkFrame):
    def __init__(self, master, app_window, **kwargs):
        super().__init__(master, fg_color=theme.BG, **kwargs)
        self.app_window = app_window
        self._selected_product_data = None
        self.setup_ui()
        self.load_data()
        self.bind_shortcuts()

    def bind_shortcuts(self):
        self.app_window.bind("<F2>", lambda e: self.edit_selected())
        self.app_window.bind("<F5>", lambda e: self.load_data())
        self.app_window.bind("<F6>", lambda e: self.import_nfe())

    def unbind_shortcuts(self):
        self.app_window.unbind("<F2>")
        self.app_window.unbind("<F5>")
        self.app_window.unbind("<F6>")

    def destroy(self):
        self.unbind_shortcuts()
        super().destroy()

    def setup_ui(self):
        # Header
        header = ui.PageHeader(self, title="Produtos", subtitle="Gerencie seu estoque de peças e serviços")
        header.pack(fill="x", padx=theme.SP_6, pady=(theme.SP_5, theme.SP_3))

        btn_recalc = ctk.CTkButton(
            header.actions_frame,
            text="Recalcular",
            command=self.recalc_stock,
            height=38,
            **theme.btn_ghost(text_color=theme.TEXT_MUTED, font=theme.font_body(12)),
        )
        btn_recalc.pack(side="left", padx=(0, theme.SP_2))

        btn_new = ctk.CTkButton(
            header.actions_frame,
            text="Novo Produto",
            command=self.new_product,
            height=38,
            **theme.btn_primary(font=theme.font_bold(13)),
        )
        btn_new.pack(side="left", padx=(0, theme.SP_2))

        btn_import = ctk.CTkButton(
            header.actions_frame,
            text="Importar NF-e",
            command=self.import_nfe,
            height=38,
            **theme.btn_secondary(font=theme.font_bold(13)),
        )
        btn_import.pack(side="left")

        # 3 StatCard row
        stats_frame = ctk.CTkFrame(self, fg_color="transparent")
        stats_frame.pack(fill="x", padx=theme.SP_6, pady=(0, theme.SP_4))

        self.stat_total = ui.StatCard(
            stats_frame,
            title="TOTAL DE PRODUTOS",
            value="0",
            icon="box",
            accent_color=theme.PRIMARY,
        )
        self.stat_total.pack(side="left", fill="x", expand=True, padx=(0, theme.SP_3))

        self.stat_critical = ui.StatCard(
            stats_frame,
            title="ESTOQUE CRÍTICO",
            value="0",
            icon="warning",
            accent_color=theme.DANGER,
        )
        self.stat_critical.pack(side="left", fill="x", expand=True, padx=(0, theme.SP_3))

        self.stat_value = ui.StatCard(
            stats_frame,
            title="VALOR EM ESTOQUE",
            value="R$ 0,00",
            icon="trending-up",
            accent_color=theme.SUCCESS,
        )
        self.stat_value.pack(side="left", fill="x", expand=True)

        # Main Card (Search + DataList)
        card = ui.Card(self)
        card.pack(fill="both", expand=True, padx=theme.SP_6, pady=(0, theme.SP_5))

        search_frame = ctk.CTkFrame(card, fg_color="transparent")
        search_frame.pack(fill="x", padx=theme.SP_4, pady=(theme.SP_4, theme.SP_3))

        self.search_entry = ui.SearchEntry(
            search_frame,
            on_search=lambda v: self.load_data(),
            placeholder_text="Buscar por nome, SKU, EAN...",
        )
        self.search_entry.pack(side="left", fill="x", expand=True)

        # Empty State
        self.empty_state = ui.EmptyState(card, icon="search", title="Nenhum produto encontrado")

        def _product_status_badge(val):
            if val == "OK":
                return "success"
            elif val == "BAIXO":
                return "warning"
            else:
                return "danger"

        columns = [
            {"title": "NOME", "field": "name", "width": 340, "anchor": "w"},
            {"title": "CATEGORIA", "field": "category", "width": 150, "anchor": "w", "text_color": theme.TEXT_MUTED},
            {"title": "SKU", "field": "sku", "width": 100, "anchor": "w", "text_color": theme.TEXT_MUTED},
            {"title": "ESTOQUE", "field": "stock", "width": 90, "anchor": "w"},
            {"title": "PREÇO", "field": "price", "width": 110, "anchor": "w"},
            {"title": "STATUS", "field": "status", "width": 120, "anchor": "w", "is_badge": True, "badge_kind_func": _product_status_badge},
        ]

        self.data_list = DataList(
            card,
            columns=columns,
            on_item_click=self._on_item_click,
            on_item_double_click=self.edit_selected_from_data,
            on_item_right_click=self._show_context_menu_from_data,
            page_size=30,
        )
        self.data_list.pack(fill="both", expand=True, padx=theme.SP_4, pady=(0, theme.SP_3))

        self._create_context_menu()

    def _on_item_click(self, data):
        self._selected_product_data = data

    def load_data(self, event=None):
        query = self.search_entry.get().strip()

        conn = get_connection()
        cur = conn.cursor()

        sql = """
            SELECT p.id, p.nome, p.sku, p.codigo_barras, p.estoque_atual, p.estoque_minimo, p.is_servico, p.custo, p.preco_venda, s.razao_social, c.nome as categoria_nome
            FROM products p
            LEFT JOIN suppliers s ON p.fornecedor_id = s.id
            LEFT JOIN categories c ON p.categoria_id = c.id
        """
        params = ()
        if query:
            q = f"%{query}%"
            sql += " WHERE p.nome LIKE ? OR p.sku LIKE ? OR p.codigo_barras LIKE ? OR s.razao_social LIKE ?"
            params = (q, q, q, q)

        sql += " ORDER BY p.nome"
        cur.execute(sql, params)
        rows = cur.fetchall()

        cur.execute("SELECT COUNT(id) FROM products")
        total_prod = cur.fetchone()[0] or 0

        cur.execute("SELECT COUNT(id) FROM products WHERE COALESCE(is_servico, 0) = 0 AND estoque_minimo > 0 AND estoque_atual <= estoque_minimo")
        critical = cur.fetchone()[0] or 0

        cur.execute("SELECT SUM(estoque_atual * custo) FROM products WHERE estoque_atual > 0")
        total_val = cur.fetchone()[0] or 0.0

        self.stat_total.lbl_value.configure(text=_fmt_int(total_prod))
        self.stat_critical.lbl_value.configure(text=_fmt_int(critical))
        self.stat_value.lbl_value.configure(text=_fmt_brl(total_val))

        if not rows:
            self.data_list.pack_forget()
            self.empty_state.pack(fill="both", expand=True, pady=theme.SP_10)
        else:
            self.empty_state.pack_forget()
            self.data_list.pack(fill="both", expand=True, padx=theme.SP_4, pady=(0, theme.SP_3))

            data = []
            for row in rows:
                est = row['estoque_atual'] or 0.0
                est_min = row['estoque_minimo'] or 0.0
                is_servico = bool(row['is_servico'])
                custo = row['custo'] or 0.0
                categoria = row['categoria_nome'] or "A Classificar"

                if is_servico:
                    status = "OK"
                elif est <= 0:
                    status = "SEM ESTOQUE"
                elif est_min > 0 and est <= est_min:
                    status = "BAIXO"
                else:
                    status = "OK"

                data.append({
                    "id": row['id'],
                    "name": row['nome'],
                    "category": categoria,
                    "sku": row['sku'] or "--",
                    "ean": row['codigo_barras'] or "--",
                    "stock": f"{est:.3f}".rstrip('0').rstrip('.'),
                    "cost": _fmt_brl(custo),
                    "price": _fmt_brl(row['preco_venda'] or 0.0),
                    "status": status,
                })

            self.data_list.set_data(data)

        conn.close()

    def on_search(self, event):
        self.load_data()

    def _create_context_menu(self):
        self.context_menu = Menu(
            self,
            tearoff=0,
            font=theme.font_body(12),
            bg=theme.CARD,
            fg=theme.TEXT,
            activebackground=theme.PRIMARY,
            activeforeground=theme.PRIMARY_FOREGROUND,
        )
        self.context_menu.add_command(label="Novo Produto", command=self.new_product)
        self.context_menu.add_command(label="Editar Produto Selecionado", command=lambda: None)
        self.context_menu.add_separator()
        self.context_menu.add_command(label="Importar NF-e", command=self.import_nfe)

    def _show_context_menu_from_data(self, event, data):
        self._selected_product_data = data
        self.context_menu.entryconfigure("Editar Produto Selecionado", command=lambda: self.edit_selected_from_data(data))
        self.context_menu.post(event.x_root, event.y_root)

    def new_product(self):
        ProductModal(self, on_save=self.load_data)

    def edit_selected_from_data(self, data):
        product_id = int(data['id'])
        ProductModal(self, product_id=product_id, on_save=self.load_data)

    def edit_selected(self):
        if self._selected_product_data:
            self.edit_selected_from_data(self._selected_product_data)

    def import_nfe(self):
        from erp_frontend.nfe_view import NFeView
        self.app_window.show_view(NFeView)

    def recalc_stock(self):
        try:
            from erp_backend.core.stock_reconciliation import detect_stock_inconsistencies
            from erp_backend.services.stock_service import recompute_stock
            anomalies = detect_stock_inconsistencies()
            if not anomalies:
                messagebox.showinfo("Estoque", "Estoque está perfeitamente consistente.")
                return
            for a in anomalies:
                recompute_stock(a['product_id'])
            messagebox.showinfo("Estoque", f"{len(anomalies)} inconsistências corrigidas.")
            self.load_data()
        except ImportError:
            messagebox.showerror("Erro", "Módulo de reconciliação não disponível.")
