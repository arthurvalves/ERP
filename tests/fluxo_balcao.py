"""
Testador E2E do Fluxo de Balcão — Odair AutoCenter ERP (Cenários A–E).

Executa o MainWindow real com banco isolado (tests/erp_teste_fluxo.db),
valida o fluxo completo de balcão (cliente, veículo, OS, checklist, Kanban,
WhatsApp "veículo pronto", faturamento dinheiro/prazo, pós-ação, garantia,
falta de estoque, cliente sem telefone e edição pós-faturamento).

Uso:
    $env:ERP_NO_SHOTS="1"; python tests\\fluxo_balcao.py
"""
import argparse
import json
import os
import sqlite3
import subprocess
import sys
import time
import traceback
import webbrowser
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TESTS_DIR = ROOT / "tests"
TEST_DB = (TESTS_DIR / "erp_teste_fluxo.db").resolve()
REAL_DB = (ROOT / "erp.db").resolve()
TEST_PDF = (TESTS_DIR / "os_fluxo_teste.pdf").resolve()

# --- ISOLAMENTO OBRIGATÓRIO ANTES DE QUALQUER IMPORT DO PROJETO ---
os.environ["ERP_DB_PATH"] = str(TEST_DB)
os.environ["DB_PATH"] = str(TEST_DB)

if TEST_DB == REAL_DB or TEST_DB.name.lower() == "erp.db":
    print(f"ABORTADO: banco de teste aponta para o banco real: {TEST_DB}")
    sys.exit(2)

print(f"[INFO] Banco de teste isolado (fluxo_balcao): {TEST_DB}")
sys.path.insert(0, str(ROOT))

MOCK_LOG = {
    "whatsapp": [],
    "webbrowser": [],
    "startfile": [],
    "print_raw": [],
    "messagebox": [],
    "toasts": [],
}
DIALOG_INPUT_QUEUE = []


def reset_test_db():
    for suffix in ("", "-wal", "-shm"):
        p = Path(str(TEST_DB) + suffix)
        if p.exists():
            p.unlink()
    if TEST_PDF.exists():
        TEST_PDF.unlink()

    from erp_backend.config import DEFAULTS, DB_PATH as CFG_DB_PATH
    if Path(DEFAULTS["DB_PATH"]).resolve() != TEST_DB or Path(CFG_DB_PATH).resolve() != TEST_DB:
        raise RuntimeError(f"ABORTADO: config DB_PATH não aponta para {TEST_DB}")

    from erp_backend.database.init_db import init_db
    from erp_backend.database.migrations_autocenter import run_autocenter_migrations

    init_db(str(TEST_DB))
    run_autocenter_migrations(db_path=str(TEST_DB))


def install_monkeypatches():
    import tkinter.messagebox as mb
    import tkinter.filedialog as fd
    import customtkinter as ctk
    from erp_backend.services import whatsapp_service, printer_service
    from erp_frontend.components import ui_effects

    def _mock_whatsapp(phone_digits, msg):
        MOCK_LOG["whatsapp"].append({"phone": phone_digits, "msg": str(msg)})

    def _mock_browser(url, *a, **kw):
        MOCK_LOG["webbrowser"].append(url)
        return True

    def _mock_startfile(path, *a, **kw):
        MOCK_LOG["startfile"].append(str(path))

    def _mock_print_raw(printer_name, text=None):
        # Compatível com print_raw_text(printer_name, text) e print_raw_text(text)
        body = text if text is not None else printer_name
        MOCK_LOG["print_raw"].append({"printer": str(printer_name), "text": str(body)})
        return True

    whatsapp_service._dispatch_whatsapp_message = _mock_whatsapp
    webbrowser.open = _mock_browser
    os.startfile = _mock_startfile
    printer_service.print_raw_text = _mock_print_raw

    def _wrap_mb(kind, ret):
        def _fn(title="", message="", **kw):
            MOCK_LOG["messagebox"].append({"kind": kind, "title": str(title), "msg": str(message)})
            # Recusa prompt pós-cadastro de cliente para testar VehicleModal separadamente
            if kind == "yesno" and "deseja cadastrar um veículo" in str(message).lower():
                return False
            return ret
        return _fn

    mb.showinfo = _wrap_mb("info", "ok")
    mb.showwarning = _wrap_mb("warning", "ok")
    mb.showerror = _wrap_mb("error", "ok")
    mb.askyesno = _wrap_mb("yesno", True)
    mb.askokcancel = _wrap_mb("okcancel", True)
    fd.asksaveasfilename = lambda **kw: str(TEST_PDF)

    class _MockInputDialog:
        def __init__(self, text="", title="", **kw):
            self._text = text
            self._title = title

        def get_input(self):
            if DIALOG_INPUT_QUEUE:
                return DIALOG_INPUT_QUEUE.pop(0)
            return "3"

    ctk.CTkInputDialog = _MockInputDialog

    _orig_toast = ui_effects.show_toast

    def _mock_toast(master, message, type="success", duration=3000):
        MOCK_LOG["toasts"].append({"type": type, "msg": str(message)})
        if os.environ.get("ERP_NO_SHOTS", "0") != "1":
            _orig_toast(master, message, type, duration)

    ui_effects.show_toast = _mock_toast


def db_query(sql, params=()):
    conn = sqlite3.connect(str(TEST_DB))
    conn.row_factory = sqlite3.Row
    try:
        return conn.execute(sql, params).fetchall()
    finally:
        conn.close()


def db_one(sql, params=()):
    rows = db_query(sql, params)
    return rows[0] if rows else None


def pump(app, ms=80):
    if os.environ.get("ERP_NO_SHOTS", "0") == "1":
        try:
            app.update_idletasks()
            app.update()
        except Exception:
            pass
        return
    end = time.perf_counter() + (ms / 1000.0)
    while time.perf_counter() < end:
        try:
            app.update()
        except Exception:
            break
        time.sleep(0.015)


def close_all_toplevels(app):
    for w in list(app.winfo_children()):
        if w.winfo_class() == "Toplevel":
            try:
                w.destroy()
            except Exception:
                pass
    pump(app, 40)


def seed_initial_data():
    """Prepara 2 peças com estoque + stock_movements, 2 serviços, técnico Marcos (40%) e caixa aberto."""
    from erp_backend.utils.db import fetchone
    from erp_frontend.session import set_current_user
    from erp_backend.services import cash_service

    admin = fetchone("SELECT * FROM users WHERE username = 'admin'")
    if admin:
        set_current_user(dict(admin))

    conn = sqlite3.connect(str(TEST_DB))
    cur = conn.cursor()

    # Peças
    cur.execute(
        "INSERT INTO products (sku, nome, custo, preco_venda, estoque_atual, estoque_minimo, is_servico) "
        "VALUES ('FLT-001', 'Filtro de óleo', 20.0, 45.0, 10, 2, 0)"
    )
    filtro_id = cur.lastrowid
    cur.execute(
        "INSERT INTO stock_movements (product_id, tipo, quantidade, custo_unitario, origem, referencia_id) "
        "VALUES (?, 'entrada', 10, 20.0, 'SEED', 0)",
        (filtro_id,),
    )

    cur.execute(
        "INSERT INTO products (sku, nome, custo, preco_venda, estoque_atual, estoque_minimo, is_servico) "
        "VALUES ('COR-001', 'Correia dentada', 60.0, 120.0, 3, 1, 0)"
    )
    correia_id = cur.lastrowid
    cur.execute(
        "INSERT INTO stock_movements (product_id, tipo, quantidade, custo_unitario, origem, referencia_id) "
        "VALUES (?, 'entrada', 3, 60.0, 'SEED', 0)",
        (correia_id,),
    )

    # Serviços
    cur.execute(
        "INSERT INTO products (sku, nome, custo, preco_venda, estoque_atual, estoque_minimo, is_servico, dias_garantia) "
        "VALUES ('SRV-OLEO', 'Troca de óleo', 0.0, 80.0, 0, 0, 1, 90)"
    )
    srv_oleo_id = cur.lastrowid

    cur.execute(
        "INSERT INTO products (sku, nome, custo, preco_venda, estoque_atual, estoque_minimo, is_servico, dias_garantia) "
        "VALUES ('SRV-COR', 'Troca de correia', 0.0, 150.0, 0, 0, 1, 0)"
    )
    srv_cor_id = cur.lastrowid

    # Técnico Marcos (40%)
    cur.execute(
        "INSERT INTO users (username, password_hash, profile, commission_rate) "
        "VALUES ('Marcos', 'hash_dummy', 'mecanico', 0.40)"
    )
    marcos_id = cur.lastrowid

    conn.commit()
    conn.close()

    session_id = cash_service.open_session(100.0)

    return {
        "filtro_id": filtro_id,
        "correia_id": correia_id,
        "srv_oleo_id": srv_oleo_id,
        "srv_cor_id": srv_cor_id,
        "marcos_id": marcos_id,
        "cash_session_id": session_id,
    }


def run_fluxo(width: int, height: int, results_json: Path):
    reset_test_db()
    install_monkeypatches()
    seed = seed_initial_data()

    from erp_backend.services import notification_service
    from erp_frontend.main_window import (
        MainWindow,
        CustomersView,
        OSView,
        OSBoardView,
        HistoryView,
    )
    from erp_frontend.customer_modal import CustomerModal
    from erp_frontend.modals.vehicle_modal import VehicleModal
    from erp_frontend.os_view import OSModal
    from erp_frontend.modals.checklist_modal import ChecklistModal
    from erp_frontend.os_post_action_modal import OSPostActionModal

    app = MainWindow()
    app.geometry(f"{width}x{height}+0+0")
    pump(app, 120)

    results = []
    bugs = []
    ctx = {"seed": seed}

    def add_bug(scenario, action, error, severity="MEDIA"):
        bugs.append({"scenario": scenario, "action": action, "error": str(error), "severity": severity})

    def run_case(code, title, fn):
        t0 = time.perf_counter()
        status = "PASSOU"
        details = ""
        tb = ""
        try:
            details = fn()
        except AssertionError as exc:
            status = "FALHOU"
            tb = traceback.format_exc()
            details = f"Assertion falhou: {exc}"
            add_bug(code, title, str(exc), "ALTA")
        except Exception as exc:
            status = "FALHOU"
            tb = traceback.format_exc()
            details = f"Exceção: {exc}"
            add_bug(code, title, str(exc), "ALTA")
        finally:
            close_all_toplevels(app)
        ms = round((time.perf_counter() - t0) * 1000.0, 1)
        results.append({
            "code": code,
            "title": title,
            "status": status,
            "details": details,
            "traceback": tb,
            "elapsed_ms": ms,
        })
        print(f"[{status:7s}] {code:4s} ({ms:6.1f} ms): {title} -> {details}")

    # ==================================================================
    # CENÁRIO A — FLUXO FELIZ (10 sub-passos)
    # ==================================================================
    def case_a1():
        app.show_view(CustomersView, "customers")
        pump(app)
        v = app.current_view
        cm = CustomerModal(v, on_save=v.load_data)
        pump(app)
        cm.nome_entry.insert(0, "João Teste")
        cm.cpf_cnpj_entry.insert(0, "52998224725")
        cm.telefone_entry.insert(0, "82999123456")
        cm.save_customer()
        pump(app)
        cli = db_one("SELECT * FROM customers WHERE nome_razao_social = 'João Teste'")
        assert cli is not None, "Cliente João Teste não salvo"
        ctx["joao_id"] = cli["id"]

        vm = VehicleModal(v, customer_id=cli["id"])
        pump(app)
        vm.plate_entry.insert(0, "OHH-3751")
        vm.brand_entry.set("Chevrolet")
        vm.model_entry.insert(0, "Onix")
        vm.year_entry.insert(0, "2024")
        vm.color_entry.insert(0, "Prata")
        vm.km_entry.insert(0, "50000")
        vm._save()
        pump(app)
        veh = db_one("SELECT * FROM vehicles WHERE plate = 'OHH-3751'")
        assert veh is not None and int(veh["current_km"] or 0) == 50000, "Veículo OHH-3751 não salvo com KM 50000"
        ctx["veh_id"] = veh["id"]
        return f"Cliente #{cli['id']} e veículo OHH-3751 (Onix 2024, 50000 km) criados."

    def case_a2():
        app.show_view(OSView, "os")
        pump(app)
        v = app.current_view
        om = OSModal(v, on_save=v.load_data)
        pump(app)
        om.ent_placa.insert(0, "OHH-3751")
        om.search_vehicle_by_plate()
        om.ent_km.delete(0, "end")
        om.ent_km.insert(0, "50000")
        om.txt_desc.insert("1.0", "Revisão 50 mil km: troca de óleo e correia.")
        om.cb_technician.set("Marcos")
        for sku in ("FLT-001", "COR-001", "SRV-OLEO", "SRV-COR"):
            om.ent_code.delete(0, "end")
            om.ent_code.insert(0, sku)
            om.ent_qtd.delete(0, "end")
            om.ent_qtd.insert(0, "1")
            om.add_item()
        assert om.save(), "OSModal.save() retornou False"
        ctx["os_a_id"] = om.os_id
        om._close()
        pump(app)

        os_row = db_one("SELECT * FROM service_orders WHERE id = ?", (ctx["os_a_id"],))
        assert os_row["status"] == "Aberta", f"Status esperado Aberta, veio {os_row['status']}"
        assert abs(float(os_row["total_pecas"]) - 165.0) < 0.01, f"total_pecas={os_row['total_pecas']}"
        assert abs(float(os_row["total_servicos"]) - 230.0) < 0.01, f"total_servicos={os_row['total_servicos']}"
        assert abs(float(os_row["total_geral"]) - 395.0) < 0.01, f"total_geral={os_row['total_geral']}"
        assert int(os_row["km_entrada"] or 0) == 50000, f"km_entrada={os_row['km_entrada']}"
        return f"OS #{ctx['os_a_id']} criada: Aberta, peças=165, serviços=230, total=395, km=50000."

    def case_a3():
        cm = ChecklistModal(app, ctx["os_a_id"])
        pump(app)
        cm.cb_fuel.set("3/4")
        cm.var_estepe.set(1)
        cm.var_macaco.set(1)
        cm.txt_avarias.insert("1.0", "Sem avarias aparentes")
        cm.save()
        pump(app)
        chk = db_one("SELECT * FROM vehicle_checklists WHERE service_order_id = ?", (ctx["os_a_id"],))
        assert chk is not None and chk["combustivel"] == "3/4", "Checklist não persistido"
        return f"Checklist salvo para OS #{ctx['os_a_id']} (combustível 3/4)."

    def case_a4():
        f = db_one("SELECT estoque_atual FROM products WHERE id = ?", (seed["filtro_id"],))["estoque_atual"]
        c = db_one("SELECT estoque_atual FROM products WHERE id = ?", (seed["correia_id"],))["estoque_atual"]
        sales_cnt = db_one("SELECT COUNT(*) as c FROM sales")["c"]
        out_movs = db_one("SELECT COUNT(*) as c FROM stock_movements WHERE tipo = 'saida'")["c"]
        assert float(f) == 10.0 and float(c) == 3.0, f"Estoque alterou com OS aberta: filtro={f}, correia={c}"
        assert sales_cnt == 0 and out_movs == 0, f"Esperado 0 vendas/saídas, achou sales={sales_cnt}, saidas={out_movs}"
        return "Estoque intacto (filtro=10, correia=3), 0 vendas e 0 saídas enquanto OS aberta."

    def case_a5_a6():
        app.show_view(OSBoardView, "board")
        pump(app)
        bv = app.current_view
        mb_before = len(MOCK_LOG["messagebox"])
        wpp_before = len(MOCK_LOG["whatsapp"])

        for st in ("Em Andamento", "Aguardando Peça", "Em Andamento", "Concluída"):
            bv.handle_drop(ctx["os_a_id"], st)
            pump(app)

        os_row = db_one("SELECT status FROM service_orders WHERE id = ?", (ctx["os_a_id"],))
        assert os_row["status"] == "Concluída", f"Status esperado Concluída, veio {os_row['status']}"

        # Testar tentativa de mover para 'Faturada' via handle_drop (deve bloquear)
        bv.handle_drop(ctx["os_a_id"], "Faturada")
        pump(app)
        after_fat_drop = db_one("SELECT status FROM service_orders WHERE id = ?", (ctx["os_a_id"],))["status"]
        assert after_fat_drop == "Concluída", f"handle_drop para 'Faturada' não bloqueou! status={after_fat_drop}"
        fat_note = "bloqueado corretamente"

        # Conferir WhatsApp "veículo pronto" (A6)
        prompts = [
            m for m in MOCK_LOG["messagebox"][mb_before:]
            if m["kind"] == "yesno" and "pronto" in m["msg"].lower()
        ]
        assert len(prompts) >= 1, "Prompt 'veículo está pronto?' não foi exibido ao concluir"
        assert len(MOCK_LOG["whatsapp"]) == wpp_before + 1, "WhatsApp 'veículo pronto' não disparou"
        last_wpp = MOCK_LOG["whatsapp"][-1]["msg"]
        assert "Onix" in last_wpp and "OHH-3751" in last_wpp and f"{ctx['os_a_id']:05d}" in last_wpp, (
            f"Mensagem 'veículo pronto' incompleta: {last_wpp}"
        )
        notif = db_one(
            "SELECT * FROM whatsapp_notifications WHERE reference_type='os_ready' AND reference_id=?",
            (ctx["os_a_id"],),
        )
        assert notif is not None and notif["status"] == "enviado", "Registro os_ready não gravado como enviado"

        # Reabrir OSModal e salvar novamente como Concluída -> NÃO deve reenviar
        app.show_view(OSView, "os")
        pump(app)
        om = OSModal(app.current_view, os_id=ctx["os_a_id"], on_save=app.current_view.load_data)
        pump(app)
        wpp_before_resave = len(MOCK_LOG["whatsapp"])
        assert om.save(), "Re-save da OS falhou"
        om._close()
        pump(app)
        assert len(MOCK_LOG["whatsapp"]) == wpp_before_resave, "WhatsApp 'veículo pronto' foi enviado duas vezes!"
        return f"Kanban concluído ({fat_note}); WhatsApp pronto enviado 1x com Onix/OHH-3751/OS e sem reenvio."

    def case_a7():
        app.show_view(OSView, "os")
        pump(app)
        om = OSModal(app.current_view, os_id=ctx["os_a_id"], on_save=app.current_view.load_data)
        pump(app)
        om.cb_pay_method.set("DINHEIRO")
        om.faturar()
        pump(app)

        os_row = db_one("SELECT * FROM service_orders WHERE id = ?", (ctx["os_a_id"],))
        assert os_row["status"] == "Faturada", f"OS não faturada: {os_row['status']}"
        assert os_row["data_fechamento"], "data_fechamento não preenchida"

        sale = db_one("SELECT * FROM sales ORDER BY id DESC LIMIT 1")
        assert sale is not None and abs(float(sale["total"]) - 395.0) < 0.01, f"Venda inválida: {dict(sale) if sale else None}"
        s_items = db_query("SELECT * FROM sales_items WHERE sale_id = ?", (sale["id"],))
        assert len(s_items) == 4, f"Esperado 4 sales_items, achou {len(s_items)}"

        f_stk = float(db_one("SELECT estoque_atual FROM products WHERE id = ?", (seed["filtro_id"],))["estoque_atual"])
        c_stk = float(db_one("SELECT estoque_atual FROM products WHERE id = ?", (seed["correia_id"],))["estoque_atual"])
        assert f_stk == 9.0 and c_stk == 2.0, f"Baixa de estoque incorreta: filtro={f_stk}, correia={c_stk}"

        mov_f = db_one("SELECT custo_unitario FROM stock_movements WHERE product_id=? AND tipo='saida'", (seed["filtro_id"],))
        mov_c = db_one("SELECT custo_unitario FROM stock_movements WHERE product_id=? AND tipo='saida'", (seed["correia_id"],))
        assert abs(float(mov_f["custo_unitario"]) - 20.0) < 0.01, f"Custo filtro errado: {mov_f['custo_unitario']}"
        assert abs(float(mov_c["custo_unitario"]) - 60.0) < 0.01, f"Custo correia errado: {mov_c['custo_unitario']}"

        cash_m = db_one(
            "SELECT * FROM cash_movements WHERE session_id=? AND type='venda' AND reference_id=?",
            (seed["cash_session_id"], sale["id"]),
        )
        assert cash_m is not None and abs(float(cash_m["amount"]) - 395.0) < 0.01, "Movimento de caixa 'venda' incorreto"

        comm_key = f"COMISSAO-OS-{ctx['os_a_id']}-{seed['marcos_id']}"
        comm_rows = db_query("SELECT * FROM accounts_payable WHERE installment_number = ?", (comm_key,))
        comm_total = round(sum(float(r["amount"]) for r in comm_rows), 2)
        assert comm_rows and abs(comm_total - 92.0) < 0.01, (
            f"Comissão esperada 92.0 ({comm_key}), achou total={comm_total} em {len(comm_rows)} linha(s)"
        )

        aud = db_one("SELECT * FROM audit_log WHERE entidade='sale' AND entidade_id=?", (sale["id"],))
        assert aud is not None, "Sem registro de auditoria da venda"
        return "Faturamento DINHEIRO OK: venda R$395, 4 itens, estoque 9/2, custo real 20/60, caixa, comissão R$92, audit_log."

    def case_a8():
        os_row = db_one("SELECT * FROM service_orders WHERE id = ?", (ctx["os_a_id"],))
        items = [
            dict(r)
            for r in db_query(
                "SELECT soi.*, p.nome FROM service_order_items soi JOIN products p ON p.id=soi.product_id "
                "WHERE soi.service_order_id = ?",
                (ctx["os_a_id"],),
            )
        ]
        os_data = {
            "id": ctx["os_a_id"],
            "placa": "OHH-3751",
            "veiculo": "Chevrolet Onix",
            "status": os_row["status"],
            "total_pecas": float(os_row["total_pecas"]),
            "total_servicos": float(os_row["total_servicos"]),
            "total_geral": float(os_row["total_geral"]),
        }
        pr_before = len(MOCK_LOG["print_raw"])
        wpp_before = len(MOCK_LOG["whatsapp"])

        pam = OSPostActionModal(app, os_data, items)
        pump(app)
        pam.generate_pdf()
        pam.print_80mm()
        pam.send_whatsapp()
        pam._close()
        pump(app)

        assert TEST_PDF.exists() and TEST_PDF.stat().st_size > 0, "PDF da OS não foi gerado ou está vazio"
        assert len(MOCK_LOG["whatsapp"]) == wpp_before + 1, "WhatsApp pós-ação não disparou"
        assert MOCK_LOG["whatsapp"][-1]["phone"] == "5582999123456", (
            f"Telefone automático incorreto: {MOCK_LOG['whatsapp'][-1]['phone']}"
        )
        assert len(MOCK_LOG["print_raw"]) == pr_before + 1, "Impressão 80mm não executou"

        cupom_txt = MOCK_LOG["print_raw"][-1]["text"]
        assert "OHH-3751" in cupom_txt, f"Placa ausente no cupom 80mm:\n{cupom_txt}"
        assert "CLIENTE:" in cupom_txt and "JOAO TESTE" in cupom_txt.upper(), f"CLIENTE ausente no cupom 80mm:\n{cupom_txt}"
        assert "KM:" in cupom_txt and ("50000" in cupom_txt or "50.000" in cupom_txt), f"KM ausente no cupom 80mm:\n{cupom_txt}"
        assert "TECNICO:" in cupom_txt and "MARCOS" in cupom_txt.upper(), f"TECNICO ausente no cupom 80mm:\n{cupom_txt}"
        long_lines = [ln for ln in cupom_txt.splitlines() if len(ln) > 40]
        assert not long_lines, f"Linhas acima de 40 colunas no cupom 80mm: {long_lines}"

        from erp_backend.services import os_service
        enriched = os_service.enrich_os_data({"id": ctx["os_a_id"], "placa": "OHH-3751"}, items)
        assert enriched.get("cliente_nome") == "João Teste", f"enrich cliente_nome={enriched.get('cliente_nome')}"
        assert "50000" in str(enriched.get("km", "")) or "50.000" in str(enriched.get("km", "")), f"enrich km={enriched.get('km')}"
        assert "Marcos" in str(enriched.get("tecnico", "")), f"enrich tecnico={enriched.get('tecnico')}"

        pdf_note = "texto do PDF não extraído (pypdf indisponível; validado via enrich_os_data)"
        try:
            import pypdf  # type: ignore
            reader = pypdf.PdfReader(str(TEST_PDF))
            pdf_text = "\n".join((p.extract_text() or "") for p in reader.pages)
            assert "João Teste" in pdf_text or "Joao Teste" in pdf_text, "Nome do cliente ausente no PDF"
            assert "OHH-3751" in pdf_text, "Placa ausente no PDF"
            assert "Marcos" in pdf_text, "Técnico ausente no PDF"
            pdf_note = "texto do PDF extraído e validado via pypdf"
        except ImportError:
            pass

        return f"PDF gerado ({TEST_PDF.stat().st_size} bytes; {pdf_note}), 80mm (<=40 cols, cliente/KM/técnico) e WhatsApp OK."

    def case_a9():
        app.show_view(HistoryView, "history")
        pump(app)
        hv = app.current_view
        hv.search_entry.delete(0, "end")
        hv.search_entry.insert(0, "OHH-3751")
        hv.search_history()
        pump(app)
        os_rows_h = hv.os_table.get_children()
        assert len(os_rows_h) >= 1, "HistoryView não listou a OS de OHH-3751"

        app.show_view(OSView, "os")
        pump(app)
        om2 = OSModal(app.current_view, on_save=app.current_view.load_data)
        pump(app)
        om2.ent_placa.insert(0, "OHH-3751")
        om2.search_vehicle_by_plate()
        pump(app)
        assert om2.f_warranty_warning.winfo_manager() == "pack", "Banner de garantia (f_warranty_warning) não ficou visível"
        w_txt = om2.lbl_warranty.cget("text")
        assert "Troca de óleo" in w_txt, f"Aviso de garantia não citou 'Troca de óleo': {w_txt}"
        om2._close()
        pump(app)
        return f"HistoryView listou {len(os_rows_h)} OS; nova OS exibiu garantia citando 'Troca de óleo'."

    def case_a10():
        prods = db_query("SELECT id, sku, estoque_atual FROM products WHERE COALESCE(is_servico,0)=0")
        for p in prods:
            assert float(p["estoque_atual"]) >= 0, f"Estoque negativo em {p['sku']}"
            s_mov = float(db_one("SELECT COALESCE(SUM(quantidade),0) as s FROM stock_movements WHERE product_id=?", (p["id"],))["s"])
            assert abs(float(p["estoque_atual"]) - s_mov) < 1e-4, f"{p['sku']}: estoque={p['estoque_atual']} vs mov={s_mov}"
        for s in db_query("SELECT * FROM sales"):
            its = db_query("SELECT * FROM sales_items WHERE sale_id=?", (s["id"],))
            calc = sum(float(i["quantidade"]) * float(i["preco_unitario"]) - float(i["desconto_item"] or 0) for i in its)
            calc = max(0.0, calc - float(s["desconto_total"] or 0))
            assert abs(calc - float(s["total"])) <= 0.02, f"Sale #{s['id']}: calc={calc} != total={s['total']}"
        return "Integridade OK: estoque==stock_movements, 0 negativos, sales.total==soma(sales_items)."

    # ==================================================================
    # CENÁRIO B — PEÇA SEM ESTOQUE NO FATURAMENTO
    # ==================================================================
    def case_b():
        app.show_view(OSView, "os")
        pump(app)
        om = OSModal(app.current_view, on_save=app.current_view.load_data)
        pump(app)
        om.ent_placa.insert(0, "OHH-3751")
        om.search_vehicle_by_plate()
        om.ent_code.insert(0, "COR-001")
        om.ent_qtd.delete(0, "end")
        om.ent_qtd.insert(0, "5")  # estoque atual = 2
        om.add_item()
        assert om.save(), "Salvar OS com peça acima do estoque deveria funcionar"
        os_b_id = om.os_id

        sales_before = db_one("SELECT COUNT(*) as c FROM sales")["c"]
        cash_before = db_one("SELECT COUNT(*) as c FROM cash_movements")["c"]
        ap_before = db_one("SELECT COUNT(*) as c FROM accounts_payable")["c"]
        ar_before = db_one("SELECT COUNT(*) as c FROM accounts_receivable")["c"]
        stk_before = float(db_one("SELECT estoque_atual FROM products WHERE id=?", (seed["correia_id"],))["estoque_atual"])
        toasts_before = len(MOCK_LOG["toasts"])

        om.cb_pay_method.set("DINHEIRO")
        om.faturar()
        pump(app)
        om._close()
        pump(app)

        os_b = db_one("SELECT status FROM service_orders WHERE id=?", (os_b_id,))
        assert os_b["status"] != "Faturada", "OS sem estoque não deveria faturar"
        assert db_one("SELECT COUNT(*) as c FROM sales")["c"] == sales_before, "Venda criada apesar de rollback"
        assert db_one("SELECT COUNT(*) as c FROM cash_movements")["c"] == cash_before, "Cash movement criado apesar de rollback"
        assert db_one("SELECT COUNT(*) as c FROM accounts_payable")["c"] == ap_before, "Comissão criada apesar de rollback"
        assert db_one("SELECT COUNT(*) as c FROM accounts_receivable")["c"] == ar_before, "Parcela criada apesar de rollback"
        stk_after = float(db_one("SELECT estoque_atual FROM products WHERE id=?", (seed["correia_id"],))["estoque_atual"])
        assert stk_after == stk_before, f"Estoque alterou após falha: {stk_before} -> {stk_after}"
        err_toasts = [t["msg"] for t in MOCK_LOG["toasts"][toasts_before:] if "insuficiente" in t["msg"].lower() or "estoque" in t["msg"].lower()]
        assert err_toasts, f"Esperado aviso de estoque insuficiente, toasts={MOCK_LOG['toasts'][toasts_before:]}"
        return f"Rollback completo OK: OS #{os_b_id} não faturada, estoque intacto ({stk_after}), aviso='{err_toasts[0]}'."

    # ==================================================================
    # CENÁRIO C — CLIENTE SEM TELEFONE
    # ==================================================================
    def case_c():
        app.show_view(CustomersView, "customers")
        pump(app)
        v = app.current_view
        cm = CustomerModal(v, on_save=v.load_data)
        pump(app)
        cm.nome_entry.insert(0, "Maria Sem Fone")
        cm.cpf_cnpj_entry.insert(0, "11144477735")
        cm.save_customer()
        pump(app)
        maria = db_one("SELECT * FROM customers WHERE nome_razao_social = 'Maria Sem Fone'")
        assert maria is not None, "Maria Sem Fone não salva"

        vm = VehicleModal(v, customer_id=maria["id"])
        pump(app)
        vm.plate_entry.insert(0, "ABC-1234")
        vm.brand_entry.set("Fiat")
        vm.model_entry.insert(0, "Argo")
        vm.year_entry.insert(0, "2021")
        vm.km_entry.insert(0, "30000")
        vm._save()
        pump(app)

        app.show_view(OSView, "os")
        pump(app)
        om = OSModal(app.current_view, on_save=app.current_view.load_data)
        pump(app)
        om.ent_placa.insert(0, "ABC-1234")
        om.search_vehicle_by_plate()
        om.cb_status.set("Concluída")
        toasts_before = len(MOCK_LOG["toasts"])
        mb_before = len(MOCK_LOG["messagebox"])
        assert om.save(), "save() deveria retornar True mesmo sem telefone"
        os_c_id = om.os_id
        ctx["os_c_id"] = os_c_id
        om._close()
        pump(app)

        prompts = [m for m in MOCK_LOG["messagebox"][mb_before:] if m["kind"] == "yesno" and "pronto" in m["msg"].lower()]
        assert prompts, "Prompt de WhatsApp não apareceu para Maria Sem Fone"
        inv_toasts = [t for t in MOCK_LOG["toasts"][toasts_before:] if "telefone inválido" in t["msg"].lower()]
        assert inv_toasts, f"Esperado toast 'Telefone inválido', achou {MOCK_LOG['toasts'][toasts_before:]}"
        notif = db_one("SELECT * FROM whatsapp_notifications WHERE reference_type='os_ready' AND reference_id=?", (os_c_id,))
        assert notif is None, "Não deveria gravar os_ready para cliente sem telefone"
        return f"OS #{os_c_id} salva como Concluída sem exceção, toast 'Telefone inválido' exibido e sem os_ready."

    # ==================================================================
    # CENÁRIO D — FATURAMENTO A PRAZO (3 PARCELAS)
    # ==================================================================
    def case_d():
        app.show_view(OSView, "os")
        pump(app)
        om = OSModal(app.current_view, on_save=app.current_view.load_data)
        pump(app)
        om.ent_placa.insert(0, "OHH-3751")
        om.search_vehicle_by_plate()
        om.cb_technician.set("Marcos")
        for sku in ("FLT-001", "SRV-OLEO"):
            om.ent_code.delete(0, "end")
            om.ent_code.insert(0, sku)
            om.ent_qtd.delete(0, "end")
            om.ent_qtd.insert(0, "1")
            om.add_item()
        assert om.save(), "Save da OS D falhou"
        os_d_id = om.os_id

        cash_before = db_one("SELECT COUNT(*) as c FROM cash_movements WHERE type='venda'")["c"]
        ar_before = db_one("SELECT COUNT(*) as c FROM accounts_receivable")["c"]
        om.cb_pay_method.set("A PRAZO")
        DIALOG_INPUT_QUEUE.append("3")
        om.faturar()
        pump(app)

        os_d = db_one("SELECT status, total_geral FROM service_orders WHERE id=?", (os_d_id,))
        assert os_d["status"] == "Faturada", f"OS D não faturada: {os_d['status']}"
        ar_rows = db_query("SELECT * FROM accounts_receivable ORDER BY id DESC LIMIT 3")
        assert db_one("SELECT COUNT(*) as c FROM accounts_receivable")["c"] == ar_before + 3, "Não gerou 3 parcelas"
        ar_sum = round(sum(float(r["amount"]) for r in ar_rows), 2)
        assert abs(ar_sum - round(float(os_d["total_geral"]), 2)) <= 0.02, f"Soma parcelas {ar_sum} != {os_d['total_geral']}"
        cash_after = db_one("SELECT COUNT(*) as c FROM cash_movements WHERE type='venda'")["c"]
        assert cash_after == cash_before, "Crediário não deveria gerar cash_movement 'venda'"

        created_notifs = notification_service.generate_pending()
        assert created_notifs == 0, f"Parcelas para 30/60/90 dias não deveriam gerar notificação, gerou {created_notifs}"
        return f"OS #{os_d_id} faturada a prazo (3x, soma R${ar_sum:.2f}), 0 cash_movement, generate_pending=0."

    # ==================================================================
    # CENÁRIO E — EDIÇÃO APÓS FATURAR (DEVE BLOQUEAR E SER SOMENTE LEITURA)
    # ==================================================================
    def case_e():
        def _snapshot(os_id):
            return {
                "items": [dict(r) for r in db_query("SELECT * FROM service_order_items WHERE service_order_id=? ORDER BY id", (os_id,))],
                "total_geral": float(db_one("SELECT total_geral FROM service_orders WHERE id=?", (os_id,))["total_geral"]),
                "estoque": [dict(r) for r in db_query("SELECT id, estoque_atual FROM products ORDER BY id")],
                "sales": [dict(r) for r in db_query("SELECT id, total FROM sales ORDER BY id")],
                "ap": [dict(r) for r in db_query("SELECT id, installment_number, amount FROM accounts_payable ORDER BY id")],
            }

        app.show_view(OSView, "os")
        pump(app)
        om = OSModal(app.current_view, os_id=ctx["os_a_id"], on_save=app.current_view.load_data)
        pump(app)

        assert om._read_only is True, "OS faturada deveria abrir em modo somente leitura"
        assert om.f_readonly_banner.winfo_manager() == "pack", "Banner 'OS faturada — somente leitura' não visível"
        for wname in ("ent_placa", "cb_status", "ent_km", "btn_add", "btn_catalogo", "btn_edit_vehicle", "btn_commission", "btn_save", "btn_faturar"):
            st = getattr(om, wname).cget("state")
            assert st == "disabled", f"Widget {wname} deveria estar disabled, está {st}"
        assert om.btn_actions.cget("state") == "normal", "Botão 'Ações avançadas' deve permanecer habilitado"

        snap_before = _snapshot(ctx["os_a_id"])

        # Tenta mutar e chamar save() diretamente
        for it in om.items:
            if it["tipo"] == "peca":
                it["quantidade"] = float(it["quantidade"]) + 2.0
                break
        saved = om.save()
        om._close()
        pump(app)

        snap_after = _snapshot(ctx["os_a_id"])
        assert saved is False, "OSModal.save() deveria retornar False para OS faturada"
        assert snap_after == snap_before, f"Banco alterou após tentativa de edição!\nantes={snap_before}\ndepois={snap_after}"
        return "OS faturada abriu somente leitura (banner + campos/botões bloqueados); save() retornou False e snapshot intacto."

    # ==================================================================
    # CENÁRIO F — BLOQUEIO DE STATUS 'FATURADA' FORA DO FATURAMENTO
    # ==================================================================
    def case_f():
        from erp_backend.services import os_service

        os_c_id = ctx["os_c_id"]
        assert db_one("SELECT status FROM service_orders WHERE id=?", (os_c_id,))["status"] == "Concluída"

        app.show_view(OSBoardView, "board")
        pump(app)
        bv = app.current_view
        toasts_before = len(MOCK_LOG["toasts"])
        bv.handle_drop(os_c_id, "Faturada")
        pump(app)

        st_after = db_one("SELECT status FROM service_orders WHERE id=?", (os_c_id,))["status"]
        assert st_after == "Concluída", f"handle_drop alterou status para {st_after}"
        warn_toasts = [t for t in MOCK_LOG["toasts"][toasts_before:] if t["type"] == "warning"]
        assert warn_toasts, "handle_drop para 'Faturada' deveria exibir toast de aviso"

        raised = False
        try:
            os_service.update_os_status(os_c_id, "Faturada")
        except ValueError:
            raised = True
        assert raised, "os_service.update_os_status(os_id, 'Faturada') deveria levantar ValueError"
        assert db_one("SELECT status FROM service_orders WHERE id=?", (os_c_id,))["status"] == "Concluída"

        app.show_view(OSView, "os")
        pump(app)
        om = OSModal(app.current_view, os_id=os_c_id, on_save=app.current_view.load_data)
        pump(app)
        vals = list(om.cb_status.cget("values"))
        om._close()
        pump(app)
        assert "Faturada" not in vals, f"cb_status não deveria conter 'Faturada': {vals}"
        return "handle_drop('Faturada') bloqueado com toast, update_os_status levantou ValueError e cb_status sem 'Faturada'."

    # ==================================================================
    # CENÁRIO G — DUAS JANELAS DA MESMA OS (CONCORRÊNCIA / ESTADO OBSOLETO)
    # ==================================================================
    def case_g():
        app.show_view(OSView, "os")
        pump(app)
        om_new = OSModal(app.current_view, on_save=app.current_view.load_data)
        pump(app)
        om_new.ent_placa.insert(0, "OHH-3751")
        om_new.search_vehicle_by_plate()
        om_new.ent_code.insert(0, "FLT-001")
        om_new.ent_qtd.delete(0, "end")
        om_new.ent_qtd.insert(0, "1")
        om_new.add_item()
        assert om_new.save(), "Falha ao criar OS do cenário G"
        os_g_id = om_new.os_id
        om_new._close()
        pump(app)

        om_a = OSModal(app.current_view, os_id=os_g_id, on_save=app.current_view.load_data)
        pump(app)
        om_b = OSModal(app.current_view, os_id=os_g_id, on_save=app.current_view.load_data)
        pump(app)

        # Fatura pela janela A
        om_a.cb_pay_method.set("DINHEIRO")
        om_a.faturar()
        pump(app)
        assert db_one("SELECT status FROM service_orders WHERE id=?", (os_g_id,))["status"] == "Faturada"

        items_before = [dict(r) for r in db_query("SELECT * FROM service_order_items WHERE service_order_id=? ORDER BY id", (os_g_id,))]
        total_before = float(db_one("SELECT total_geral FROM service_orders WHERE id=?", (os_g_id,))["total_geral"])
        toasts_before = len(MOCK_LOG["toasts"])

        # Tenta salvar pela janela B (estado obsoleto)
        om_b.items[0]["quantidade"] = 99.0
        saved_b = om_b.save()
        om_b._close()
        pump(app)

        assert saved_b is False, "Janela B (estado obsoleto) não deveria conseguir salvar OS já faturada!"
        items_after = [dict(r) for r in db_query("SELECT * FROM service_order_items WHERE service_order_id=? ORDER BY id", (os_g_id,))]
        total_after = float(db_one("SELECT total_geral FROM service_orders WHERE id=?", (os_g_id,))["total_geral"])
        assert items_after == items_before and total_after == total_before, "Dados da OS alterados pela janela B!"
        warn_toasts = [t for t in MOCK_LOG["toasts"][toasts_before:] if t["type"] == "warning"]
        assert warn_toasts, "Esperado toast de aviso ao bloquear save() da janela B"
        return f"OS #{os_g_id} faturada na janela A; save() na janela B (estado obsoleto) bloqueado pelo banco com toast."

    run_case("A1", "Cliente João Teste + Veículo OHH-3751", case_a1)
    run_case("A2", "Criar OS com 2 peças + 2 serviços + técnico Marcos", case_a2)
    run_case("A3", "Preencher e salvar Checklist", case_a3)
    run_case("A4", "Estoque inalterado enquanto OS aberta", case_a4)
    run_case("A5/6", "Kanban até Concluída + WhatsApp 'veículo pronto' (1x)", case_a5_a6)
    run_case("A7", "Faturar OS em DINHEIRO (venda, estoque, custo, caixa, comissão, audit)", case_a7)
    run_case("A8", "Pós-ação (PDF, cupom 80mm e WhatsApp)", case_a8)
    run_case("A9", "Pós-venda (HistoryView + aviso de garantia na nova OS)", case_a9)
    run_case("A10", "Integridade final (estoque==movs, sem negativos, totais)", case_a10)
    run_case("B", "Peça sem estoque no faturamento (rollback completo)", case_b)
    run_case("C", "Cliente sem telefone ao concluir OS", case_c)
    run_case("D", "Faturamento a prazo 3x (sem caixa, sem notificação precoce)", case_d)
    run_case("E", "Edição após faturar bloqueada (modo somente leitura + backend)", case_e)
    run_case("F", "Bloqueio de status 'Faturada' fora do faturamento", case_f)
    run_case("G", "Duas janelas da mesma OS (bloqueio por estado do banco)", case_g)

    try:
        app.destroy()
    except Exception:
        pass

    payload = {
        "resolution": f"{width}x{height}",
        "db_path": str(TEST_DB),
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "cases": results,
        "bugs": bugs,
        "mock_summary": {k: len(v) for k, v in MOCK_LOG.items()},
    }
    results_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    failed = [r for r in results if r["status"] != "PASSOU"]
    return len(failed) == 0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--single", action="store_true")
    parser.add_argument("--width", type=int, default=1920)
    parser.add_argument("--height", type=int, default=1080)
    parser.add_argument("--json", type=str, default="fluxo_1080.json")
    args = parser.parse_args()

    if args.single:
        ok = run_fluxo(args.width, args.height, TESTS_DIR / args.json)
        sys.exit(0 if ok else 1)

    print("=== FLUXO BALCÃO: 1920x1080 ===")
    r1 = subprocess.run(
        [sys.executable, str(Path(__file__).resolve()), "--single", "--width", "1920", "--height", "1080", "--json", "fluxo_1080.json"],
        cwd=str(ROOT),
    )
    print("\n=== FLUXO BALCÃO: 1366x768 ===")
    r2 = subprocess.run(
        [sys.executable, str(Path(__file__).resolve()), "--single", "--width", "1366", "--height", "768", "--json", "fluxo_768.json"],
        cwd=str(ROOT),
    )
    if r1.returncode != 0 or r2.returncode != 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
