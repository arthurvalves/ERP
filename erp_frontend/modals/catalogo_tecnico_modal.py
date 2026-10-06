import customtkinter as ctk
from erp_frontend import theme
from erp_frontend.components import ui_effects
from erp_frontend.catalogo_tecnico_view import CatalogoTecnicoView

class CatalogoTecnicoModal(ctk.CTkToplevel):
    def __init__(self, master, app_window, os_modal=None):
        super().__init__(master)
        self.configure(fg_color=theme.BG)
        self.withdraw()

        self.title("Catálogo Técnico")
        self.transient(master)
        self.grab_set()

        self.app_window = app_window
        self.os_modal = os_modal

        self._setup_ui()
        
        self.bind("<Escape>", lambda e: self.close())
        self.after(10, self._show_window)

    def _show_window(self):
        ui_effects.center_window(self, *theme.get_responsive_modal_size(self, "XL"))
        ui_effects.fade_in(self)

    def close(self):
        ui_effects.fade_out_and_destroy(self)

    def _setup_ui(self):
        # We inject the CatalogoTecnicoView directly into this modal
        # and provide the on_add_to_os callback
        
        self.catalog_view = CatalogoTecnicoView(
            self, 
            self.app_window, 
            on_add_to_os=self._add_product_to_os
        )
        self.catalog_view.pack(fill="both", expand=True)

    def _add_product_to_os(self, produto_id):
        if not self.os_modal:
            ui_effects.show_toast(self, "Nenhuma OS aberta para receber o produto.", "error")
            return
            
        try:
            self.os_modal.add_item_by_id(produto_id, 1.0)
            ui_effects.show_toast(self, "Item adicionado à OS com sucesso!", "success")
        except Exception as e:
            ui_effects.show_toast(self, f"Erro ao adicionar: {e}", "error")
