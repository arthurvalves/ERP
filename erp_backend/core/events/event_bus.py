import logging
from typing import Callable, Dict, List

logger = logging.getLogger(__name__)

_handlers: Dict[str, List[Callable]] = {}

def subscribe(event_name: str, handler: Callable):
    _handlers.setdefault(event_name, []).append(handler)

def emit(event_name: str, payload: dict):
    handlers = _handlers.get(event_name, [])
    for h in handlers:
        try:
            h(payload)
        except Exception:
            logger.exception(
                "Erro no handler '%s' ao processar evento '%s'",
                getattr(h, '__name__', repr(h)),
                event_name,
            )
