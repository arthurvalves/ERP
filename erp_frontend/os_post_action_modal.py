import customtkinter as ctk
from tkinter import filedialog
import os
from erp_backend.services.pdf_service import generate_os_pdf
from erp_backend.services.os_service import enrich_os_data
from erp_backend.services.whatsapp_service import normalize_phone, send_os_whatsapp
from erp_backend.services.printer_service import get_default_printer, generate_os_receipt_text, save_receipt_pdf
from erp_frontend import theme
from erp_frontend.components import ui_effects

class OSPostActionModal(ctk.CTkToplevel):
    def __init__(self, master, os_data, items):
        super().__init__(master)
        self.withdraw()
        self.title("⚙️ Ações da Ordem de Serviço")
        self.configure(fg_color=theme.BG)
        self.transient(master)
        self.grab_set()

        self.os_data = os_data
        self.items = items

        self.setup_ui()
        self.after(10, self._show_window)
        
    def _show_window(self):
        ui_effects.center_window(self, *theme.MODAL_SIZE_SM)
        ui_effects.fade_in(self)

    def _close(self):
        ui_effects.fade_out_and_destroy(self)

    def setup_ui(self):
        from erp_frontend.components import ui

        card = ui.Card(self)
        card.pack(fill="both", expand=True, padx=theme.SP_5, pady=theme.SP_5)

        lbl = ctk.CTkLabel(card, text="✅ OS Salva com Sucesso!", font=theme.font_heading(20), text_color=theme.SUCCESS)
        lbl.pack(pady=(theme.SP_5, theme.SP_2))

        ctk.CTkLabel(card, text="Escolha uma ação para este documento:", font=theme.font_body(14), text_color=theme.TEXT_MUTED).pack(pady=(0, theme.SP_5))

        btn_pdf = ctk.CTkButton(card, text="📄 Gerar PDF (A4)", height=44, command=self.generate_pdf, **theme.btn_primary())
        btn_pdf.pack(fill="x", padx=theme.SP_6, pady=theme.SP_1)

        btn_wpp = ctk.CTkButton(card, text="📲 Enviar via WhatsApp", height=44, command=self.send_whatsapp, **theme.btn_success())
        btn_wpp.pack(fill="x", padx=theme.SP_6, pady=theme.SP_1)

        btn_print = ctk.CTkButton(
            card,
            text="🖨️ Imprimir OS (80mm)",
            height=44,
            command=self.print_80mm,
            **theme.btn_secondary(fg_color=theme.INFO, hover_color=theme.BADGE_INFO_BG, text_color=theme.TEXT),
        )
        btn_print.pack(fill="x", padx=theme.SP_6, pady=theme.SP_1)

        btn_close = ctk.CTkButton(card, text="❌ Fechar", height=44, command=self._close, **theme.btn_danger())
        btn_close.pack(fill="x", padx=theme.SP_6, pady=(theme.SP_5, theme.SP_4))

    def generate_pdf(self):
        filepath = filedialog.asksaveasfilename(defaultextension=".pdf", filetypes=[("PDF", "*.pdf")], initialfile=f"OS_{self.os_data.get('id', 0):05d}.pdf")
        if filepath:
            generate_os_pdf(filepath, self.os_data, self.items)
            try: os.startfile(filepath)
            except Exception: pass

    def send_whatsapp(self):
        enriched = enrich_os_data(self.os_data, self.items)
        telefone = enriched.get("cliente_telefone") or ""
        cliente_nome = enriched.get("cliente_nome") or "cliente"

        if not normalize_phone(telefone):
            dialog = ctk.CTkInputDialog(
                text=f"Cliente '{cliente_nome}' sem telefone válido.\nDigite o WhatsApp (com DDD):",
                title="Enviar WhatsApp",
            )
            telefone = dialog.get_input()

        if telefone:
            try:
                pdf_path = send_os_whatsapp(
                    telefone,
                    self.os_data.get('id', 0),
                    os_data=enriched,
                    items=self.items,
                    copy_pdf=True,
                )
                if pdf_path:
                    ui_effects.show_toast(
                        self,
                        f"Enviando OS + PDF para {cliente_nome} no WhatsApp... aguarde 5s sem mudar de janela.",
                        "success",
                    )
                else:
                    ui_effects.show_toast(self, f"WhatsApp aberto para {cliente_nome}.", "success")
            except ValueError as e:
                ui_effects.show_toast(self, str(e), "warning")

    def print_80mm(self):
        printer_name = get_default_printer()
        text_receipt = generate_os_receipt_text(self.os_data.get('id', 0), self.os_data, self.items)

        desktop = os.path.join(os.path.join(os.environ['USERPROFILE']), 'Desktop')
        
        if printer_name == "PDF (Salvar arquivo)":
            filepath = os.path.join(desktop, f"Cupom_OS_{self.os_data.get('id', 0):05d}.pdf")
            save_receipt_pdf(text_receipt, filepath)
            ui_effects.show_toast(self, f"Cupom salvo como PDF em:\n{filepath}", "success")
            try: os.startfile(filepath)
            except Exception: pass
        else:
            from erp_backend.services.printer_service import save_receipt_txt, print_raw_text
            filepath = os.path.join(desktop, f"Cupom_OS_{self.os_data.get('id', 0):05d}.txt")
            save_receipt_txt(text_receipt, filepath)
            
            sucesso_impressao = print_raw_text(printer_name, text_receipt)
            
            if sucesso_impressao:
                ui_effects.show_toast(self, "Enviado diretamente para impressora térmica!", "success")
            else:
                ui_effects.show_toast(self, f"Cupom salvo como TXT. Abra para imprimir.", "success")
                try: os.startfile(filepath)
                except Exception: pass
