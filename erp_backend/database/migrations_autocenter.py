import logging
import sqlite3
from erp_backend.utils.db import get_connection

logger = logging.getLogger(__name__)


def add_column_if_missing(cur: sqlite3.Cursor, table: str, column: str, col_def: str) -> bool:
    """Adiciona coluna a uma tabela apenas se ainda não existir (via PRAGMA table_info)."""
    cur.execute(f"PRAGMA table_info({table})")
    existing_cols = {row[1] for row in cur.fetchall()}
    if column not in existing_cols:
        cur.execute(f"ALTER TABLE {table} ADD COLUMN {column} {col_def};")
        return True
    return False


def create_technical_catalog_tables(cur: sqlite3.Cursor) -> None:
    """Cria tabelas e índices do Catálogo Técnico (idempotente)."""
    cur.executescript("""
        CREATE TABLE IF NOT EXISTS veiculos_marcas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL UNIQUE
        );

        CREATE TABLE IF NOT EXISTS veiculos_modelos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            marca_id INTEGER NOT NULL REFERENCES veiculos_marcas(id),
            nome TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS veiculos_versoes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            modelo_id INTEGER NOT NULL REFERENCES veiculos_modelos(id),
            ano_inicio INTEGER NOT NULL,
            ano_fim INTEGER,
            motorizacao TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS categorias_especificacoes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL UNIQUE,
            icone TEXT DEFAULT ''
        );

        CREATE TABLE IF NOT EXISTS especificacoes_tecnicas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            veiculo_versao_id INTEGER NOT NULL REFERENCES veiculos_versoes(id),
            categoria_especificacao_id INTEGER NOT NULL REFERENCES categorias_especificacoes(id),
            descricao_tecnica TEXT,
            capacidade TEXT,
            referencia_mercado TEXT,
            torque_aperto TEXT,
            produto_interno_id INTEGER REFERENCES products(id)
        );

        CREATE INDEX IF NOT EXISTS idx_espec_versao ON especificacoes_tecnicas(veiculo_versao_id);
        CREATE INDEX IF NOT EXISTS idx_espec_categoria ON especificacoes_tecnicas(categoria_especificacao_id);
    """)


def run_autocenter_migrations(db_path: str = None, conn: sqlite3.Connection = None):
    """Aplica tabelas e colunas do módulo AutoCenter de forma idempotente."""
    owns_conn = conn is None
    if owns_conn:
        conn = get_connection(db_path)
    cur = conn.cursor()

    # 1. Novos campos na tabela de produtos
    colunas_produtos = [
        ("cfop_padrao", "TEXT DEFAULT ''"),
        ("preco_atacado", "REAL DEFAULT 0.0"),
        ("estoque_minimo", "REAL DEFAULT 0.0"),
        ("estoque_maximo", "REAL DEFAULT 0.0"),
        ("is_servico", "INTEGER DEFAULT 0"),
        ("dias_garantia", "INTEGER DEFAULT 0"),
        ("medida_pneu", "TEXT DEFAULT ''"),
        ("dot", "TEXT DEFAULT ''"),
    ]
    for col, tipo in colunas_produtos:
        add_column_if_missing(cur, "products", col, tipo)

    # Tabela de mapeamento NCM -> Categoria para auto-classificação
    cur.execute('''
        CREATE TABLE IF NOT EXISTS ncm_category_map (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ncm_prefix TEXT NOT NULL UNIQUE,
            categoria_id INTEGER NOT NULL,
            FOREIGN KEY(categoria_id) REFERENCES categories(id)
        );
    ''')

    # Catálogo de Serviços (mantido para compatibilidade com bancos existentes)
    cur.execute('''
        CREATE TABLE IF NOT EXISTS services (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            sku TEXT UNIQUE,
            description TEXT,
            standard_price REAL DEFAULT 0.0,
            category TEXT,
            standard_duration_minutes INTEGER,
            dias_garantia INTEGER DEFAULT 0
        )
    ''')
    add_column_if_missing(cur, "services", "dias_garantia", "INTEGER DEFAULT 0")

    # 2. Tabela de Veículos (essencial para Autocenter)
    cur.execute('''
        CREATE TABLE IF NOT EXISTS vehicles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id INTEGER NOT NULL,
            plate TEXT NOT NULL UNIQUE,
            brand TEXT,
            model TEXT,
            year INTEGER,
            color TEXT,
            vin TEXT,
            current_km INTEGER,
            FOREIGN KEY(customer_id) REFERENCES customers(id)
        )
    ''')
    add_column_if_missing(cur, "vehicles", "current_km", "INTEGER")
    add_column_if_missing(cur, "vehicles", "color", "TEXT")
    add_column_if_missing(cur, "vehicles", "vin", "TEXT")

    # 3. Tabela de Orçamentos (Pré-venda AutoCenter)
    cur.execute('''
        CREATE TABLE IF NOT EXISTS quotes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            vehicle_id INTEGER,
            customer_id INTEGER,
            total REAL DEFAULT 0.0,
            status TEXT DEFAULT 'pendente',
            data_criacao DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(customer_id) REFERENCES customers(id),
            FOREIGN KEY(vehicle_id) REFERENCES vehicles(id)
        )
    ''')

    cur.execute('''
        CREATE TABLE IF NOT EXISTS quote_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            quote_id INTEGER,
            product_id INTEGER,
            quantidade REAL,
            preco_unitario REAL,
            desconto_item REAL DEFAULT 0.0,
            FOREIGN KEY(quote_id) REFERENCES quotes(id)
        )
    ''')
    add_column_if_missing(cur, "quotes", "vehicle_id", "INTEGER REFERENCES vehicles(id)")

    # 4. Tabela de Ordens de Serviço (OS)
    cur.execute('''
        CREATE TABLE IF NOT EXISTS service_orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            vehicle_id INTEGER,
            customer_id INTEGER,
            veiculo TEXT,
            placa TEXT,
            descricao_problema TEXT,
            status TEXT DEFAULT 'aberta',
            total_pecas REAL DEFAULT 0.0,
            total_servicos REAL DEFAULT 0.0,
            total_geral REAL DEFAULT 0.0,
            data_abertura DATETIME DEFAULT CURRENT_TIMESTAMP,
            data_fechamento DATETIME,
            scheduled_start_time DATETIME,
            scheduled_end_time DATETIME,
            codigo_falha_obd2 TEXT DEFAULT '',
            km_entrada INTEGER
        )
    ''')

    cur.execute('''
        CREATE TABLE IF NOT EXISTS service_order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            service_order_id INTEGER,
            product_id INTEGER,
            tipo TEXT,
            quantidade REAL,
            preco_unitario REAL,
            desconto_item REAL DEFAULT 0.0,
            technician_id INTEGER,
            FOREIGN KEY(service_order_id) REFERENCES service_orders(id),
            FOREIGN KEY(technician_id) REFERENCES users(id)
        )
    ''')

    add_column_if_missing(cur, "service_orders", "vehicle_id", "INTEGER REFERENCES vehicles(id)")
    add_column_if_missing(cur, "service_orders", "scheduled_start_time", "DATETIME")
    add_column_if_missing(cur, "service_orders", "scheduled_end_time", "DATETIME")
    add_column_if_missing(cur, "service_orders", "codigo_falha_obd2", "TEXT DEFAULT ''")
    add_column_if_missing(cur, "service_orders", "km_entrada", "INTEGER")
    add_column_if_missing(cur, "service_order_items", "technician_id", "INTEGER REFERENCES users(id)")

    # 5. Tabela de Usuários e Permissões
    cur.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            profile TEXT NOT NULL CHECK(profile IN ('gerente', 'caixa', 'mecanico')),
            commission_rate REAL DEFAULT 0.4
        )
    ''')
    add_column_if_missing(cur, "users", "commission_rate", "REAL DEFAULT 0.4")

    # Insere um usuário 'admin' padrão se a tabela estiver vazia
    cur.execute("SELECT COUNT(id) FROM users")
    if cur.fetchone()[0] == 0:
        from erp_backend.services.auth_service import hash_password
        admin_pass_hash = hash_password('admin')
        cur.execute(
            "INSERT INTO users (username, password_hash, profile) VALUES (?, ?, ?)",
            ('admin', admin_pass_hash, 'gerente'),
        )

    # 6. Tabelas de Controle de Caixa (PDV)
    cur.execute('''
        CREATE TABLE IF NOT EXISTS cash_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            start_time DATETIME DEFAULT CURRENT_TIMESTAMP,
            end_time DATETIME,
            initial_balance REAL NOT NULL,
            final_balance_calculated REAL,
            final_balance_counted REAL,
            difference REAL,
            status TEXT NOT NULL CHECK(status IN ('open', 'closed')),
            FOREIGN KEY(user_id) REFERENCES users(id)
        )
    ''')

    cur.execute('''
        CREATE TABLE IF NOT EXISTS cash_movements (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            type TEXT NOT NULL CHECK(type IN ('abertura', 'suprimento', 'sangria', 'venda')),
            payment_method TEXT,
            amount REAL NOT NULL,
            notes TEXT,
            reference_id INTEGER,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(session_id) REFERENCES cash_sessions(id),
            FOREIGN KEY(user_id) REFERENCES users(id)
        )
    ''')

    add_column_if_missing(cur, "sales", "session_id", "INTEGER REFERENCES cash_sessions(id)")

    # 7. Tabela de Contas a Receber (Crediário/Fiado)
    cur.execute('''
        CREATE TABLE IF NOT EXISTS accounts_receivable (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sale_id INTEGER NOT NULL,
            customer_id INTEGER NOT NULL,
            installment_number INTEGER NOT NULL,
            total_installments INTEGER NOT NULL,
            amount REAL NOT NULL,
            due_date DATE NOT NULL,
            payment_date DATE,
            status TEXT NOT NULL CHECK(status IN ('pending', 'paid', 'overdue')),
            reminded INTEGER DEFAULT 0,
            FOREIGN KEY(sale_id) REFERENCES sales(id),
            FOREIGN KEY(customer_id) REFERENCES customers(id)
        )
    ''')
    add_column_if_missing(cur, "accounts_receivable", "reminded", "INTEGER DEFAULT 0")

    # Tabela de Contas a Pagar
    cur.execute('''
        CREATE TABLE IF NOT EXISTS accounts_payable (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            purchase_id INTEGER,
            supplier_id INTEGER,
            installment_number TEXT,
            amount REAL NOT NULL,
            due_date DATE NOT NULL,
            payment_date DATE,
            status TEXT DEFAULT 'pending' CHECK(status IN ('pending', 'paid', 'overdue')),
            FOREIGN KEY(purchase_id) REFERENCES purchases(id),
            FOREIGN KEY(supplier_id) REFERENCES suppliers(id)
        )
    ''')

    default_categories = [
        "Motor", "Alimentação", "Ignição", "Arrefecimento", "Lubrificação",
        "Admissão e Escape", "Transmissão", "Freios", "Suspensão", "Direção",
        "Rodas e Cubos", "Sistema Elétrico", "Iluminação", "Sensores e Eletrônica",
        "Climatização", "Carroceria", "Vidros", "Limpadores", "Interior",
        "Fechaduras e Segurança", "Borrachas e Vedação", "Fixação",
        "Fluidos e Produtos Químicos", "Acessórios"
    ]
    for nome in default_categories:
        cur.execute("SELECT id FROM categories WHERE nome = ?", (nome,))
        if not cur.fetchone():
            cur.execute("INSERT INTO categories (nome, margem_padrao) VALUES (?, 0)", (nome,))

    cur.execute('''
        CREATE TABLE IF NOT EXISTS vehicle_checklists (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            service_order_id INTEGER REFERENCES service_orders(id),
            combustivel TEXT DEFAULT '1/2',
            estepe INTEGER DEFAULT 0,
            macaco INTEGER DEFAULT 0,
            chave_roda INTEGER DEFAULT 0,
            triangulo INTEGER DEFAULT 0,
            radio INTEGER DEFAULT 0,
            avarias TEXT DEFAULT '',
            data_registro DATETIME DEFAULT CURRENT_TIMESTAMP
        );
    ''')

    cur.execute('''
        CREATE TABLE IF NOT EXISTS whatsapp_notifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            reference_type TEXT,
            reference_id INTEGER,
            sent_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );
    ''')

    # 8. Tabelas do Catálogo Técnico
    create_technical_catalog_tables(cur)

    if owns_conn:
        conn.commit()
        conn.close()
