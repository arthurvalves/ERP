import logging
import os
from datetime import datetime, timedelta
from typing import Dict, List, Optional

from ..context import get_current_user_id
from ..utils.audit import log as audit_log
from ..utils.db import fetchall, fetchone, transaction
from . import maintenance_service, whatsapp_service

logger = logging.getLogger(__name__)


def _cancel_paid_receivable_notifications(conn) -> None:
    """Marca como 'cancelado' notificações pendentes de parcelas que já não estão 'pending'."""
    cur = conn.cursor()
    cur.execute(
        """
        UPDATE whatsapp_notifications
        SET status = 'cancelado'
        WHERE status = 'pendente'
          AND reference_type = 'receivable'
          AND reference_id IN (
              SELECT id FROM accounts_receivable WHERE status != 'pending'
          )
        """
    )


def generate_pending() -> int:
    """Gera notificações pendentes para parcelas próximas/vencidas e revisões vencidas.

    Retorna o total de novas notificações inseridas na fila.
    """
    dias_antecedencia = int(os.environ.get("DIAS_ANTECEDENCIA_PARCELA", 3))
    target_date = (datetime.now() + timedelta(days=dias_antecedencia)).strftime("%Y-%m-%d")
    created = 0

    alerts = []
    try:
        alerts = maintenance_service.get_maintenance_alerts()
    except Exception:
        logger.exception("Falha ao buscar alertas de manutenção em generate_pending")

    with transaction() as conn:
        _cancel_paid_receivable_notifications(conn)
        cur = conn.cursor()

        # (a) Parcelas pendentes (vencidas ou vencendo em até N dias)
        cur.execute(
            """
            SELECT ar.id, ar.amount, ar.installment_number, ar.total_installments,
                   ar.due_date, c.nome_razao_social, c.telefone
            FROM accounts_receivable ar
            JOIN customers c ON ar.customer_id = c.id
            LEFT JOIN whatsapp_notifications wn
                   ON wn.reference_type = 'receivable' AND wn.reference_id = ar.id
            WHERE ar.status = 'pending'
              AND ar.due_date <= ?
              AND COALESCE(ar.reminded, 0) = 0
              AND wn.id IS NULL
            ORDER BY ar.due_date ASC
            """,
            (target_date,),
        )
        for row in cur.fetchall():
            phone = whatsapp_service.normalize_phone(row["telefone"])
            if not phone:
                continue
            try:
                due_dt = datetime.strptime(row["due_date"], "%Y-%m-%d")
            except (ValueError, TypeError):
                logger.warning("Data inválida em accounts_receivable #%s: %r", row["id"], row["due_date"])
                continue
            installment_str = f"{row['installment_number']}/{row['total_installments']}"
            msg = whatsapp_service.build_installment_message(
                customer_name=row["nome_razao_social"] or "",
                due_date=due_dt,
                amount=float(row["amount"] or 0.0),
                installment_str=installment_str,
            )
            cur.execute(
                """
                INSERT OR IGNORE INTO whatsapp_notifications
                    (reference_type, reference_id, status, telefone, cliente_nome, mensagem)
                VALUES ('receivable', ?, 'pendente', ?, ?, ?)
                """,
                (row["id"], phone, row["nome_razao_social"], msg),
            )
            if cur.rowcount > 0:
                created += 1

        # (b) Alertas de manutenção preventiva (somente vencidos: km_diff >= interval_km)
        for alert in alerts:
            current_km = alert.get("current_km") or 0
            km_last = alert.get("km_at_last_change") or 0
            interval_km = alert.get("interval_km") or 0
            if (current_km - km_last) < interval_km:
                continue

            phone = whatsapp_service.normalize_phone(alert.get("customer_phone"))
            if not phone:
                continue

            ref_type = f"maintenance_{km_last}"
            ref_id = alert["vehicle_id"]
            msg = whatsapp_service.build_maintenance_message(
                customer_name=alert.get("customer_name") or "",
                vehicle_plate=alert.get("plate") or "",
                vehicle_model=alert.get("model") or "",
                alert_type=alert.get("alert_type") or "revisão periódica",
            )
            cur.execute(
                """
                INSERT OR IGNORE INTO whatsapp_notifications
                    (reference_type, reference_id, status, telefone, cliente_nome, mensagem)
                VALUES (?, ?, 'pendente', ?, ?, ?)
                """,
                (ref_type, ref_id, phone, alert.get("customer_name") or "", msg),
            )
            if cur.rowcount > 0:
                created += 1

    if created:
        logger.info("Geradas %d nova(s) notificação(ões) pendente(s) de WhatsApp.", created)
    return created


def list_pending(tipo: Optional[str] = None) -> List[dict]:
    """Lista notificações pendentes ordenadas pela mais antiga.

    Antes de listar, cancela pendentes de parcelas que já foram quitadas.
    `tipo` pode ser 'receivable', 'maintenance' ou None (todas).
    """
    with transaction() as conn:
        _cancel_paid_receivable_notifications(conn)
        cur = conn.cursor()
        if tipo == "receivable":
            cur.execute(
                """
                SELECT * FROM whatsapp_notifications
                WHERE status = 'pendente' AND reference_type = 'receivable'
                ORDER BY sent_at ASC, id ASC
                """
            )
        elif tipo == "maintenance":
            cur.execute(
                """
                SELECT * FROM whatsapp_notifications
                WHERE status = 'pendente' AND reference_type LIKE 'maintenance%'
                ORDER BY sent_at ASC, id ASC
                """
            )
        else:
            cur.execute(
                """
                SELECT * FROM whatsapp_notifications
                WHERE status = 'pendente'
                ORDER BY sent_at ASC, id ASC
                """
            )
        return [dict(r) for r in cur.fetchall()]


def count_pending() -> int:
    """Retorna o total de notificações pendentes na fila."""
    with transaction() as conn:
        _cancel_paid_receivable_notifications(conn)
        row = conn.execute(
            "SELECT COUNT(*) AS cnt FROM whatsapp_notifications WHERE status = 'pendente'"
        ).fetchone()
        return int(row["cnt"] or 0) if row else 0


def count_pending_by_type() -> Dict[str, int]:
    """Retorna contagem separada de pendentes para parcelas e revisões."""
    with transaction() as conn:
        _cancel_paid_receivable_notifications(conn)
        r_rec = conn.execute(
            "SELECT COUNT(*) AS cnt FROM whatsapp_notifications "
            "WHERE status = 'pendente' AND reference_type = 'receivable'"
        ).fetchone()
        r_man = conn.execute(
            "SELECT COUNT(*) AS cnt FROM whatsapp_notifications "
            "WHERE status = 'pendente' AND reference_type LIKE 'maintenance%'"
        ).fetchone()
        parcelas = int(r_rec["cnt"] or 0) if r_rec else 0
        revisoes = int(r_man["cnt"] or 0) if r_man else 0
        return {"total": parcelas + revisoes, "receivable": parcelas, "maintenance": revisoes}


def mark_sent(notification_id: int) -> None:
    """Marca notificação como 'enviado' e atualiza accounts_receivable.reminded quando parcela."""
    user_id = get_current_user_id()
    with transaction() as conn:
        cur = conn.cursor()
        row = cur.execute(
            "SELECT id, reference_type, reference_id FROM whatsapp_notifications WHERE id = ?",
            (notification_id,),
        ).fetchone()
        if not row:
            return
        cur.execute(
            """
            UPDATE whatsapp_notifications
            SET status = 'enviado', enviado_em = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (notification_id,),
        )
        if row["reference_type"] == "receivable" and row["reference_id"] is not None:
            cur.execute(
                "UPDATE accounts_receivable SET reminded = 1 WHERE id = ?",
                (row["reference_id"],),
            )
        audit_log(
            "whatsapp_notification",
            notification_id,
            "MARK_SENT",
            {"reference_type": row["reference_type"], "reference_id": row["reference_id"]},
            user_id=user_id,
            conn=conn,
        )


def mark_ignored(notification_id: int) -> None:
    """Marca notificação como 'ignorado'."""
    user_id = get_current_user_id()
    with transaction() as conn:
        cur = conn.cursor()
        row = cur.execute(
            "SELECT id, reference_type, reference_id FROM whatsapp_notifications WHERE id = ?",
            (notification_id,),
        ).fetchone()
        if not row:
            return
        cur.execute(
            """
            UPDATE whatsapp_notifications
            SET status = 'ignorado', enviado_em = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (notification_id,),
        )
        audit_log(
            "whatsapp_notification",
            notification_id,
            "MARK_IGNORED",
            {"reference_type": row["reference_type"], "reference_id": row["reference_id"]},
            user_id=user_id,
            conn=conn,
        )


def was_sent(reference_type: str, reference_id: int) -> bool:
    """Retorna True se já existe registro para (reference_type, reference_id) em whatsapp_notifications."""
    row = fetchone(
        "SELECT 1 FROM whatsapp_notifications WHERE reference_type = ? AND reference_id = ?",
        (reference_type, reference_id),
    )
    return row is not None


def mark_sent_by_ref(
    reference_type: str,
    reference_id: int,
    telefone: Optional[str] = None,
    mensagem: Optional[str] = None,
    cliente_nome: Optional[str] = None,
) -> None:
    """Upsert da notificação como 'enviado' por referência (para envios manuais)."""
    user_id = get_current_user_id()
    with transaction() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO whatsapp_notifications
                (reference_type, reference_id, status, telefone, cliente_nome, mensagem, enviado_em)
            VALUES (?, ?, 'enviado', ?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(reference_type, reference_id) DO UPDATE SET
                status = 'enviado',
                enviado_em = CURRENT_TIMESTAMP,
                telefone = COALESCE(excluded.telefone, whatsapp_notifications.telefone),
                cliente_nome = COALESCE(excluded.cliente_nome, whatsapp_notifications.cliente_nome),
                mensagem = COALESCE(excluded.mensagem, whatsapp_notifications.mensagem)
            """,
            (reference_type, reference_id, telefone, cliente_nome, mensagem),
        )
        row = cur.execute(
            "SELECT id FROM whatsapp_notifications WHERE reference_type = ? AND reference_id = ?",
            (reference_type, reference_id),
        ).fetchone()
        notif_id = row["id"] if row else reference_id

        if reference_type == "receivable" and reference_id is not None:
            cur.execute(
                "UPDATE accounts_receivable SET reminded = 1 WHERE id = ?",
                (reference_id,),
            )

        audit_log(
            "whatsapp_notification",
            notif_id,
            "MARK_SENT",
            {"reference_type": reference_type, "reference_id": reference_id, "manual": True},
            user_id=user_id,
            conn=conn,
        )
