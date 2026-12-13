import customtkinter as ctk
from tkinter import messagebox
from erp_backend.services.printer_service import get_default_printer, set_default_printer, get_available_printers, generate_receipt_text, save_receipt_pdf
from erp_frontend import theme

class PrinterView(ctk.CTkFrame):
    def __init__(self, master, app_window, **kwargs):
        super().__init__(master, fg_color=theme.BG, **kwargs)
        self.app_window = app_window
        self.setup_ui()
        
    def setup_ui(self):
        from erp_frontend.components import ui
        
        self.header = ui.PageHeader(self, title="Impressora", subtitle="Configuração de Impressora Térmica (80mm)")
        self.header.pack(fill="x", padx=theme.SP_6, pady=(theme.SP_5, theme.SP_4))

        self.card = ui.Card(self)
        self.card.pack(fill="both", expand=True, padx=theme.SP_6, pady=(0, theme.SP_6))

        ctk.CTkLabel(self.card, text="Selecione a Impressora Padrão do PDV:", font=theme.font_heading(16), text_color=theme.TEXT).pack(anchor="w", padx=theme.SP_5, pady=(theme.SP_5, theme.SP_3))

        printers = get_available_printers()
        current_printer = get_default_printer()
        if current_printer not in printers:
            printers.append(current_printer)

        self.printer_var = ctk.StringVar(value=current_printer)
        self.dropdown = ctk.CTkOptionMenu(
            self.card,
            values=printers,
            variable=self.printer_var,
            font=theme.font_body(14),
            height=40,
            width=400,
            corner_radius=theme.RADIUS,
            fg_color=theme.INPUT_BG,
            button_color=theme.SECONDARY,
            button_hover_color=theme.PRIMARY,
        )
        self.dropdown.pack(anchor="w", padx=theme.SP_5, pady=theme.SP_2)

        f_btns = ctk.CTkFrame(self.card, fg_color="transparent")
        f_btns.pack(anchor="w", padx=theme.SP_5, pady=theme.SP_6)

        btn_save = ctk.CTkButton(f_btns, text="Definir Padrão", height=40, command=self.save_printer, **theme.btn_success())
        btn_save.pack(side="left", padx=(0, theme.SP_3))

        btn_test = ctk.CTkButton(f_btns, text="Testar Impressão", height=40, command=self.test_print, **theme.btn_primary())
        btn_test.pack(side="left")

    def save_printer(self):
        selected = self.printer_var.get()
        set_default_printer(selected)
        messagebox.showinfo("Sucesso", f"Impressora '{selected}' definida como padrão para o PDV.")

    def test_print(self):
        from tkinter import filedialog
        import os

        class MockProd: nome = "PRODUTO TESTE DE IMPRESSAO"; sku = "TESTE"
        cart = [{'product': MockProd(), 'quantidade': 1, 'preco_unitario': 100.0}]

        text = generate_receipt_text(9999, cart, 100.0, "TESTE MISTO")

        path = filedialog.asksaveasfilename(defaultextension=".pdf", filetypes=[("PDF", "*.pdf")], initialfile="cupom_teste.pdf")
        if path:
            save_receipt_pdf(text, path)
            try: os.startfile(path)
            except: pass
