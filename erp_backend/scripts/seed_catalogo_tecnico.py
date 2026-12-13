"""
Seed completo e idempotente do Catálogo Técnico.
Cria as tabelas, categorias e popula Chevrolet Onix 1.0 Turbo e Hyundai HB20 1.0 Kappa.
"""
import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'erp.db')


def _get_or_create_modelo(cur: sqlite3.Cursor, marca_id: int, nome: str) -> int:
    cur.execute(
        "SELECT id FROM veiculos_modelos WHERE marca_id = ? AND nome = ?",
        (marca_id, nome),
    )
    row = cur.fetchone()
    if row:
        return row[0]
    cur.execute(
        "INSERT INTO veiculos_modelos (marca_id, nome) VALUES (?, ?)",
        (marca_id, nome),
    )
    return cur.lastrowid


def _get_or_create_versao(
    cur: sqlite3.Cursor,
    modelo_id: int,
    ano_inicio: int,
    ano_fim,
    motorizacao: str,
) -> int:
    if ano_fim is None:
        cur.execute(
            """SELECT id FROM veiculos_versoes
               WHERE modelo_id = ? AND ano_inicio = ? AND ano_fim IS NULL AND motorizacao = ?""",
            (modelo_id, ano_inicio, motorizacao),
        )
    else:
        cur.execute(
            """SELECT id FROM veiculos_versoes
               WHERE modelo_id = ? AND ano_inicio = ? AND ano_fim = ? AND motorizacao = ?""",
            (modelo_id, ano_inicio, ano_fim, motorizacao),
        )
    row = cur.fetchone()
    if row:
        return row[0]
    cur.execute(
        "INSERT INTO veiculos_versoes (modelo_id, ano_inicio, ano_fim, motorizacao) VALUES (?, ?, ?, ?)",
        (modelo_id, ano_inicio, ano_fim, motorizacao),
    )
    return cur.lastrowid


def _insert_spec_if_missing(cur: sqlite3.Cursor, spec: tuple) -> None:
    versao_id, cat_espec_id = spec[0], spec[1]
    cur.execute(
        """SELECT id FROM especificacoes_tecnicas
           WHERE veiculo_versao_id = ? AND categoria_especificacao_id = ?""",
        (versao_id, cat_espec_id),
    )
    if cur.fetchone():
        return
    cur.execute(
        """INSERT INTO especificacoes_tecnicas
           (veiculo_versao_id, categoria_especificacao_id, descricao_tecnica, capacidade, referencia_mercado, torque_aperto)
           VALUES (?, ?, ?, ?, ?, ?)""",
        spec,
    )


def run(db_path: str = None):
    conn = sqlite3.connect(db_path or DB_PATH)
    cur = conn.cursor()

    # ── CRIAR TABELAS ───────────────────────────────────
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

    # ── CATEGORIAS ──────────────────────────────────────
    categorias = [
        ("Óleo do Motor", "🛢️"),
        ("Filtro de Óleo", "🔧"),
        ("Filtro de Ar", "💨"),
        ("Filtro de Combustível", "⛽"),
        ("Velas de Ignição", "🔥"),
        ("Sistema de Arrefecimento", "❄️"),
        ("Correia Dentada", "⚙️"),
    ]
    for nome, icone in categorias:
        cur.execute(
            "INSERT OR IGNORE INTO categorias_especificacoes (nome, icone) VALUES (?, ?)",
            (nome, icone),
        )

    def cat_id(nome):
        cur.execute("SELECT id FROM categorias_especificacoes WHERE nome = ?", (nome,))
        return cur.fetchone()[0]

    # ══════════════════════════════════════════════════════
    # VEÍCULO 1: Chevrolet Onix 1.0 Turbo
    # ══════════════════════════════════════════════════════
    cur.execute("INSERT OR IGNORE INTO veiculos_marcas (nome) VALUES (?)", ("Chevrolet",))
    cur.execute("SELECT id FROM veiculos_marcas WHERE nome = 'Chevrolet'")
    marca_chevrolet = cur.fetchone()[0]

    modelo_onix = _get_or_create_modelo(cur, marca_chevrolet, "Onix")
    versao_onix = _get_or_create_versao(cur, modelo_onix, 2020, None, "1.0 12V Turbo Flex")

    especificacoes_onix = [
        (versao_onix, cat_id("Óleo do Motor"), "SAE 5W30 API SN PLUS / Dexos1 Gen2", "4.0L com filtro / 3.6L sem filtro", "GM Dexos1 Gen2", "30 Nm (bujão)"),
        (versao_onix, cat_id("Filtro de Óleo"), "Rosqueável", None, "Tecfil PSL150 / Wega WO-130", "15 Nm"),
        (versao_onix, cat_id("Filtro de Ar"), "Elemento plano", None, "Tecfil ARL6079 / Wega FAP3079", None),
        (versao_onix, cat_id("Filtro de Combustível"), "Tipo refil (bomba interna)", None, "Tecfil GI01/7 / Bosch F000TE1409", None),
        (versao_onix, cat_id("Velas de Ignição"), "NGK SILZKR7D11S (Iridium)", "Gap: 1.1mm", "NGK SILZKR7D11S / Bosch FR6HII332S", "18 Nm"),
        (versao_onix, cat_id("Sistema de Arrefecimento"), "Fluido Orgânico Laranja (OAT)", "5.6L", "GM ACDelco DEX-COOL", None),
        (versao_onix, cat_id("Correia Dentada"), "Motor possui corrente de distribuição (livre de manutenção)", None, "N/A — Corrente", None),
    ]
    for spec in especificacoes_onix:
        _insert_spec_if_missing(cur, spec)

    # ══════════════════════════════════════════════════════
    # VEÍCULO 2: Hyundai HB20 1.0 Kappa
    # ══════════════════════════════════════════════════════
    cur.execute("INSERT OR IGNORE INTO veiculos_marcas (nome) VALUES (?)", ("Hyundai",))
    cur.execute("SELECT id FROM veiculos_marcas WHERE nome = 'Hyundai'")
    marca_hyundai = cur.fetchone()[0]

    modelo_hb20 = _get_or_create_modelo(cur, marca_hyundai, "HB20")
    versao_hb20 = _get_or_create_versao(cur, modelo_hb20, 2012, 2019, "1.0 12V Kappa Flex")

    especificacoes_hb20 = [
        (versao_hb20, cat_id("Óleo do Motor"), "SAE 5W30 API SN", "2.9L com filtro", "Shell Helix HX8 / Mobil Super 3000", "35 Nm (bujão)"),
        (versao_hb20, cat_id("Filtro de Óleo"), "Rosqueável", None, "Tecfil PSL78 / Wega WO120", "15 Nm"),
        (versao_hb20, cat_id("Velas de Ignição"), "NGK LZKR7B-10", "Gap: 1.0mm", "NGK LZKR7B-10 / Bosch FR7DC+", "20 Nm"),
        (versao_hb20, cat_id("Sistema de Arrefecimento"), "Fluido Orgânico Verde/Azul", "5.3L", "Hyundai/Kia Long Life Coolant", None),
    ]
    for spec in especificacoes_hb20:
        _insert_spec_if_missing(cur, spec)

    conn.commit()
    conn.close()
    print("[OK] Catalogo Tecnico criado e populado com sucesso!")
    print("   -> Chevrolet Onix 1.0 Turbo (2020+): 7 especificacoes")
    print("   -> Hyundai HB20 1.0 Kappa (2012-2019): 4 especificacoes")


if __name__ == "__main__":
    run()
