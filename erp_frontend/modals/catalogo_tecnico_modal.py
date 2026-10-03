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
            # We call the existing add_product_to_os logic
            # We need to find the product in DB to add to the OS cart
            from erp_backend.services.stock_service import get_by_sku
            from erp_backend.utils.db import fetchone
            
            # Fetch the product from DB
            row = fetchone("SELECT id, sku, codigo_barras FROM products WHERE id = ?", (produto_id,))
            if row:
                prod = get_by_sku(row['sku'] or row['codigo_barras'] or str(row['id'])) # It searches by ID or SKU in the OS add_item
                if not prod:
                    # Fallback to search_by_barcode if get_by_sku fails
                    from erp_backend.services.stock_service import search_by_barcode
                    prod = search_by_barcode(row['codigo_barras'])
                
                # if not prod, wait, OSModal add_item takes the string typed in the entry. Let's just pass the SKU or ID to OSModal
                # OS Modal has add_item_from_code(code, qtd) maybe?
                # Let's look at OSModal.
                
                # Let's just close and tell the OS modal to add this ID.
                self.os_modal.add_item_by_id(produto_id, 1.0)
                ui_effects.show_toast(self, "Item adicionado à OS com sucesso!", "success")
        except Exception as e:
            ui_effects.show_toast(self, f"Erro ao adicionar: {e}", "error")
