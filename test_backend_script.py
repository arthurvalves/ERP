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
        from erp_backend.services.product_service import get_all_products
        from erp_backend.services.customer_service import get_all_customers
        from erp_backend.services.category_service import get_all_categories
        
        products = get_all_products()
        customers = get_all_customers()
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
        print("Backend basic tests passed.")
    else:
        print("Some tests failed.")
