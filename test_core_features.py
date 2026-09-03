import os
import sys

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from erp_backend.database.init_db import init_db
from erp_backend.database.migrations_autocenter import run_autocenter_migrations
from erp_backend.utils.db import execute, fetchone, fetchall
from erp_backend.services.customer_service import create_or_update_customer
from erp_backend.services.product_service import create_product
from erp_backend.services.stock_service import record_movement
from erp_backend.services.sales_service import process_sale_transaction
from erp_backend.services.vehicle_service import create_or_update_vehicle
from erp_backend.core.nfe_processor import process_nfe_xml

def test_all():
    init_db()
    run_autocenter_migrations()
    
    print("1. Testing Customer Creation...")
    cust_id = create_or_update_customer({
        'nome_razao_social': 'Teste Cliente',
        'cpf_cnpj': '11122233344',
        'telefone': '99999999',
        'tipo': 'PF',
    })
    print(f"   Customer created/updated with ID: {cust_id}")
    
    print("2. Testing Vehicle Creation...")
    veh_id = create_or_update_vehicle({
        'placa': 'TST1234',
        'modelo': 'Fusca',
        'marca': 'VW',
        'ano': 1980,
        'customer_id': cust_id,
    })
    print(f"   Vehicle created/updated with ID: {veh_id}")
    
    print("3. Testing Product Creation and Stock...")
    prod_id = create_product(
        nome='Oleo de Motor 5W30',
        sku='TEST-SKU-1',
        preco_venda=50.0,
        preco_custo=30.0,
        estoque_minimo=2,
    )
    record_movement(prod_id, 10, "ENTRADA", "Estoque inicial de teste")
    stock = fetchone("SELECT estoque_atual FROM products WHERE id = ?", (prod_id,))
    print(f"   Product ID: {prod_id}, Stock: {stock['estoque_atual']}")
    
    print("4. Testing PDV Sale...")
    items = [{'product_id': prod_id, 'quantidade': 2, 'preco_unitario': 50.0, 'desconto_item': 0.0}]
    sale_id = process_sale_transaction(customer_id=cust_id, items=items, forma_pagamento="DINHEIRO")
    stock_after = fetchone("SELECT estoque_atual FROM products WHERE id = ?", (prod_id,))
    print(f"   Sale ID: {sale_id}, Stock after sale: {stock_after['estoque_atual']}")
    
    print("5. Testing Receivables...")
    receivables = fetchall("SELECT * FROM accounts_receivable WHERE cliente_id = ?", (cust_id,))
    print(f"   Receivables found: {len(receivables)}")

    print("6. Testing Categories...")
    from erp_backend.services.category_service import get_all_categories
    categories = get_all_categories()
    print(f"   Categories found: {len(categories)}")

if __name__ == "__main__":
    try:
        test_all()
        print("\n[OK] All backend features executed successfully!")
    except Exception as e:
        import traceback
        traceback.print_exc()
        print(f"\n[FAIL] Test failed: {e}")
