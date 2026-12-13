import logging
import os
import sys

# Garante a raiz do projeto no sys.path para execução via linha de comando ou Agendador do Windows
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from erp_backend.services import notification_service

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger(__name__)


def main() -> int:
    created = notification_service.generate_pending()
    logger.info("Verificação concluída: %d notificação(ões) pendente(s) gerada(s).", created)
    return created


if __name__ == "__main__":
    main()
