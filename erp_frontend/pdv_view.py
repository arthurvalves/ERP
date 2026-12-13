import customtkinter as ctk
from tkinter import messagebox, ttk
from erp_frontend.components.table import TableComponent
from erp_frontend.components.scanner_input import InputBarScanner
from erp_backend.services.printer_service import get_default_printer, generate_receipt_text, save_receipt_pdf
from erp_backend.services.product_service import search_by_barcode, get_by_sku
from erp_backend.services.sales_service import process_sale_transaction
from erp_frontend import theme

from erp_frontend.components import ui_effects

class DiscountModal(ctk.CTkToplevel):
    def __init__(self, master, item_total_price, current_discount=0.0):
        super().__init__(master)
        self.withdraw()
        self.title("💸 Aplicar Desconto no Item")
        self.configure(fg_color=theme.BG)
        self.transient(master)
        self.grab_set()

        self.item_total_price = item_total_price
        self.result = current_discount
        self._updating = False

        self.setup_ui()
        if hasattr(self, 'on_value_change'):
            self.on_value_change()
        self.bind("<Escape>", lambda e: self._close())
        self.protocol("WM_DELETE_WINDOW", self._close)
        self.after(10, self._show_window)
        
    def _show_window(self):
        ui_effects.center_window(self, *theme.MODAL_SIZE_SM)
        ui_effects.fade_in(self)

    def _close(self):
        ui_effects.fade_out_and_destroy(self)

    def get_input(self):
        self.wait_window()
        return self.result

    def apply(self):
        try:
            val = float(self.ent_value.get().replace(",", "."))
            self.result = val
        except ValueError:
            pass
        self._close()

    def on_percent_change(self, event=None):
        if self._updating: return
        self._updating = True
        try:
            pct = float(self.ent_percent.get().replace(",", "."))
            val = self.item_total_price * (pct / 100)
            self.ent_value.delete(0, 'end')
            self.ent_value.insert(0, f"{val:.2f}")
            self.lbl_final_price.configure(text=f"Preço Final: R$ {self.item_total_price - val:.2f}")
        except ValueError:
            pass
        self._updating = False

    def on_value_change(self, event=None):
        if self._updating: return
        self._updating = True
        try:
            val = float(self.ent_value.get().replace(",", "."))
            pct = (val / self.item_total_price) * 100 if self.item_total_price else 0
            self.ent_percent.delete(0, 'end')
            self.ent_percent.insert(0, f"{pct:.2f}")
            self.lbl_final_price.configure(text=f"Preço Final: R$ {self.item_total_price - val:.2f}")
        except ValueError:
            pass
        self._updating = False

    def setup_ui(self):
        main_frame = ctk.CTkFrame(self, fg_color="transparent")
        main_frame.pack(fill="both", expand=True, padx=20, pady=20)

        ctk.CTkLabel(main_frame, text=f"Valor Original do Item: R$ {self.item_total_price:.2f}", font=theme.font_body(16), text_color=theme.TEXT).pack(pady=(0, 20))

        f_percent = ctk.CTkFrame(main_frame, fg_color="transparent")
        f_percent.pack(fill="x", pady=5)
        ctk.CTkLabel(f_percent, text="Desconto (%):", font=theme.font_bold(14), text_color=theme.TEXT).pack(side="left", padx=(0, 10))
        self.ent_percent = ctk.CTkEntry(f_percent, font=theme.font_body(16), fg_color=theme.INPUT_BG, border_color=theme.SECONDARY, height=40)
        self.ent_percent.pack(side="left", fill="x", expand=True)
        self.ent_percent.bind("<KeyRelease>", self.on_percent_change)

        f_value = ctk.CTkFrame(main_frame, fg_color="transparent")
        f_value.pack(fill="x", pady=5)
        ctk.CTkLabel(f_value, text="Desconto (R$):", font=theme.font_bold(14), text_color=theme.TEXT).pack(side="left", padx=(0, 10))
        self.ent_value = ctk.CTkEntry(f_value, font=theme.font_body(16), fg_color=theme.INPUT_BG, border_color=theme.SECONDARY, height=40)
        self.ent_value.pack(side="left", fill="x", expand=True)
        self.ent_value.insert(0, f"{self.result:.2f}")
        self.ent_value.bind("<KeyRelease>", self.on_value_change)

        self.lbl_final_price = ctk.CTkLabel(main_frame, text="", font=theme.font_title(20), text_color=theme.SUCCESS)
        self.lbl_final_price.pack(pady=20)

        btn_frame = ctk.CTkFrame(main_frame, fg_color="transparent")
        btn_frame.pack(side="bottom", fill="x", pady=10)
        ctk.CTkButton(btn_frame, text="✅ APLICAR", command=self.apply, height=40, **theme.btn_primary()).pack(fill="x")


class PaymentModal(ctk.CTkToplevel):
    def __init__(self, master, cart, total, on_success):
        super().__init__(master)
        self.withdraw()
        self.title("💳 Checkout / Pagamento")
        self.configure(fg_color=theme.BG)
        self.transient(master)
        self.grab_set()

        self.cart = cart
        self.total = total
        self.on_success = on_success
        
        self.payment_methods = ["DINHEIRO", "PIX", "CARTÃO DE CRÉDITO", "CARTÃO DE DÉBITO", "CREDIÁRIO"]
        self.current_payment_method = "DINHEIRO"
        self.customer_id = None
        self.credit_installments_count = 1
        self._processing_sale = False
        
        self.setup_ui()
        self.bind_shortcuts()
        self.protocol("WM_DELETE_WINDOW", self._close)
        self.after(10, self._show_window)
        
    def _show_window(self):
        ui_effects.center_window(self, *theme.get_responsive_modal_size(self, "XL"))
        ui_effects.fade_in(self)

    def close(self):
        ui_effects.fade_out_and_destroy(self)
        
    def _close(self, event=None):
        self.close()

    def setup_ui(self):
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=20, pady=20)
        
        title_lbl = ctk.CTkLabel(header, text="💳 FINALIZAR VENDA", font=theme.font_title(28), text_color=theme.PRIMARY)
        title_lbl.pack(side="left")
        
        self.lbl_total = ctk.CTkLabel(header, text=f"R$ {self.total:.2f}", font=theme.font_title(48), text_color=theme.SUCCESS)
        self.lbl_total.pack(side="right")

        content = ctk.CTkFrame(self, fg_color="transparent")
        content.pack(fill="both", expand=True, padx=20, pady=10)

        # LEFT PANEL (Summary)
        f_summary = ctk.CTkFrame(content, **theme.card_frame_kwargs())
        f_summary.pack(side="left", fill="both", expand=True, padx=(0, 10))
        
        ctk.CTkLabel(f_summary, text="👤 IDENTIFICAÇÃO", font=theme.font_heading(16), text_color=theme.TEXT).pack(anchor="w", padx=20, pady=(20, 5))
        
        cust_row = ctk.CTkFrame(f_summary, fg_color="transparent")
        cust_row.pack(fill="x", padx=20, pady=(0, 20))
        self.lbl_customer = ctk.CTkLabel(cust_row, text="CONSUMIDOR FINAL", font=theme.font_bold(18), text_color=theme.PRIMARY)
        self.lbl_customer.pack(side="left")
        
        btn_cust = ctk.CTkButton(cust_row, text="Vincular Cliente [F5]", command=self.select_customer_for_credit, width=120, **theme.btn_outline())
        btn_cust.pack(side="right")

        ctk.CTkLabel(f_summary, text="📝 RESUMO DOS ITENS", font=theme.font_heading(16), text_color=theme.TEXT).pack(anchor="w", padx=20, pady=5)
        
        summary_text = ctk.CTkTextbox(f_summary, font=theme.font_mono(14), state="normal", fg_color=theme.INPUT_BG)
        summary_text.pack(fill="both", expand=True, padx=20, pady=(0, 20))
        
        for item in self.cart:
            sub = (item['quantidade'] * item['preco_unitario']) - item.get('desconto_item', 0.0)
            linha = f"{item['quantidade']:>3}x {item['product'].nome[:20]:<20} | R$ {sub:.2f}\n"
            summary_text.insert("end", linha)
        summary_text.configure(state="disabled")

        # RIGHT PANEL (Payment)
        f_pay = ctk.CTkFrame(content, **theme.card_frame_kwargs())
        f_pay.pack(side="right", fill="both", expand=True, padx=(10, 0))

        ctk.CTkLabel(f_pay, text="💳 FORMA DE PAGAMENTO", font=theme.font_heading(16), text_color=theme.TEXT).pack(pady=(20, 5))

        self.methods_frame = ctk.CTkFrame(f_pay, fg_color="transparent")
        self.methods_frame.pack(fill="x", padx=10, pady=5)
        self.methods_frame.grid_columnconfigure((0, 1, 2), weight=1)

        self.btn_methods = {}
        for i, method in enumerate(self.payment_methods):
            icons = {"DINHEIRO": "💵", "PIX": "❖", "CARTÃO DE CRÉDITO": "💳", "CARTÃO DE DÉBITO": "💳", "CREDIÁRIO": "📝"}
            btn = ctk.CTkButton(
                self.methods_frame, text=f"{icons.get(method, '')}\n{method}", height=60, font=theme.font_bold(14),
                fg_color=theme.PRIMARY if method == self.current_payment_method else theme.CARD_ALT,
                text_color=theme.PRIMARY_FOREGROUND if method == self.current_payment_method else theme.TEXT_MUTED,
                command=lambda m=method: self.set_payment_method(m)
            )
            btn.grid(row=i//3, column=i%3, sticky="nsew", padx=5, pady=5)
            self.btn_methods[method] = btn

        ctk.CTkLabel(f_pay, text="Desconto Total Extra (R$):", font=theme.font_body(14), text_color=theme.TEXT_MUTED).pack(anchor="w", padx=20, pady=(10,0))
        self.ent_desconto = ctk.CTkEntry(f_pay, font=("Poppins", 24), height=50, fg_color=theme.INPUT_BG, border_color=theme.SECONDARY)
        self.ent_desconto.pack(fill="x", padx=20, pady=(0, 20))
        self.ent_desconto.insert(0, "0.00")
        self.ent_desconto.bind("<KeyRelease>", lambda e: self.update_total_display())

        self.dynamic_frame = ctk.CTkFrame(f_pay, fg_color="transparent")
        self.dynamic_frame.pack(fill="both", expand=True)
        
        # Dinheiro
        self.f_dinheiro = ctk.CTkFrame(self.dynamic_frame, fg_color="transparent")
        ctk.CTkLabel(self.f_dinheiro, text="Valor Recebido (R$):", font=theme.font_body(14), text_color=theme.TEXT_MUTED).pack(anchor="w", padx=20)
        self.ent_recebido = ctk.CTkEntry(self.f_dinheiro, font=("Poppins", 32, "bold"), height=60, fg_color=theme.INPUT_BG, border_color=theme.SECONDARY)
        self.ent_recebido.pack(fill="x", padx=20, pady=5)
        self.ent_recebido.bind("<KeyRelease>", lambda e: self.update_total_display())
        self.lbl_troco = ctk.CTkLabel(self.f_dinheiro, text="Troco: R$ 0.00", font=("Poppins", 28, "bold"), text_color=theme.WARNING)
        self.lbl_troco.pack(anchor="w", padx=20, pady=10)

        # Crediario
        self.f_crediario = ctk.CTkFrame(self.dynamic_frame, fg_color="transparent")
        ctk.CTkLabel(self.f_crediario, text="Número de Parcelas:", font=theme.font_body(14), text_color=theme.TEXT_MUTED).pack(anchor="w", padx=20)
        self.ent_installments = ctk.CTkEntry(self.f_crediario, font=("Poppins", 32, "bold"), height=60, fg_color=theme.INPUT_BG, border_color=theme.SECONDARY)
        self.ent_installments.pack(fill="x", padx=20, pady=5)
        self.ent_installments.insert(0, "1")
        self.btn_cred_cust = ctk.CTkButton(self.f_crediario, text="VINCULAR CLIENTE [F5]", command=self.select_customer_for_credit, height=45, **theme.btn_outline())
        self.btn_cred_cust.pack(fill="x", padx=20, pady=5)
        self.lbl_cred_interest = ctk.CTkLabel(self.f_crediario, text="* Venda no crediário possui acréscimo de 50%.", font=theme.font_bold(12), text_color=theme.WARNING)
        self.lbl_cred_interest.pack(anchor="w", padx=20)

        # Crédito
        self.f_credito = ctk.CTkFrame(self.dynamic_frame, fg_color="transparent")
        ctk.CTkLabel(self.f_credito, text="Opções de Parcelamento:", font=theme.font_body(14), text_color=theme.TEXT_MUTED).pack(anchor="w", padx=20)
        self.cb_credit_installments = ctk.CTkOptionMenu(self.f_credito, font=("Poppins", 20, "bold"), height=60, fg_color=theme.INPUT_BG, text_color=theme.TEXT, dropdown_font=("Poppins", 16), command=self.on_credit_select)
        self.cb_credit_installments.pack(fill="x", padx=20, pady=5)

        # BOTTOM CONTROLS
        f_btn = ctk.CTkFrame(self, fg_color="transparent")
        f_btn.pack(fill="x", side="bottom", pady=20, padx=20)
        
        self.chk_imprimir = ctk.CTkCheckBox(f_btn, text="Imprimir / Gerar Recibo", font=theme.font_bold(14), checkbox_height=30, checkbox_width=30)
        self.chk_imprimir.pack(side="left", padx=20)
        btn_confirm = ctk.CTkButton(f_btn, text="✅ [ENTER] FINALIZAR", height=60, command=self.confirm, **theme.btn_success(font=theme.font_bold(20)))
        btn_confirm.pack(side="right", padx=(20, 0))
        
        btn_cancel = ctk.CTkButton(f_btn, text="❌ [ESC] CANCELAR", height=60, command=self._close, **theme.btn_danger(font=theme.font_body(20)))
        btn_cancel.pack(side="right")
        
        self.set_payment_method("DINHEIRO")

    def bind_shortcuts(self):
        self.bind("<F5>", lambda e: self.select_customer_for_credit())
        self.bind("<Return>", lambda e: self.confirm())
        self.bind("<Escape>", self._close)

    def set_payment_method(self, method):
        self.current_payment_method = method
        for m, btn in self.btn_methods.items():
            if m == method:
                btn.configure(fg_color=theme.PRIMARY, text_color=theme.TEXT)
            else:
                btn.configure(fg_color=theme.CARD_ALT, text_color=theme.TEXT_MUTED)
                
        self.f_dinheiro.pack_forget()
        self.f_crediario.pack_forget()
        self.f_credito.pack_forget()

        if method == "DINHEIRO":
            self.f_dinheiro.pack(fill="x", pady=10)
            self.ent_recebido.focus_set()
        elif method == "CREDIÁRIO":
            self.f_crediario.pack(fill="x", pady=10)
            self.ent_installments.focus_set()
            if not self.customer_id:
                ui_effects.show_toast(self, "Atenção: Venda no crediário exige Cliente vinculado.", "warning")
        elif method == "CARTÃO DE CRÉDITO":
            self.f_credito.pack(fill="x", pady=10)
            
        self.update_total_display()

    def on_credit_select(self, value):
        try:
            self.credit_installments_count = int(value.split('x')[0])
        except:
            self.credit_installments_count = 1
        self.update_total_display(rebuild_credit_options=False)

    def calculate_final_total(self):
        try: desc = float(self.ent_desconto.get().replace(",", "."))
        except ValueError: desc = 0.0
        
        base = max(0.0, self.total - desc)
        interest_added = 0.0
        
        if self.current_payment_method == "CARTÃO DE CRÉDITO" and self.credit_installments_count > 3:
            # 0.58% per installment after 3
            rate = self.credit_installments_count * 0.0058
            interest_added = base * rate
        elif self.current_payment_method == "CREDIÁRIO":
            # 50% interest on Crediário
            interest_added = base * 0.50
            
        return base + interest_added, desc, interest_added

    def update_total_display(self, rebuild_credit_options=True):
        final_total, desc, interest = self.calculate_final_total()
        self.lbl_total.configure(text=f"R$ {final_total:.2f}")
        
        if self.current_payment_method == "DINHEIRO":
            try: val = float(self.ent_recebido.get().replace(",", "."))
            except ValueError: val = 0.0
            troco = val - final_total
            if troco >= 0:
                self.lbl_troco.configure(text=f"Troco a devolver: R$ {troco:.2f}", text_color=theme.SUCCESS)
            else:
                self.lbl_troco.configure(text=f"Faltam: R$ {abs(troco):.2f}", text_color=theme.DANGER)
                
        elif self.current_payment_method == "CARTÃO DE CRÉDITO" and rebuild_credit_options:
            base_for_credit = max(0.0, self.total - desc)
            options = []
            current_found = False
            for i in range(1, 13):
                if i <= 3:
                    val = base_for_credit
                    juros_str = "sem juros"
                else:
                    fee = i * 0.0058
                    val = base_for_credit * (1 + fee)
                    juros_str = "com juros"
                parcela = val / i
                opt_str = f"{i}x de R$ {parcela:.2f} ({juros_str})"
                options.append(opt_str)
            
            self.cb_credit_installments.configure(values=options)
            
            # preserve selection if valid
            selected_str = options[0]
            if 1 <= self.credit_installments_count <= 12:
                selected_str = options[self.credit_installments_count - 1]
            self.cb_credit_installments.set(selected_str)

    def select_customer_for_credit(self):
        from erp_frontend.modals.customer_search_modal import CustomerSearchModal
        dialog = CustomerSearchModal(self)
        customer_id = dialog.get_input()
        if customer_id:
            self.customer_id = customer_id
            from erp_backend.utils.db import fetchone
            c = fetchone("SELECT nome_razao_social FROM customers WHERE id=?", (customer_id,))
            if c:
                self.lbl_customer.configure(text=c['nome_razao_social'].upper())
            ui_effects.show_toast(self, "Cliente vinculado com sucesso!", "success")

    def confirm(self):
        if self._processing_sale:
            return
        self._processing_sale = True
        try:
            self._confirm_sale()
        finally:
            self._processing_sale = False

    def _confirm_sale(self):
        final_total, desc_total, interest_added = self.calculate_final_total()
        payment_method = self.current_payment_method
        installments = 1

        if payment_method == "DINHEIRO":
            try:
                val = float(self.ent_recebido.get().replace(",", "."))
                if val < final_total:
                    ui_effects.show_toast(self, "Valor recebido menor que o total.", "warning")
                    return
            except ValueError:
                ui_effects.show_toast(self, "Valor recebido inválido.", "warning")
                return

        elif payment_method == 'CREDIÁRIO':
            try:
                installments = int(self.ent_installments.get())
                if installments <= 0: raise ValueError()
            except ValueError:
                ui_effects.show_toast(self, "Número de parcelas inválido.", "warning")
                return
            if not self.customer_id:
                ui_effects.show_toast(self, "É obrigatório vincular um cliente para crediário.", "error")
                return
                
        elif payment_method == "CARTÃO DE CRÉDITO":
            installments = self.credit_installments_count
            
        ratio = 1.0
        if interest_added > 0:
            ui_effects.show_toast(self, f"Acréscimo de R$ {interest_added:.2f} aplicado nos itens.", "info")
            if self.total > 0:
                ratio = (self.total + interest_added) / self.total

        receipt_cart = [
            {**i, 'preco_unitario': i['preco_unitario'] * ratio}
            for i in self.cart
        ]
        items = [
            {
                'product_id': i['product'].id,
                'quantidade': i['quantidade'],
                'preco_unitario': i['preco_unitario'] * ratio,
                'desconto_item': i.get('desconto_item', 0.0),
            }
            for i in self.cart
        ]
        try:
            sale_id = process_sale_transaction(customer_id=self.customer_id, items=items, forma_pagamento=payment_method, desconto_total=desc_total, installments=installments)
            
            if self.chk_imprimir.get():
                printer_name = get_default_printer()
                # pass true final_total and effective discount for the receipt
                text_receipt = generate_receipt_text(sale_id, receipt_cart, final_total, payment_method, desc_total)

                if printer_name == "PDF (Salvar arquivo)":
                    import os
                    desktop = os.path.join(os.path.join(os.environ['USERPROFILE']), 'Desktop')
                    filepath = os.path.join(desktop, f"cupom_venda_{sale_id}.pdf")
                    save_receipt_pdf(text_receipt, filepath)
                    ui_effects.show_toast(self.master, f"Salvo em PDF na Área de Trabalho.", "success")
                else:
                    try:
                        import os
                        import tempfile
                        from erp_backend.services.printer_service import save_receipt_txt, print_raw_text
                        temp_dir = tempfile.gettempdir()
                        filepath = os.path.join(temp_dir, f"cupom_venda_{sale_id}.txt")
                        save_receipt_txt(text_receipt, filepath)
                        
                        sucesso = print_raw_text(printer_name, text_receipt)
                        if sucesso:
                            ui_effects.show_toast(self.master, "Cupom impresso via porta Serial/RAW!", "success")
                        else:
                            ui_effects.show_toast(self.master, "Enviando para a impressora padrão do Windows...", "success")
                            try: 
                                os.startfile(filepath, "print")
                            except Exception:
                                os.startfile(filepath)
                    except Exception as e:
                        ui_effects.show_toast(self, f"Erro de impressão: {e}", "error")

            if self.on_success: self.on_success()
            self._close()
        except Exception as e:
            ui_effects.show_toast(self, f"Erro ao finalizar: {e}", "error")
class PDVView(ctk.CTkFrame):
    def __init__(self, master, app_window, **kwargs):
        super().__init__(master, fg_color=theme.BG, **kwargs)
        self.app_window = app_window
        self.cart = []
        self.setup_ui()
        self.bind_shortcuts()

    def setup_ui(self):
        left_panel = ctk.CTkFrame(self, fg_color="transparent")
        left_panel.pack(side="left", fill="both", expand=True, padx=20, pady=20)
        
        scanner_header = ctk.CTkFrame(left_panel, fg_color="transparent")
        scanner_header.pack(fill="x", pady=(0, 5))
        ctk.CTkLabel(scanner_header, text="SCANNER ║", font=theme.font_bold(14), text_color=theme.PRIMARY).pack(side="left")
        ctk.CTkLabel(scanner_header, text="Aponte o leitor de código de barras ou digite o SKU e pressione ENTER", font=theme.font_body(12), text_color=theme.TEXT_MUTED).pack(side="left", padx=5)

        self.scanner = InputBarScanner(left_panel, on_submit=self.add_product_from_scanner)
        self.scanner.pack(fill="x", pady=(0, 10))

        # Cart list instead of Treeview
        self.cart_scroll = ctk.CTkScrollableFrame(left_panel, fg_color="transparent")
        self.cart_scroll.pack(fill="both", expand=True)
        
        # Right panel
        right_panel = ctk.CTkFrame(self, width=400, **theme.card_frame_kwargs())
        right_panel.pack(side="right", fill="y", padx=(0, 20), pady=20)
        right_panel.pack_propagate(False)

        actions_frame = ctk.CTkFrame(right_panel, fg_color="transparent")
        actions_frame.pack(side="top", fill="x", padx=20, pady=20)

        # Botões de Ação Movidos para cima
        btn_finalize = ctk.CTkButton(actions_frame, text="FINALIZAR VENDA", command=self.finalize_sale, height=60, **theme.btn_success(font=theme.font_bold(18)))
        btn_finalize.pack(fill="x", pady=(0, 2))
        ctk.CTkLabel(actions_frame, text="Atalho: [F2]", font=theme.font_body(11), text_color=theme.TEXT_MUTED).pack(pady=(0, 15))

        btn_discount = ctk.CTkButton(actions_frame, text="DESCONTO NO ITEM", command=self.apply_item_discount, height=45, **theme.btn_secondary(font=theme.font_bold(14)))
        btn_discount.pack(fill="x", pady=(0, 2))
        ctk.CTkLabel(actions_frame, text="Atalho: [F3]", font=theme.font_body(11), text_color=theme.TEXT_MUTED).pack(pady=(0, 15))

        btn_clear = ctk.CTkButton(actions_frame, text="LIMPAR VENDA", command=self.clear_sale, height=45, **theme.btn_danger(font=theme.font_bold(14)))
        btn_clear.pack(fill="x", pady=(0, 2))
        ctk.CTkLabel(actions_frame, text="Atalho: [ESC]", font=theme.font_body(11), text_color=theme.TEXT_MUTED).pack(pady=(0, 15))

        # Painel do Total em destaque na parte inferior
        total_frame = ctk.CTkFrame(right_panel, fg_color="#0a0a0a", corner_radius=12, border_width=1, border_color=theme.SECONDARY)
        total_frame.pack(side="bottom", fill="x", padx=20, pady=20)

        ctk.CTkLabel(total_frame, text="TOTAL DA VENDA", font=theme.font_bold(14), text_color=theme.TEXT_MUTED).pack(pady=(20, 0))
        self.total_lbl = ctk.CTkLabel(total_frame, text="R$ 0,00", font=("Poppins", 48, "bold"), text_color=theme.SUCCESS, justify="center")
        self.total_lbl.pack(expand=True, pady=(0, 20))

    def bind_shortcuts(self):
        self.app_window.bind("<F2>", self.finalize_sale)
        self.app_window.bind("<F3>", self.apply_item_discount)
        self.app_window.bind("<Escape>", self.clear_sale)
        self.app_window.bind("<Delete>", self.remove_selected_item)
        self.app_window.bind("<Up>", self.move_selection_up)
        self.app_window.bind("<Down>", self.move_selection_down)

    def unbind_shortcuts(self):
        self.app_window.unbind("<F2>")
        self.app_window.unbind("<F3>")
        self.app_window.unbind("<Escape>")
        self.app_window.unbind("<Delete>")
        self.app_window.unbind("<Up>")
        self.app_window.unbind("<Down>")

    def destroy(self):
        self.unbind_shortcuts()
        self.scanner.keep_focus_active = False
        super().destroy()

    def add_product_from_scanner(self, code):
        import traceback
        try:
            qtd = 1.0
            if "*" in code:
                parts = code.split("*", 1)
                try:
                    qtd = float(parts[0].replace(",", "."))
                    code = parts[1]
                except ValueError:
                    pass
            prod = search_by_barcode(code)
            if not prod:
                prod = get_by_sku(code)
            if prod:
                self.add_to_cart(prod, qtd)
            else:
                messagebox.showwarning("Não Encontrado", f"Produto '{code}' não localizado.")
                if hasattr(self.scanner, 'entry'):
                    self.scanner.entry.focus_set()
        except Exception:
            erro = traceback.format_exc()
            with open("erro_pdv.txt", "w", encoding="utf-8") as f:
                f.write(erro)
            messagebox.showerror("ERRO DEBUG", f"Erro salvo em erro_pdv.txt\n\n{erro}")

    def add_to_cart(self, prod, qtd):
        target_idx = None
        for idx, item in enumerate(self.cart):
            if item['product'].id == prod.id:
                item['quantidade'] += qtd
                target_idx = idx
                break

        if target_idx is None:
            self.cart.append({'product': prod, 'quantidade': qtd, 'preco_unitario': prod.preco_venda, 'desconto_item': 0.0})
            target_idx = len(self.cart) - 1

        self.refresh_table(highlight_idx=target_idx)

    def apply_item_discount(self, event=None):
        if not hasattr(self, 'selected_idx'): return
        idx = self.selected_idx
        if 0 <= idx < len(self.cart):
            item = self.cart[idx]
            item_total = item['quantidade'] * item['preco_unitario']

            self.scanner.keep_focus_active = False
            dialog = DiscountModal(self, item_total_price=item_total, current_discount=item.get('desconto_item', 0.0))
            discount_value = dialog.get_input()
            self.scanner.keep_focus_active = True
            self.scanner._focus_entry()

            if discount_value is not None:
                if discount_value > item_total:
                    messagebox.showwarning("Desconto Inválido", "O desconto não pode ser maior que o valor total do item.")
                    discount_value = item_total
                self.cart[idx]['desconto_item'] = max(0.0, discount_value)
                self.refresh_table(highlight_idx=idx)

    def refresh_table(self, highlight_idx=None):
        for widget in self.cart_scroll.winfo_children():
            widget.destroy()
            
        total = 0.0
        self._cart_cards = []
        for idx, item in enumerate(self.cart):
            subtotal = (item['quantidade'] * item['preco_unitario']) - item.get('desconto_item', 0.0)
            total += subtotal
            
            is_highlighted = (idx == highlight_idx)
            bg_color = theme.PRIMARY if is_highlighted else theme.CARD_ALT
            text_color = theme.PRIMARY_FOREGROUND if is_highlighted else theme.TEXT
            
            card = ctk.CTkFrame(self.cart_scroll, fg_color=bg_color, corner_radius=8)
            card.pack(fill="x", pady=4, padx=5)
            self._cart_cards.append(card)
            
            # Left info
            info = ctk.CTkFrame(card, fg_color="transparent")
            info.pack(side="left", fill="both", expand=True, padx=10, pady=10)
            
            ctk.CTkLabel(info, text=item['product'].nome, font=theme.font_bold(16), text_color=text_color, anchor="w").pack(fill="x")
            
            det_text = f"Qtd: {item['quantidade']:.3f}".rstrip('0').rstrip('.') + f"  x  Unit: R$ {item['preco_unitario']:.2f}"
            if item.get('desconto_item', 0.0) > 0:
                det_text += f"  |  Desc: R$ {item['desconto_item']:.2f}"
            ctk.CTkLabel(info, text=det_text, font=theme.font_body(14), text_color=text_color if is_highlighted else theme.TEXT_MUTED, anchor="w").pack(fill="x", pady=(2,0))
            
            # Right total
            ctk.CTkLabel(card, text=f"R$ {subtotal:.2f}", font=("Poppins", 18, "bold"), text_color=text_color).pack(side="right", padx=15)
            
            # Bindings for selection
            for w in [card, info] + info.winfo_children() + [child for child in card.winfo_children()]:
                w.bind("<Button-1>", lambda e, i=idx: self.select_item(i))
                
        # Update Total
        current_text = self.total_lbl.cget("text")
        new_text = f"R$ {total:.2f}"
        if current_text != new_text:
            self.total_lbl.configure(text=new_text, text_color="#ffffff")
            self.after(300, lambda: self.total_lbl.configure(text_color=theme.SUCCESS))
        else:
            self.total_lbl.configure(text=new_text)
            
        if highlight_idx is not None:
            self.after(1500, lambda: self.remove_highlight(highlight_idx))
            
    def select_item(self, idx):
        self.selected_idx = idx
        for i, card in enumerate(self._cart_cards):
            if i == idx:
                card.configure(border_width=2, border_color=theme.PRIMARY)
            else:
                card.configure(border_width=0)
    def remove_highlight(self, idx):
        if hasattr(self, '_cart_cards') and 0 <= idx < len(self._cart_cards):
            card = self._cart_cards[idx]
            if card.winfo_exists():
                card.configure(fg_color=theme.CARD_ALT)
                for child in card.winfo_children():
                    if child.winfo_class() == "CTkFrame":
                        for c in child.winfo_children():
                            if hasattr(c, "configure"): c.configure(text_color=theme.TEXT)
                    elif hasattr(child, "configure"):
                        child.configure(text_color=theme.TEXT)

    def remove_selected_item(self, event=None):
        if self.focus_get() == self.scanner.entry:
            return
        if not hasattr(self, 'selected_idx'): return
        idx = self.selected_idx
        if 0 <= idx < len(self.cart):
            del self.cart[idx]
            self.selected_idx = -1
            self.refresh_table()

    def move_selection_up(self, event=None):
        self._move_selection(-1)

    def move_selection_down(self, event=None):
        self._move_selection(1)

    def _move_selection(self, delta):
        if not self.cart: return
        if not hasattr(self, 'selected_idx') or self.selected_idx < 0:
            idx = 0 if delta > 0 else len(self.cart) - 1
        else:
            idx = self.selected_idx + delta
            idx = max(0, min(idx, len(self.cart) - 1))
        self.select_item(idx)

    def finalize_sale(self, event=None):
        if not self.cart: return
        if getattr(self, "modal_open", False): return

        self.modal_open = True
        self.scanner.keep_focus_active = False  # Pausa a busca de foco

        def on_success():
            self.clear_sale(force=True)

        total = sum((i['quantidade'] * i['preco_unitario']) - i.get('desconto_item', 0.0) for i in self.cart)
        modal = PaymentModal(self.winfo_toplevel(), self.cart, total, on_success)

        original_destroy = modal.destroy
        def custom_destroy():
            self.modal_open = False
            self.scanner.keep_focus_active = True  # Retoma a busca de foco
            self.scanner._focus_entry()
            original_destroy()
        modal.destroy = custom_destroy
            
    def clear_sale(self, event=None, force=False):
        if not force and self.cart:
            if not messagebox.askyesno("Limpar Venda", "Tem certeza que deseja limpar a venda atual?"):
                return
        self.cart = []
        self.refresh_table()
