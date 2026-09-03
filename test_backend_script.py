import os
import sys

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from erp_backend.database.init_db import init_db
from erp_backend.database.migrations_autocenter import run_autocenter_migrations
from erp_backend.utils.db import fetchall, fetchone

def test_database():
    try:
        init_db()
        run_autocenter_migrations()
        tables = fetchall("SELECT name FROM sqlite_master WHERE type='table';")
        print("Tables:", [t['name'] for t in tables])
        return True
    except Exception as e:
        print(f"Database error: {e}")
        return False

def test_services():
    try:
        from erp_backend.services.product_service import create_product, get_by_sku
        from erp_backend.services.customer_service import create_or_update_customer, search_customers
        from erp_backend.services.category_service import get_all_categories
        
        products = fetchall("SELECT * FROM products")
        customers = fetchall("SELECT * FROM customers")
        categories = get_all_categories()
        print(f"Products: {len(products)}, Customers: {len(customers)}, Categories: {len(categories)}")
        return True
    except Exception as e:
        print(f"Services error: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    db_ok = test_database()
    srv_ok = test_services()
    if db_ok and srv_ok:
        print("\n[OK] Backend basic tests passed.")
    else:
        print("\n[FAIL] Some tests failed.")
