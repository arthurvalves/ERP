import logging
from typing import Optional

from ..config import COMPANY
from ..context import get_current_user_id
from ..utils.audit import log as audit_log
from ..utils.db import fetchone, get_connection, transaction

logger = logging.getLogger(__name__)

ALLOWED_MANUAL_STATUSES = (
    "Aberta",
    "Em Andamento",
    "Aguardando Peça",
    "Concluída",
    "Cancelada",
)


def get_os_status(os_id: int, conn=None) -> Optional[str]:
    """Lê o status atual da OS diretamente do banco."""
    if not os_id:
        return None
    row = fetchone("SELECT status FROM service_orders WHERE id = ?", (os_id,), conn=conn)
    return row["status"] if row else None


def assert_os_editable(os_id: int, conn=None) -> None:
    """Garante que a OS ainda não foi faturada (lendo sempre do banco)."""
    if not os_id:
        return
    status = get_os_status(os_id, conn=conn)
    if status == "Faturada":
        raise ValueError("Esta OS já foi faturada e não pode ser alterada.")


def update_os_status(os_id: int, new_status: str) -> None:
    """Atualiza o status de uma OS com validação de imutabilidade e auditoria."""
    if new_status == "Faturada":
        raise ValueError("O status Faturada só é definido pelo faturamento.")
    if new_status not in ALLOWED_MANUAL_STATUSES:
        raise ValueError(f"Status inválido: {new_status}")

    user_id = get_current_user_id()
    with transaction() as conn:
        prev_status = get_os_status(os_id, conn=conn)
        if prev_status == "Faturada":
            raise ValueError("Esta OS já foi faturada e não pode ser alterada.")
        conn.execute("UPDATE service_orders SET status = ? WHERE id = ?", (new_status, os_id))
        audit_log(
            "service_order",
            os_id,
            "STATUS",
            {"status": new_status},
            user_id=user_id,
            before={"status": prev_status},
            after={"status": new_status},
            conn=conn,
        )


def enrich_os_data(os_data: dict, items: list) -> dict:
    """Complementa os_data com cliente, telefone, KM, técnico e garantia a partir do banco se ausentes."""
    enriched = dict(os_data or {})
    os_id = enriched.get("id")

    # Tenta extrair técnico diretamente dos itens em memória
    if not enriched.get("tecnico"):
        techs = sorted({
            str(it.get("technician_name") or "").strip()
            for it in (items or [])
            if str(it.get("technician_name") or "").strip()
        })
        if techs:
            enriched["tecnico"] = ", ".join(techs)

    if os_id:
        conn = None
        try:
            conn = get_connection()
            cur = conn.cursor()
            row = cur.execute(
                """
                SELECT so.km_entrada, so.data_abertura, so.data_fechamento,
                       c.nome_razao_social AS cliente_nome, c.telefone AS cliente_telefone,
                       v.plate AS vehicle_plate, v.brand AS vehicle_brand,
                       v.model AS vehicle_model, v.current_km AS vehicle_km
                FROM service_orders so
                LEFT JOIN customers c ON so.customer_id = c.id
                LEFT JOIN vehicles v ON so.vehicle_id = v.id
                WHERE so.id = ?
                """,
                (os_id,),
            ).fetchone()
            if row:
                if not enriched.get("cliente_nome") and row["cliente_nome"]:
                    enriched["cliente_nome"] = row["cliente_nome"]
                if not enriched.get("cliente_telefone") and row["cliente_telefone"]:
                    enriched["cliente_telefone"] = row["cliente_telefone"]
                if not enriched.get("placa") and row["vehicle_plate"]:
                    enriched["placa"] = row["vehicle_plate"]
                if not enriched.get("veiculo") and (row["vehicle_brand"] or row["vehicle_model"]):
                    enriched["veiculo"] = f"{row['vehicle_brand'] or ''} {row['vehicle_model'] or ''}".strip()
                if enriched.get("km") is None:
                    km_val = row["km_entrada"] if row["km_entrada"] is not None else row["vehicle_km"]
                    if km_val is not None:
                        enriched["km"] = km_val
                if not enriched.get("data_fechamento") and row["data_fechamento"]:
                    enriched["data_fechamento"] = row["data_fechamento"]

            if not enriched.get("tecnico"):
                trows = cur.execute(
                    """
                    SELECT DISTINCT u.username
                    FROM service_order_items i
                    JOIN users u ON i.technician_id = u.id
                    WHERE i.service_order_id = ?
                    """,
                    (os_id,),
                ).fetchall()
                techs = [r["username"] for r in trows if r["username"]]
                if techs:
                    enriched["tecnico"] = ", ".join(techs)

            if enriched.get("garantia_dias") is None:
                grow = cur.execute(
                    """
                    SELECT MAX(COALESCE(p.dias_garantia, 0)) AS max_garantia
                    FROM service_order_items i
                    JOIN products p ON i.product_id = p.id
                    WHERE i.service_order_id = ?
                    """,
                    (os_id,),
                ).fetchone()
                if grow and grow["max_garantia"] and int(grow["max_garantia"]) > 0:
                    enriched["garantia_dias"] = int(grow["max_garantia"])
        except Exception:
            logger.exception("Erro ao enriquecer dados da OS #%s", os_id)
        finally:
            if conn is not None:
                conn.close()

    if enriched.get("garantia_dias") is None:
        enriched["garantia_dias"] = COMPANY.get("garantia_padrao_dias", 90)
    return enriched
