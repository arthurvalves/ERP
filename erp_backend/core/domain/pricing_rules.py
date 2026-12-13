"""Deprecated duplicate module; delegates to erp_backend.services.pricing_service."""

from erp_backend.services.pricing_service import calculate_price


def apply_margin(custo: float, margem: float) -> float:
    return calculate_price(custo, margem)

