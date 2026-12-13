"""
Helper leve de medição de performance do frontend.

Ativado apenas quando a variável de ambiente ERP_PERF=1 estiver definida.
Com ERP_PERF desativado, não há overhead relevante.
"""
import functools
import os
import time
from contextlib import contextmanager

ENABLED = os.environ.get("ERP_PERF", "0") == "1"
SAMPLES = []


def is_enabled() -> bool:
    return os.environ.get("ERP_PERF", "0") == "1"


@contextmanager
def measure(label: str):
    if not is_enabled():
        yield
        return
    t0 = time.perf_counter()
    try:
        yield
    finally:
        ms = (time.perf_counter() - t0) * 1000.0
        SAMPLES.append((label, round(ms, 2)))
        print(f"[PERF] {label}: {ms:.1f} ms")


def timed(label: str = None):
    def decorator(fn):
        tag = label or f"{fn.__module__}.{fn.__qualname__}"

        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            if not is_enabled():
                return fn(*args, **kwargs)
            t0 = time.perf_counter()
            try:
                return fn(*args, **kwargs)
            finally:
                ms = (time.perf_counter() - t0) * 1000.0
                SAMPLES.append((tag, round(ms, 2)))
                print(f"[PERF] {tag}: {ms:.1f} ms")

        return wrapper

    return decorator
