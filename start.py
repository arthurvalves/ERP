import logging
import os
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

# Força a raiz do projeto a ser o ponto de partida para as importações
PROJECT_ROOT = os.path.abspath(os.path.dirname(__file__))
sys.path.insert(0, PROJECT_ROOT)

from erp_backend.config import DEFAULTS
from erp_backend.database.init_db import init_db
import erp_backend.core.events.handlers  # noqa: F401 - registra listeners por efeito colateral
from erp_backend.database.migrations_autocenter import run_autocenter_migrations
from erp_frontend.session import set_current_user
from erp_backend.utils.db import fetchone

from erp_frontend.main_window import MainWindow

logger = logging.getLogger(__name__)

MAX_BACKUPS = 15


def backup_database(db_path: str = None, backups_dir: str = None, max_backups: int = MAX_BACKUPS):
    """Cria backup consistente do banco SQLite usando .backup() e mantém os últimos N backups."""
    db_file = Path(db_path or DEFAULTS.get("DB_PATH", "erp.db"))
    if not db_file.is_absolute():
        db_file = Path(PROJECT_ROOT) / db_file
    if not db_file.exists() or db_file.stat().st_size == 0:
        return None

    target_dir = Path(backups_dir) if backups_dir else (Path(PROJECT_ROOT) / "backups")
    target_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M")
    backup_file = target_dir / f"erp_{timestamp}.db"

    src_conn = None
    dst_conn = None
    try:
        src_conn = sqlite3.connect(str(db_file), timeout=15.0)
        dst_conn = sqlite3.connect(str(backup_file))
        src_conn.backup(dst_conn)
        logger.info("Backup automático criado em %s", backup_file)
    except Exception:
        logger.exception("Falha ao criar backup automático de %s", db_file)
        return None
    finally:
        if dst_conn is not None:
            dst_conn.close()
        if src_conn is not None:
            src_conn.close()

    # Retenção: mantém apenas os últimos `max_backups` arquivos
    try:
        backups = sorted(
            target_dir.glob("erp_*.db"),
            key=lambda p: (p.stat().st_mtime, p.name),
            reverse=True,
        )
        for old_backup in backups[max_backups:]:
            try:
                old_backup.unlink()
            except OSError:
                logger.warning("Não foi possível remover backup antigo %s", old_backup, exc_info=True)
    except Exception:
        logger.warning("Falha ao aplicar retenção de backups em %s", target_dir, exc_info=True)

    return backup_file


def auto_login_admin():
    """Busca o usuário 'admin' e o define na sessão global."""
    admin_user = fetchone("SELECT * FROM users WHERE username = 'admin'")
    if admin_user:
        set_current_user(dict(admin_user))
    else:
        # Isso não deve acontecer se as migrações rodaram corretamente
        logger.warning("Usuário 'admin' padrão não encontrado. Algumas funções podem falhar.")


if __name__ == "__main__":
    backup_database()
    init_db()
    run_autocenter_migrations()
    auto_login_admin()  # Inicia a sessão do admin automaticamente
    try:
        from erp_backend.services import notification_service
        notification_service.generate_pending()
    except Exception:
        logger.exception("Falha ao gerar notificações pendentes na inicialização.")
    app = MainWindow()

    # A forma mais robusta de maximizar: espera a janela ser "mapeada" na tela
    # e então aplica o estado 'zoomed'. Isso evita problemas de timing.
    def maximize_on_map(event):
        app.state('zoomed')
    app.bind("<Map>", maximize_on_map)

    app.mainloop()
