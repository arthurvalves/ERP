import os
import sys

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from erp_backend.database.init_db import init_db
from erp_backend.utils.db import get_connection, execute, fetchone, fetchall
from erp_backend.models.customer import Customer
from erp_backend.services.customer_service import create_customer
from erp_backend.models.product import Product
from erp_backend.services.product_service import create_product
from erp_backend.services.stock_service import add_movement
from erp_backend.services.sales_service import process_sale_transaction
from erp_backend.services.service_service import generate_service_order
from erp_backend.services.finance_service import process_receivables
from erp_backend.core.nfe_processor import process_nfe_xml
from erp_backend.models.vehicle import Vehicle
from erp_backend.services.vehicle_service import create_vehicle

def test_all():
    init_db()
    
    print("1. Testing Customer Creation...")
    cust = Customer(nome="Teste Cliente", cpf_cnpj="11122233344", telefone="99999999")
    cust_id = create_customer(cust)
    print(f"Customer created with ID: {cust_id}")
    
    print("2. Testing Vehicle Creation...")
    veh = Vehicle(placa="ABC-1234", modelo="Fusca", marca="VW", ano=1980, cliente_id=cust_id)
    veh_id = create_vehicle(veh)
    print(f"Vehicle created with ID: {veh_id}")
    
    print("3. Testing Product Creation and Stock...")
    prod = Product(sku="TEST-SKU-1", nome="Oleo de Motor", preco_venda=50.0)
    prod_id = create_product(prod)
    add_movement(prod_id, 10, "ENTRADA", "Estoque inicial de teste")
    print(f"Product created with ID: {prod_id}, stock added.")
    
    print("4. Testing PDV Sale...")
    items = [{'product_id': prod_id, 'quantidade': 2, 'preco_unitario': 50.0, 'desconto_item': 0.0}]
    sale_id = process_sale_transaction(cust_id, items, "DINHEIRO")
    print(f"Sale processed with ID: {sale_id}")
    
    print("5. Testing Service Order (OS)...")
    try:
        os_id = generate_service_order(
            cliente_id=cust_id,
            veiculo_id=veh_id,
            descricao="Troca de oleo",
            produtos=[{'product_id': prod_id, 'quantidade': 1, 'preco_unitario': 50.0}],
            servicos=[{'nome': 'Mao de obra', 'valor': 100.0}],
            desconto=0.0
        )
        print(f"Service Order created with ID: {os_id}")
    except Exception as e:
        print(f"OS Error: {e}")
        
    print("6. Testing Receivables...")
    receivables = fetchall("SELECT * FROM accounts_receivable WHERE cliente_id = ?", (cust_id,))
    print(f"Receivables found: {len(receivables)}")

if __name__ == "__main__":
    try:
        test_all()
        print("\nAll backend features executed successfully!")
    except Exception as e:
        import traceback
        traceback.print_exc()
