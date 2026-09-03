import os
import sys

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from erp_backend.database.init_db import init_db
from erp_backend.utils.db import get_connection
from erp_backend.models.product import Product
from erp_backend.services.product_service import create_product
from erp_backend.services.stock_service import record_movement
import customtkinter as ctk
from erp_frontend.main_window import MainWindow
from erp_frontend.pdv_view import PDVView

def test_pdv_barcode_and_buttons():
    # 1. Setup Data
    init_db()
    test_barcode = "7891234567890"
    prod = Product(id=None, sku="TEST-PDV-1", nome="Produto Teste PDV", codigo_barras=test_barcode, preco_venda=100.0)
    prod_id = create_product(prod)
    record_movement(prod_id, "ENTRADA", 10, 50.0, "Estoque PDV")

    # 2. Setup UI Headless
    app = MainWindow()
    
    # Bypass the zoomed state issue and hide window
    app.geometry("800x600")
    app.withdraw()

    # 3. Navigate to PDV
    app.show_view(PDVView)
    app.update() # Process events
    pdv = app.current_view

    print("Test 1: Check if PDV View loaded")
    if isinstance(pdv, PDVView):
        print("PASS: PDV View loaded successfully.")
    else:
        print("FAIL: PDV View not loaded.")
        return

    # 4. Simulate Barcode Scan
    print(f"Test 2: Simulating Barcode Scan for {test_barcode}")
    pdv.scanner.entry.insert(0, test_barcode)
    pdv.scanner._handle_submit() # Simulate hitting Enter on scanner
    app.update()

    # 5. Check Cart
    print("Test 3: Checking if product was added to Cart")
    if len(pdv.cart) == 1 and pdv.cart[0]['product'].codigo_barras == test_barcode:
        print("PASS: Product successfully added to cart via Barcode Scanner!")
        print(f"Cart Item: {pdv.cart[0]['product'].nome} | Qty: {pdv.cart[0]['quantidade']}")
    else:
        print("FAIL: Product not in cart.")
        return

    # 6. Check Table UI Update
    print("Test 4: Checking if product appeared in the UI Table")
    items_in_table = pdv.table.get_children()
    if len(items_in_table) == 1:
        print("PASS: Product visible in the PDV Table UI.")
    else:
        print("FAIL: Table UI not updated.")
    
    # 7. Check buttons exist
    print("Test 5: Checking if Finalize button exists")
    buttons_found = False
    for child in pdv.winfo_children():
        if isinstance(child, ctk.CTkFrame): # right panel
            for sub in child.winfo_children():
                if isinstance(sub, ctk.CTkFrame): # actions frame
                    for btn in sub.winfo_children():
                        if isinstance(btn, ctk.CTkButton) and "FINALIZAR VENDA" in btn.cget("text"):
                            buttons_found = True
                            print("PASS: Finalize Sale button found and connected.")
    
    if not buttons_found:
        print("FAIL: Buttons not found.")

if __name__ == "__main__":
    try:
        test_pdv_barcode_and_buttons()
    except Exception as e:
        print("Exception during test:", e)
        import traceback
        traceback.print_exc()

