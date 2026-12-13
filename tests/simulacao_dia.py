"""
Testador E2E "Um Dia na Oficina" — Odair AutoCenter ERP.

Executa o MainWindow real com banco isolado (tests/erp_teste.db), dirige a
interface real por código, captura screenshots via Pillow e gera
tests/relatorio.html.

Uso:
    python tests\\simulacao_dia.py
"""
import argparse
import html
import json
import os
import sqlite3
import subprocess
import sys
import time
import traceback
import webbrowser
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TESTS_DIR = ROOT / "tests"
TEST_DB = (TESTS_DIR / "erp_teste.db").resolve()
REAL_DB = (ROOT / "erp.db").resolve()
XML_PATH = ROOT / "27260542580092007502551100000421951686523560-nfe.xml"

# --- GARANTIA DE ISOLAMENTO DO BANCO (ANTES DE QUALQUER IMPORT DO PROJETO) ---
os.environ["ERP_DB_PATH"] = str(TEST_DB)
os.environ["DB_PATH"] = str(TEST_DB)

if TEST_DB == REAL_DB or TEST_DB.name.lower() == "erp.db":
    print(f"ABORTADO: banco de teste aponta para o banco real: {TEST_DB}")
    sys.exit(2)

print(f"[INFO] Banco de teste isolado: {TEST_DB}")

sys.path.insert(0, str(ROOT))

# --- PREPARAÇÃO DO BANCO LIMPO ---
def reset_test_db():
    for suffix in ("", "-wal", "-shm"):
        p = Path(str(TEST_DB) + suffix)
        if p.exists():
            p.unlink()

    from erp_backend.config import DEFAULTS, DB_PATH as CFG_DB_PATH
    resolved_cfg = Path(DEFAULTS["DB_PATH"]).resolve()
    if resolved_cfg != TEST_DB or resolved_cfg == REAL_DB:
        raise RuntimeError(f"ABORTADO: DEFAULTS['DB_PATH']={resolved_cfg} != {TEST_DB}")
    if Path(CFG_DB_PATH).resolve() != TEST_DB:
        raise RuntimeError(f"ABORTADO: config.DB_PATH={CFG_DB_PATH} != {TEST_DB}")

    from erp_backend.database.init_db import init_db
    from erp_backend.database.migrations_autocenter import run_autocenter_migrations
    from erp_backend.scripts.seed_catalogo_tecnico import run as seed_catalogo_tecnico

    init_db(str(TEST_DB))
    run_autocenter_migrations(db_path=str(TEST_DB))
    seed_catalogo_tecnico(db_path=str(TEST_DB))


# --- MONKEYPATCHES OBRIGATÓRIOS (SEM EFEITOS EXTERNOS REAIS) ---
MOCK_LOG = {
    "whatsapp": [],
    "webbrowser": [],
    "startfile": [],
    "print_raw": [],
    "messagebox": [],
}
DIALOG_INPUT_QUEUE = []
FILEDIALOG_PATH = str(XML_PATH)


def install_monkeypatches():
    import tkinter.messagebox as mb
    import tkinter.filedialog as fd
    import customtkinter as ctk
    from erp_backend.services import whatsapp_service, printer_service

    def _mock_whatsapp(phone_digits, msg):
        MOCK_LOG["whatsapp"].append({"phone": phone_digits, "msg": msg[:120]})

    def _mock_browser(url, *a, **kw):
        MOCK_LOG["webbrowser"].append(url)
        return True

    def _mock_startfile(path, *a, **kw):
        MOCK_LOG["startfile"].append(str(path))

    def _mock_print_raw(text, printer_name=None):
        MOCK_LOG["print_raw"].append({"printer": printer_name, "len": len(str(text))})
        return True

    whatsapp_service._dispatch_whatsapp_message = _mock_whatsapp
    webbrowser.open = _mock_browser
    os.startfile = _mock_startfile
    printer_service.print_raw_text = _mock_print_raw

    def _wrap_mb(kind, ret):
        def _fn(title="", message="", **kw):
            MOCK_LOG["messagebox"].append({"kind": kind, "title": str(title), "msg": str(message)})
            # Evita bloquear em VehicleModal.get_input() no prompt pós-cadastro de cliente
            if kind == "yesno" and "veículo" in str(message).lower():
                return False
            return ret
        return _fn

    mb.showinfo = _wrap_mb("info", "ok")
    mb.showwarning = _wrap_mb("warning", "ok")
    mb.showerror = _wrap_mb("error", "ok")
    mb.askyesno = _wrap_mb("yesno", True)
    mb.askokcancel = _wrap_mb("okcancel", True)
    fd.askopenfilename = lambda **kw: FILEDIALOG_PATH
    fd.asksaveasfilename = lambda **kw: str(TESTS_DIR / "os_sim_teste.pdf")

    class _MockInputDialog:
        def __init__(self, text="", title="", **kw):
            self._text = text
            self._title = title

        def get_input(self):
            if DIALOG_INPUT_QUEUE:
                return DIALOG_INPUT_QUEUE.pop(0)
            return "3"

    ctk.CTkInputDialog = _MockInputDialog


# --- HELPERS DE UI E CAPTURA ---
def pump(app, ms=180):
    end = time.perf_counter() + (ms / 1000.0)
    while time.perf_counter() < end:
        try:
            app.update()
        except Exception:
            break
        time.sleep(0.015)


def capture_window(app, out_path: Path, target_win=None):
    from PIL import ImageGrab
    win = target_win if (target_win is not None and target_win.winfo_exists()) else app
    try:
        win.lift()
        app.update_idletasks()
        app.update()
        time.sleep(0.08)
        x = max(0, app.winfo_rootx())
        y = max(0, app.winfo_rooty())
        w = max(100, app.winfo_width())
        h = max(100, app.winfo_height())
        # Se houver modal aberto fora dos limites do app, expande bbox
        if target_win is not None and target_win.winfo_exists():
            mx, my = max(0, target_win.winfo_rootx()), max(0, target_win.winfo_rooty())
            mw, mh = target_win.winfo_width(), target_win.winfo_height()
            x1 = min(x, mx)
            y1 = min(y, my)
            x2 = max(x + w, mx + mw)
            y2 = max(y + h, my + mh)
            bbox = (x1, y1, x2, y2)
        else:
            bbox = (x, y, x + w, y + h)
        img = ImageGrab.grab(bbox=bbox, all_screens=True)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        img.save(out_path)
        return str(out_path)
    except Exception as exc:
        print(f"[WARN] Falha ao capturar print {out_path.name}: {exc}")
        return None


def find_toplevels(app):
    return [w for w in app.winfo_children() if w.winfo_class() == "Toplevel" and w.winfo_exists()]


def close_all_toplevels(app):
    for w in list(app.winfo_children()):
        if w.winfo_class() == "Toplevel":
            try:
                w.destroy()
            except Exception:
                pass
    pump(app, 60)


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


def run_simulation(width: int, height: int, screenshots_dir: Path, results_json: Path):
    reset_test_db()
    install_monkeypatches()
    no_shots = os.environ.get("ERP_NO_SHOTS", "0") == "1"

    import customtkinter as ctk
    from erp_backend.utils.db import fetchone
    from erp_frontend.session import set_current_user
    from erp_frontend.main_window import (
        MainWindow,
        DashboardView,
        PDVView,
        NFeView,
        ProductsView,
        CustomersView,
        ServicesView,
        UsersView,
        OSView,
        OSBoardView,
        QuotesView,
        CatalogoTecnicoView,
        ScheduleView,
        ReportsView,
        MaintenanceAlertsView,
        HistoryView,
        AccountsReceivableView,
        AccountsPayableView,
        PrinterView,
    )
    from erp_frontend.modals.user_modal import UserModal
    from erp_frontend.products_view import ProductModal
    from erp_frontend.services_view import ServiceModal
    from erp_frontend.customer_modal import CustomerModal
    from erp_frontend.modals.vehicle_modal import VehicleModal
    from erp_frontend.modals.quote_modal import QuoteModal
    from erp_frontend.os_view import OSModal
    from erp_frontend.modals.checklist_modal import ChecklistModal
    from erp_frontend.os_post_action_modal import OSPostActionModal
    from erp_frontend.modals.notification_center_modal import NotificationCenterModal
    from erp_backend.services import cash_service, maintenance_service, notification_service, quote_service, vehicle_service

    # Auto-login admin (mesmo fluxo do start.py)
    admin = fetchone("SELECT * FROM users WHERE username = 'admin'")
    if admin:
        set_current_user(dict(admin))

    screenshots_dir.mkdir(parents=True, exist_ok=True)
    for old_png in screenshots_dir.glob("*.png"):
        old_png.unlink()

    t_app0 = time.perf_counter()
    app = MainWindow()
    app.geometry(f"{width}x{height}+0+0")
    app.update_idletasks()
    app.update()
    if not no_shots:
        pump(app, 300)
    app_open_ms = (time.perf_counter() - t_app0) * 1000.0

    steps_report = []
    bugs_found = []
    visual_notes = []
    shot_idx = 0

    def snap(slug: str, modal=None):
        nonlocal shot_idx
        shot_idx += 1
        fname = f"{shot_idx:02d}_{slug}.png"
        if no_shots:
            return fname
        path = screenshots_dir / fname
        capture_window(app, path, target_win=modal)
        return fname

    def log_bug(screen, action, error, severity="MEDIA"):
        bugs_found.append({
            "screen": screen,
            "action": action,
            "error": str(error),
            "severity": severity,
        })

    def run_step(step_num: int, title: str, fn):
        t0 = time.perf_counter()
        shots = []
        status = "PASSOU"
        details = ""
        tb = ""
        try:
            details, shots = fn(snap)
        except AssertionError as exc:
            status = "FALHOU"
            tb = traceback.format_exc()
            details = f"Assertion falhou: {exc}"
            shots.append(snap(f"step{step_num:02d}_falha"))
            log_bug(title, "Verificação", str(exc), "ALTA")
        except Exception as exc:
            status = "FALHOU"
            tb = traceback.format_exc()
            details = f"Exceção: {exc}"
            shots.append(snap(f"step{step_num:02d}_erro"))
            log_bug(title, "Execução", str(exc), "ALTA")
        finally:
            close_all_toplevels(app)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        steps_report.append({
            "step": step_num,
            "title": title,
            "status": status,
            "details": details,
            "traceback": tb,
            "elapsed_ms": round(elapsed_ms, 1),
            "screenshots": shots,
        })
        print(f"[{status:7s}] Passo {step_num:02d} ({elapsed_ms:7.1f} ms): {title} -> {details}")

    # Estado compartilhado entre passos
    ctx = {
        "marcos_id": None,
        "cliente_id": None,
        "vehicle_id": None,
        "quote_id": None,
        "os_id": None,
        "belt_sku": None,
        "filter_sku": None,
        "service_sku": "SRV-CORREIA",
        "timings": {"MainWindow_init_ms": round(app_open_ms, 1)},
    }

    def timed_show(view_cls, key):
        t0 = time.perf_counter()
        app.show_view(view_cls, key)
        if no_shots:
            app.update_idletasks()
            app.update()
        else:
            pump(app, 200)
        ms = (time.perf_counter() - t0) * 1000.0
        ctx["timings"][f"show_view:{key}"] = round(ms, 1)
        return app.current_view, ms

    # ------------------------------------------------------------------
    # PASSO 1: Dashboard vazio e sidebar recolhida/expandida
    # ------------------------------------------------------------------
    def step_01(snap):
        shots = []
        v, ms = timed_show(DashboardView, "dashboard")
        shots.append(snap("01_dashboard_vazio_expandido"))
        app._toggle_sidebar()
        pump(app, 180)
        shots.append(snap("01_dashboard_sidebar_recolhida"))
        app._toggle_sidebar()
        pump(app, 180)
        assert not app._sidebar_collapsed, "Sidebar não re-expandiu"
        return f"Dashboard vazio aberto em {ms:.1f}ms; sidebar recolhida e re-expandida.", shots

    run_step(1, "Dashboard vazio e sidebar recolhida/expandida", step_01)

    # ------------------------------------------------------------------
    # PASSO 2: Cadastrar usuários (Marcos 40% e Carla caixa)
    # ------------------------------------------------------------------
    def step_02(snap):
        shots = []
        v, ms = timed_show(UsersView, "users")
        shots.append(snap("02_usuarios_antes"))

        # Mecânico Marcos (40%)
        t0 = time.perf_counter()
        m1 = UserModal(v, on_save=v.load_data)
        if no_shots:
            app.update_idletasks(); app.update()
        else:
            pump(app, 180)
        ctx["timings"]["UserModal_open_ms"] = round((time.perf_counter() - t0) * 1000.0, 1)
        m1.ent_username.insert(0, "Marcos")
        m1.cb_profile.set("mecanico")
        m1.on_profile_change("mecanico")
        m1.ent_commission.delete(0, "end")
        m1.ent_commission.insert(0, "40")
        pump(app, 100)
        shots.append(snap("02_modal_usuario_marcos", modal=m1))
        m1.save()
        pump(app, 220)

        # Caixa Carla
        m2 = UserModal(v, on_save=v.load_data)
        pump(app, 150)
        m2.ent_username.insert(0, "Carla")
        m2.cb_profile.set("caixa")
        m2.on_profile_change("caixa")
        m2.ent_commission.delete(0, "end")
        m2.ent_commission.insert(0, "0")
        m2.ent_password.insert(0, "caixa123")
        m2.save()
        pump(app, 220)

        shots.append(snap("02_usuarios_depois"))
        marcos = db_one("SELECT * FROM users WHERE username = 'Marcos'")
        carla = db_one("SELECT * FROM users WHERE username = 'Carla'")
        assert marcos is not None and abs(float(marcos["commission_rate"]) - 0.40) < 1e-6, "Marcos não salvo com 40%"
        assert carla is not None and carla["profile"] == "caixa", "Carla caixa não salva"
        ctx["marcos_id"] = marcos["id"]
        return f"Usuários Marcos (id={marcos['id']}, 40%) e Carla (caixa) cadastrados.", shots

    run_step(2, "Cadastrar usuários (Mecânico Marcos 40% e Caixa)", step_02)

    # ------------------------------------------------------------------
    # PASSO 3: Importar NF-e real Brautoparts + teste duplicada
    # ------------------------------------------------------------------
    def step_03(snap):
        shots = []
        assert XML_PATH.exists(), f"XML não encontrado: {XML_PATH}"
        v, ms = timed_show(NFeView, "nfe")
        shots.append(snap("03_nfe_antes"))

        v.select_file()
        pump(app, 250)
        shots.append(snap("03_nfe_validada"))

        v.run_simulation()
        pump(app, 200)
        shots.append(snap("03_nfe_simulada"))

        v.import_nfe()
        pump(app, 300)
        shots.append(snap("03_nfe_importada"))

        prods = db_query("SELECT * FROM products WHERE COALESCE(is_servico, 0) = 0")
        assert len(prods) >= 5, f"Esperado >=5 produtos da NF-e, achou {len(prods)}"
        zero_price = [p["nome"] for p in prods if (p["preco_venda"] or 0) <= 0]
        assert not zero_price, f"Produtos com preço de venda 0: {zero_price}"

        for p in prods:
            if "CORREIA" in (p["nome"] or "").upper():
                ctx["belt_sku"] = p["sku"]
            if "PSL55" in (p["nome"] or "").upper() or "FILTRO" in (p["nome"] or "").upper():
                if not ctx["filter_sku"]:
                    ctx["filter_sku"] = p["sku"]

        # Conta a pagar gerada
        payables = db_query("SELECT * FROM accounts_payable")
        assert len(payables) >= 1, "Nenhuma conta a pagar gerada pela NF-e"
        due_dates = [r["due_date"] for r in payables]
        has_due = any("2026-07-08" in str(d) for d in due_dates)
        if not has_due:
            log_bug("NF-e", "Vencimento duplicata", f"Esperado 2026-07-08, encontrado: {due_dates}", "MEDIA")

        # Reimportação duplicada
        stock_before = {p["id"]: p["estoque_atual"] for p in db_query("SELECT id, estoque_atual FROM products")}
        v.select_file()
        pump(app, 200)
        v.import_nfe()
        pump(app, 250)
        stock_after = {p["id"]: p["estoque_atual"] for p in db_query("SELECT id, estoque_atual FROM products")}
        assert stock_before == stock_after, "NF-e duplicada alterou estoque!"

        return (
            f"NF-e importada: {len(prods)} produtos, todos com preco_venda>0, "
            f"{len(payables)} conta(s) a pagar (venc={due_dates}), duplicata bloqueada.",
            shots,
        )

    run_step(3, "Importar NF-e real (validar, simular, importar e duplicata)", step_03)

    # ------------------------------------------------------------------
    # PASSO 4: Produtos (buscar, editar) + Serviços (Troca de correia)
    # ------------------------------------------------------------------
    def step_04(snap):
        shots = []
        v, ms = timed_show(ProductsView, "products")
        shots.append(snap("04_produtos_lista"))

        # Buscar
        v.search_entry.insert(0, "CORREIA")
        v.load_data()
        pump(app, 180)
        shots.append(snap("04_produtos_busca"))
        v.search_entry.delete(0, "end")
        v.load_data()
        pump(app, 150)

        # Editar primeiro produto (ajustar preço e estoque mínimo)
        first_prod = db_one("SELECT * FROM products WHERE COALESCE(is_servico,0)=0 ORDER BY id ASC LIMIT 1")
        assert first_prod is not None, "Sem produto para editar"
        t0 = time.perf_counter()
        pm = ProductModal(v, product_id=first_prod["id"], on_save=v.load_data)
        if no_shots:
            app.update_idletasks(); app.update()
        else:
            pump(app, 200)
        ctx["timings"]["ProductModal_open_ms"] = round((time.perf_counter() - t0) * 1000.0, 1)
        pm.ent_preco.delete(0, "end")
        pm.ent_preco.insert(0, "119,90")
        pm.ent_min_stock.delete(0, "end")
        pm.ent_min_stock.insert(0, "5")
        shots.append(snap("04_modal_editar_produto", modal=pm))
        pm.save()
        pump(app, 220)
        updated = db_one("SELECT preco_venda, estoque_minimo, ncm FROM products WHERE id = ?", (first_prod["id"],))
        assert abs(float(updated["preco_venda"]) - 119.90) < 0.01, "Preço não atualizado"
        assert float(updated["estoque_minimo"]) == 5.0, "Estoque mínimo não atualizado"

        # Cadastrar serviço "Troca de correia"
        sv, _ = timed_show(ServicesView, "services")
        sm = ServiceModal(sv, on_save=sv.load_data)
        pump(app, 180)
        sm.ent_name.insert(0, "Troca de correia")
        sm.ent_sku.insert(0, ctx["service_sku"])
        sm.ent_price.insert(0, "120,00")
        sm.ent_description.insert(0, "Mão de obra troca de correia")
        shots.append(snap("04_modal_servico", modal=sm))
        sm.save()
        pump(app, 220)
        shots.append(snap("04_servicos_depois"))

        srv = db_one("SELECT * FROM products WHERE sku = ? AND is_servico = 1", (ctx["service_sku"],))
        assert srv is not None, "Serviço 'Troca de correia' não encontrado no banco"
        return f"Produto #{first_prod['id']} editado (R$ 119,90, mín=5) e serviço '{srv['nome']}' criado.", shots

    run_step(4, "Produtos (busca, edição) e Serviço 'Troca de correia'", step_04)

    # ------------------------------------------------------------------
    # PASSO 5: Cliente João Batista da Silva + Veículo QXR4F21
    # ------------------------------------------------------------------
    def step_05(snap):
        shots = []
        t_s0 = time.perf_counter()
        v, ms = timed_show(CustomersView, "customers")
        t_view = (time.perf_counter() - t_s0) * 1000.0
        shots.append(snap("05_clientes_antes"))

        t0 = time.perf_counter()
        cm = CustomerModal(v, on_save=v.load_data)
        if no_shots:
            app.update_idletasks(); app.update()
        else:
            pump(app, 200)
        t_cm_open = (time.perf_counter() - t0) * 1000.0
        ctx["timings"]["CustomerModal_open_ms"] = round(t_cm_open, 1)

        cm.nome_entry.insert(0, "João Batista da Silva")
        cm.cpf_cnpj_entry.insert(0, "52998224725")
        cm.telefone_entry.insert(0, "82999123456")
        cm.email_entry.insert(0, "joao@teste.com")
        cm.rua_entry.insert(0, "Rua das Flores, 120")
        cm.cidade_entry.insert(0, "Flexeiras - AL")
        shots.append(snap("05_modal_cliente", modal=cm))
        t_cs = time.perf_counter()
        cm.save_customer()
        pump(app, 220)
        t_cm_save = (time.perf_counter() - t_cs) * 1000.0
        shots.append(snap("05_clientes_depois"))

        cli = db_one("SELECT * FROM customers WHERE nome_razao_social LIKE '%João Batista%'")
        assert cli is not None, "Cliente João Batista não salvo"
        ctx["cliente_id"] = cli["id"]

        # Veículo OHH-3751 (Chevrolet Onix 2024 Prata, KM 6767)
        t0 = time.perf_counter()
        vm = VehicleModal(v, customer_id=cli["id"])
        if no_shots:
            app.update_idletasks()
            app.update()
        else:
            pump(app, 200)
        t_vm_open = (time.perf_counter() - t0) * 1000.0
        ctx["timings"]["VehicleModal_open_ms"] = round(t_vm_open, 1)
        vm.plate_entry.insert(0, "OHH-3751")
        vm.brand_entry.set("Chevrolet")
        vm.model_entry.insert(0, "Onix")
        vm.year_entry.insert(0, "2024")
        vm.color_entry.insert(0, "Prata")
        vm.km_entry.insert(0, "6767")
        shots.append(snap("05_modal_veiculo", modal=vm))
        t_vs = time.perf_counter()
        vm._save()
        pump(app, 60 if no_shots else 220)
        t_vm_save = (time.perf_counter() - t_vs) * 1000.0

        veh = db_one("SELECT * FROM vehicles WHERE plate = 'OHH-3751'")
        assert veh is not None, "Veículo OHH-3751 não salvo"
        assert int(veh["current_km"] or 0) == 6767, f"KM não salvo: {veh['current_km']}"
        ctx["vehicle_id"] = veh["id"]
        sub_t = (
            f"view={t_view:.0f}ms, cm_open={t_cm_open:.0f}ms, cm_save={t_cm_save:.0f}ms, "
            f"vm_open={t_vm_open:.0f}ms, vm_save={t_vm_save:.0f}ms"
        )
        ctx["timings"]["Step05_breakdown"] = sub_t
        return f"Cliente #{cli['id']} e veículo OHH-3751 (Chevrolet Onix 2024 Prata, 6767 km) cadastrados. ({sub_t})", shots

    run_step(5, "Cadastrar Cliente João Batista e Veículo OHH-3751", step_05)

    # ------------------------------------------------------------------
    # PASSO 6: Orçamento -> salvar -> converter em O.S.
    # ------------------------------------------------------------------
    def step_06(snap):
        shots = []
        v, ms = timed_show(QuotesView, "quotes")
        shots.append(snap("06_orcamentos_antes"))

        t0 = time.perf_counter()
        qm = QuoteModal(v, on_save=v.load_data)
        if no_shots:
            app.update_idletasks(); app.update()
        else:
            pump(app, 200)
        ctx["timings"]["QuoteModal_open_ms"] = round((time.perf_counter() - t0) * 1000.0, 1)
        qm.ent_placa.insert(0, "OHH-3751")
        qm.search_vehicle_by_plate()
        pump(app, 120)

        # Adicionar correia + serviço
        for sku in (ctx["belt_sku"], ctx["service_sku"]):
            if sku:
                qm.ent_code.delete(0, "end")
                qm.ent_code.insert(0, sku)
                qm.ent_qtd.delete(0, "end")
                qm.ent_qtd.insert(0, "1")
                qm.add_item()
                pump(app, 80)

        shots.append(snap("06_modal_orcamento", modal=qm))
        qm.save()
        pump(app, 220)
        shots.append(snap("06_orcamentos_lista"))

        q = db_one("SELECT * FROM quotes ORDER BY id DESC LIMIT 1")
        assert q is not None, "Orçamento não salvo"
        ctx["quote_id"] = q["id"]

        # Selecionar na tabela e converter em OS
        v.table.selection_set(str(q["id"]))
        v.convert_to_os()
        pump(app, 220)
        shots.append(snap("06_orcamento_convertido"))

        os_row = db_one("SELECT * FROM service_orders ORDER BY id DESC LIMIT 1")
        assert os_row is not None, "OS não criada a partir do orçamento"
        ctx["os_id"] = os_row["id"]
        return f"Orçamento #{q['id']} criado e convertido em O.S. #{os_row['id']}.", shots

    run_step(6, "Criar Orçamento e converter em Ordem de Serviço", step_06)

    # ------------------------------------------------------------------
    # PASSO 7: Abrir O.S., técnico, checklist, +1 peça, salvar, Kanban
    # ------------------------------------------------------------------
    def step_07(snap):
        shots = []
        v, ms = timed_show(OSView, "os")
        shots.append(snap("07_os_lista"))

        t0 = time.perf_counter()
        om = OSModal(v, os_id=ctx["os_id"], on_save=v.load_data)
        if no_shots:
            app.update_idletasks(); app.update()
        else:
            pump(app, 220)
        ctx["timings"]["OSModal_open_ms"] = round((time.perf_counter() - t0) * 1000.0, 1)

        # Agendar para aparecer na Agenda (Passo 14) + relato
        today_br = datetime.now().strftime("%d/%m/%Y")
        om.ent_schedule_date.delete(0, "end")
        om.ent_schedule_date.insert(0, today_br)
        om.ent_schedule_time.delete(0, "end")
        om.ent_schedule_time.insert(0, "14:00")
        om.txt_desc.delete("1.0", "end")
        om.txt_desc.insert("1.0", "Barulho na correia do alternador e revisão básica.")

        # Atribuir técnico Marcos aos itens existentes
        for it in om.items:
            it["technician_id"] = ctx["marcos_id"]
            it["technician_name"] = "Marcos"

        # Adicionar mais uma peça pelo código (filtro)
        if ctx["filter_sku"]:
            if hasattr(om, "cb_technician"):
                om.cb_technician.set("Marcos")
            om.ent_code.delete(0, "end")
            om.ent_code.insert(0, ctx["filter_sku"])
            om.ent_qtd.delete(0, "end")
            om.ent_qtd.insert(0, "1")
            om.add_item()
            pump(app, 100)

        om.refresh_items()
        shots.append(snap("07_modal_os_editada", modal=om))
        assert om.save(), "OSModal.save() retornou False"
        pump(app, 180)

        # Checklist de entrada
        cm = ChecklistModal(om, ctx["os_id"])
        pump(app, 180)
        cm.cb_fuel.set("3/4")
        cm.var_estepe.set(1)
        cm.var_macaco.set(1)
        cm.txt_avarias.insert("1.0", "Pequeno risco para-choque dianteiro")
        shots.append(snap("07_modal_checklist", modal=cm))
        cm.save()
        pump(app, 180)
        om._close()
        pump(app, 180)

        # Quadro de OS (Kanban) -> mover de Aberta para Em Andamento
        bv, _ = timed_show(OSBoardView, "board")
        shots.append(snap("07_kanban_antes"))
        bv.handle_drop(ctx["os_id"], "Em Andamento")
        pump(app, 220)
        shots.append(snap("07_kanban_depois"))

        os_st = db_one("SELECT status FROM service_orders WHERE id = ?", (ctx["os_id"],))
        assert os_st and os_st["status"] == "Em Andamento", f"Status Kanban esperado Em Andamento, veio {os_st}"
        return f"O.S. #{ctx['os_id']} editada (técnico Marcos + checklist + peça extra) e movida no Kanban.", shots

    run_step(7, "Ordem de Serviço (técnico, checklist, peça extra) e Kanban", step_07)

    # ------------------------------------------------------------------
    # PASSO 8: Faturar O.S. a prazo (3 parcelas) + post-ação sem efeitos reais
    # ------------------------------------------------------------------
    def step_08(snap):
        shots = []
        v, _ = timed_show(OSView, "os")
        om = OSModal(v, os_id=ctx["os_id"], on_save=v.load_data)
        pump(app, 220)

        # Snapshot de estoque antes de faturar
        stock_before_os = {
            r["id"]: float(r["estoque_atual"])
            for r in db_query("SELECT id, estoque_atual FROM products WHERE COALESCE(is_servico,0)=0")
        }
        os_part_items = db_query(
            "SELECT soi.product_id, SUM(soi.quantidade) as q "
            "FROM service_order_items soi JOIN products p ON p.id = soi.product_id "
            "WHERE soi.service_order_id = ? AND COALESCE(p.is_servico,0)=0 GROUP BY soi.product_id",
            (ctx["os_id"],),
        )

        om.cb_pay_method.set("A PRAZO")
        DIALOG_INPUT_QUEUE.append("3")
        shots.append(snap("08_os_antes_faturar", modal=om))
        om.faturar()
        pump(app, 300)

        os_row = db_one("SELECT status, total_geral, total_servicos FROM service_orders WHERE id = ?", (ctx["os_id"],))
        assert os_row and os_row["status"] == "Faturada", f"OS não faturada: {dict(os_row) if os_row else None}"

        # Conferir que o estoque das peças da OS baixou
        stock_after_os = {
            r["id"]: float(r["estoque_atual"])
            for r in db_query("SELECT id, estoque_atual FROM products WHERE COALESCE(is_servico,0)=0")
        }
        for pit in os_part_items:
            pid = pit["product_id"]
            expected_stk = stock_before_os[pid] - float(pit["q"])
            assert abs(stock_after_os[pid] - expected_stk) < 1e-4, (
                f"Estoque produto #{pid} não baixou corretamente: antes={stock_before_os[pid]}, "
                f"depois={stock_after_os[pid]}, esperado={expected_stk}"
            )

        # Conferir parcelas em Contas a Receber
        ar_rows = db_query("SELECT * FROM accounts_receivable WHERE customer_id = ?", (ctx["cliente_id"],))
        assert len(ar_rows) == 3, f"Esperado 3 parcelas no crediário, achou {len(ar_rows)}"
        ar_sum = round(sum(float(r["amount"]) for r in ar_rows), 2)
        assert abs(ar_sum - round(float(os_row["total_geral"]), 2)) <= 0.02, (
            f"Soma parcelas ({ar_sum}) != total OS ({os_row['total_geral']})"
        )

        # Conferir comissão do mecânico em Contas a Pagar
        expected_comm = round(float(os_row["total_servicos"]) * 0.40, 2)
        comm_rows = db_query(
            "SELECT * FROM accounts_payable WHERE installment_number LIKE ?",
            (f"COMISSAO-OS-{ctx['os_id']}-%",),
        )
        assert len(comm_rows) >= 1, "Comissão do mecânico não gerada em Contas a Pagar"
        actual_comm = round(float(comm_rows[0]["amount"]), 2)
        assert abs(actual_comm - expected_comm) <= 0.02, f"Comissão esperada {expected_comm}, encontrada {actual_comm}"

        # Modal Pós-Ação (PDF / WhatsApp / 80mm sem efeitos reais)
        os_data_full = {
            "id": ctx["os_id"],
            "placa": "OHH-3751",
            "veiculo": "Chevrolet Onix",
            "status": "Faturada",
            "telefone": "82999123456",
            "total_pecas": float(os_row["total_geral"]) - float(os_row["total_servicos"]),
            "total_servicos": float(os_row["total_servicos"]),
            "total_geral": float(os_row["total_geral"]),
        }
        os_items_rows = [
            dict(r)
            for r in db_query(
                "SELECT soi.*, p.nome FROM service_order_items soi "
                "JOIN products p ON p.id = soi.product_id WHERE soi.service_order_id = ?",
                (ctx["os_id"],),
            )
        ]
        pam = OSPostActionModal(v, os_data_full, os_items_rows)
        pump(app, 60 if no_shots else 180)
        shots.append(snap("08_os_post_action", modal=pam))
        DIALOG_INPUT_QUEUE.append("82999123456")
        pam.send_whatsapp()
        pam.print_80mm()
        pam.generate_pdf()
        pump(app, 150)
        pam._close()
        pump(app, 150)
        shots.append(snap("08_os_lista_faturada"))

        return (
            f"O.S. #{ctx['os_id']} faturada a prazo (3x, soma R$ {ar_sum:.2f}), "
            f"comissão Marcos R$ {actual_comm:.2f} gerada, pós-ação executada sem efeitos reais.",
            shots,
        )

    run_step(8, "Faturar O.S. a prazo (3x) + comissão + pós-ação", step_08)

    # ------------------------------------------------------------------
    # PASSO 9: PDV (2*, F3 desconto, dinheiro/troco, PIX, crédito parcelado, sem estoque)
    # ------------------------------------------------------------------
    def step_09(snap):
        shots = []
        v, ms = timed_show(PDVView, "pdv")
        shots.append(snap("09_pdv_vazio"))

        # Produto com estoque >= 3 para testar 2* + vendas
        p_stock = db_one(
            "SELECT * FROM products WHERE COALESCE(is_servico,0)=0 AND estoque_atual >= 2 ORDER BY estoque_atual DESC LIMIT 1"
        )
        assert p_stock is not None, "Nenhum produto com estoque >= 2 para PDV"

        # 1) Ler com 2*SKU
        v.scanner.entry.delete(0, "end")
        v.scanner.entry.insert(0, f"2*{p_stock['sku']}")
        v.add_product_from_scanner(f"2*{p_stock['sku']}")
        pump(app, 150)
        assert len(v.cart) == 1 and float(v.cart[0]["quantidade"]) == 2.0, "Prefixo 2* não aplicou quantidade 2"

        # Desconto no item via F3 (DiscountModal - usa wait_window, então preenche via after)
        v.select_item(0)
        pump(app, 80)

        def _drive_discount():
            tops_d = find_toplevels(app)
            if tops_d:
                dm = tops_d[-1]
                dm.ent_value.delete(0, "end")
                dm.ent_value.insert(0, "5.00")
                dm.on_value_change()
                pump(app, 80)
                shots.append(snap("09_pdv_desconto_item", modal=dm))
                dm.apply()

        app.after(220, _drive_discount)
        v.apply_item_discount()
        pump(app, 180)
        shots.append(snap("09_pdv_carrinho"))

        # Pagamento em DINHEIRO com desconto total e troco
        t0 = time.perf_counter()
        v.finalize_sale()
        if no_shots:
            app.update_idletasks(); app.update()
        else:
            pump(app, 220)
        ctx["timings"]["PaymentModal_open_ms"] = round((time.perf_counter() - t0) * 1000.0, 1)
        tops = find_toplevels(app)
        assert tops, "PaymentModal não abriu"
        pm = tops[-1]
        pm.ent_desconto.delete(0, "end")
        pm.ent_desconto.insert(0, "2.00")
        pm.ent_recebido.delete(0, "end")
        pm.ent_recebido.insert(0, "500.00")
        pm.update_total_display()
        if hasattr(pm, "print_receipt_var"):
            pm.print_receipt_var.set(False)
        shots.append(snap("09_pdv_checkout_dinheiro", modal=pm))
        assert "Troco" in pm.lbl_troco.cget("text"), f"Troco não calculado: {pm.lbl_troco.cget('text')}"
        pm.confirm()
        pump(app, 250)

        # 2) Venda em PIX
        p2 = db_one(
            "SELECT * FROM products WHERE COALESCE(is_servico,0)=0 AND estoque_atual >= 1 ORDER BY estoque_atual DESC LIMIT 1"
        )
        assert p2 is not None, "Sem produto para venda PIX"
        v.add_product_from_scanner(p2["sku"])
        pump(app, 120)
        v.finalize_sale()
        pump(app, 200)
        pm2 = find_toplevels(app)[-1]
        pm2.set_payment_method("PIX")
        if hasattr(pm2, "print_receipt_var"):
            pm2.print_receipt_var.set(False)
        shots.append(snap("09_pdv_checkout_pix", modal=pm2))
        pm2.confirm()
        pump(app, 250)

        # 3) Venda em CARTÃO DE CRÉDITO parcelado (6x, acima de 3x incide juros de 0.58%/parcela)
        p3 = db_one(
            "SELECT * FROM products WHERE COALESCE(is_servico,0)=0 AND estoque_atual >= 1 ORDER BY estoque_atual DESC LIMIT 1"
        )
        credit_checked = False
        if p3:
            v.add_product_from_scanner(p3["sku"])
            pump(app, 120)
            v.finalize_sale()
            pump(app, 200)
            pm3 = find_toplevels(app)[-1]
            pm3.set_payment_method("CARTÃO DE CRÉDITO")
            vals_cr = list(pm3.cb_credit_installments.cget("values"))
            opt_6x = next((x for x in vals_cr if str(x).startswith("6x")), None)
            if opt_6x:
                pm3.cb_credit_installments.set(opt_6x)
                pm3.on_credit_select(opt_6x)
            if hasattr(pm3, "print_receipt_var"):
                pm3.print_receipt_var.set(False)
            shots.append(snap("09_pdv_checkout_credito", modal=pm3))
            pm3.confirm()
            pump(app, 250)
            last_cr = db_one("SELECT total, forma_pagamento FROM sales ORDER BY id DESC LIMIT 1")
            assert last_cr and float(last_cr["total"]) > float(p3["preco_venda"]), (
                f"Juros do cartão parcelado (6x) não aplicados: total={last_cr['total']} vs base={p3['preco_venda']}"
            )
            credit_checked = True

        # 4) Venda em CREDIÁRIO com cliente vinculado (via CustomerSearchModal agendado por after)
        p4 = db_one(
            "SELECT * FROM products WHERE COALESCE(is_servico,0)=0 AND estoque_atual >= 1 ORDER BY estoque_atual DESC LIMIT 1"
        )
        crediario_checked = False
        if p4 and ctx["cliente_id"]:
            ar_before_pdv = db_one("SELECT COUNT(*) as c FROM accounts_receivable")["c"]
            v.add_product_from_scanner(p4["sku"])
            pump(app, 120)
            v.finalize_sale()
            pump(app, 200)
            pm_cred = find_toplevels(app)[-1]
            pm_cred.set_payment_method("CREDIÁRIO")
            pm_cred.ent_installments.delete(0, "end")
            pm_cred.ent_installments.insert(0, "2")

            def _pick_customer():
                cands = [w for w in pm_cred.winfo_children() if w.winfo_class() == "Toplevel" and w.winfo_exists()]
                if not cands:
                    cands = [w for w in find_toplevels(app) if w != pm_cred]
                if cands:
                    csm = cands[-1]
                    if hasattr(csm, "listbox") and csm.listbox.size() > 0:
                        csm.listbox.selection_set(0)
                        csm._confirm()

            app.after(300, _pick_customer)
            pm_cred.select_customer_for_credit()
            pump(app, 200)
            if hasattr(pm_cred, "print_receipt_var"):
                pm_cred.print_receipt_var.set(False)
            shots.append(snap("09_pdv_checkout_crediario", modal=pm_cred))
            pm_cred.confirm()
            pump(app, 250)
            ar_after_pdv = db_one("SELECT COUNT(*) as c FROM accounts_receivable")["c"]
            assert ar_after_pdv == ar_before_pdv + 2, (
                f"Esperado +2 parcelas no crediário PDV, antes={ar_before_pdv}, depois={ar_after_pdv}"
            )
            crediario_checked = True

        # 5) Tentar vender produto sem estoque (deve bloquear)
        conn = sqlite3.connect(str(TEST_DB))
        conn.execute(
            "INSERT INTO products (sku, nome, preco_venda, custo, estoque_atual, estoque_minimo, is_servico) "
            "VALUES ('ZERO-001', 'PECA SEM ESTOQUE TESTE', 50.0, 25.0, 0, 2, 0)"
        )
        conn.commit()
        conn.close()
        v.add_product_from_scanner("ZERO-001")
        pump(app, 150)
        blocked = True
        if v.cart:
            sales_before = db_one("SELECT COUNT(*) as c FROM sales")["c"]
            v.finalize_sale()
            pump(app, 180)
            if find_toplevels(app):
                pm4 = find_toplevels(app)[-1]
                if hasattr(pm4, "print_receipt_var"):
                    pm4.print_receipt_var.set(False)
                pm4.confirm()
                pump(app, 200)
                close_all_toplevels(app)
            sales_after = db_one("SELECT COUNT(*) as c FROM sales")["c"]
            blocked = (sales_after == sales_before)
            v.clear_sale(force=True)
            pump(app, 100)
        assert blocked, "Produto sem estoque conseguiu ser vendido!"
        shots.append(snap("09_pdv_final"))

        return (
            f"PDV validado: 2*SKU, desconto F3, Dinheiro+troco, PIX, "
            f"Crédito 3x (juros={'OK' if credit_checked else 'N/A'}), "
            f"Crediário 2x c/ cliente ({'OK' if crediario_checked else 'N/A'}) e bloqueio sem estoque.",
            shots,
        )

    run_step(9, "PDV (2*, F3, Dinheiro/troco, PIX, Crédito parcelado, sem estoque)", step_09)

    # ------------------------------------------------------------------
    # PASSO 10: Abrir/fechar caixa e conferir sessões e movimentos
    # ------------------------------------------------------------------
    def step_10(snap):
        shots = []
        sid = cash_service.open_session(200.0)
        assert sid, "Falha ao abrir sessão de caixa"
        cash_service.add_cash_movement(sid, "suprimento", 50.0, "Troco inicial", "DINHEIRO")
        cash_service.add_cash_movement(sid, "sangria", 30.0, "Despesa café", "DINHEIRO")
        open_s = cash_service.get_open_session()
        assert open_s is not None and open_s["id"] == sid, "Sessão aberta não encontrada"

        movs = db_query("SELECT * FROM cash_movements WHERE session_id = ?", (sid,))
        assert len(movs) >= 2, f"Esperado >=2 movimentos no caixa, achou {len(movs)}"
        shots.append(snap("10_caixa_conferido"))
        if hasattr(cash_service, "close_session"):
            cash_service.close_session(sid, 220.0)
            assert cash_service.get_open_session() is None, "Sessão não foi fechada"
            return f"Sessão de caixa #{sid} aberta (R$200), 2 movimentos registrados e fechada.", shots
        else:
            log_bug(
                "Caixa (cash_service)",
                "Fechar sessão de caixa",
                "erp_backend/services/cash_service.py não implementa close_session() e não existe tela de abertura/fechamento de caixa no erp_frontend.",
                "ALTA",
            )
            return (
                f"Sessão #{sid} aberta e {len(movs)} movimentos conferidos via backend, "
                "mas close_session() e tela de caixa NÃO existem (bug registrado).",
                shots,
            )

    run_step(10, "Abrir e fechar sessão de caixa + movimentos", step_10)

    # ------------------------------------------------------------------
    # PASSO 11: Contas a Receber (dar baixa) e Contas a Pagar (pagar duplicata)
    # ------------------------------------------------------------------
    def step_11(snap):
        shots = []
        arv, _ = timed_show(AccountsReceivableView, "receivable")
        shots.append(snap("11_contas_receber_antes"))
        ar_items = arv.table.get_children()
        assert ar_items, "Sem parcelas em Contas a Receber"
        arv.table.selection_set(ar_items[0])
        arv.settle_payment()
        pump(app, 200)
        shots.append(snap("11_contas_receber_depois"))

        apv, _ = timed_show(AccountsPayableView, "payable")
        shots.append(snap("11_contas_pagar_antes"))
        ap_items = apv.table.get_children()
        assert ap_items, "Sem contas em Contas a Pagar"
        apv.table.selection_set(ap_items[0])
        apv.settle_payment()
        pump(app, 200)
        shots.append(snap("11_contas_pagar_depois"))

        paid_ar = db_one("SELECT COUNT(*) as c FROM accounts_receivable WHERE status = 'paid'")["c"]
        paid_ap = db_one("SELECT COUNT(*) as c FROM accounts_payable WHERE status = 'paid'")["c"]
        assert paid_ar >= 1 and paid_ap >= 1, f"Baixas não gravadas (AR={paid_ar}, AP={paid_ap})"
        return f"Baixa realizada: {paid_ar} parcela(s) recebida(s) e {paid_ap} conta(s) paga(s).", shots

    run_step(11, "Contas a Receber (baixa) e Contas a Pagar (pagamento)", step_11)

    # ------------------------------------------------------------------
    # PASSO 12: Relatórios (4 abas)
    # ------------------------------------------------------------------
    def step_12(snap):
        shots = []
        rv, ms = timed_show(ReportsView, "reports")
        tab_names = list(getattr(rv.tab_view, "_name_list", []))
        for idx_t, tab_name in enumerate(tab_names, 1):
            try:
                rv.tab_view.set(tab_name)
                pump(app, 180)
                slug = f"12_rel_aba_{idx_t}"
                shots.append(snap(slug))
            except Exception as exc:
                log_bug("Relatórios", f"Abrir aba {tab_name}", str(exc), "MEDIA")
        return f"Relatórios carregados em {ms:.1f}ms ({len(tab_names)} abas: {', '.join(tab_names)}).", shots

    run_step(12, "Relatórios (Produtividade, Vendas, Curva ABC, Sugestão)", step_12)

    # ------------------------------------------------------------------
    # PASSO 13: Alertas de Manutenção e Central de Notificações
    # ------------------------------------------------------------------
    def step_13(snap):
        shots = []
        # Cria situação de revisão vencida: veículo avançou +11.233 km desde a última troca de óleo (6.767 -> 18.000 km)
        if ctx["vehicle_id"]:
            conn = sqlite3.connect(str(TEST_DB))
            conn.execute("UPDATE vehicles SET current_km = 18000 WHERE id = ?", (ctx["vehicle_id"],))
            conn.commit()
            conn.close()

        alerts = maintenance_service.get_maintenance_alerts()
        assert len(alerts) >= 1, "Alerta de manutenção preventiva não foi disparado"

        # Gera fila pendente e valida criação para o veículo OHH-3751
        created_1 = notification_service.generate_pending()
        assert created_1 >= 1, f"generate_pending() deveria gerar >= 1 notificação, retornou {created_1}"
        pend_veh = db_one(
            "SELECT * FROM whatsapp_notifications "
            "WHERE reference_type LIKE 'maintenance%' AND reference_id = ? AND status = 'pendente'",
            (ctx["vehicle_id"],),
        )
        assert pend_veh is not None, "Nenhuma notificação pendente gerada para o veículo OHH-3751"

        mv, _ = timed_show(MaintenanceAlertsView, "alerts")
        shots.append(snap("13_alertas_manutencao"))

        ncm = NotificationCenterModal(app)
        pump(app, 60 if no_shots else 220)
        ncm.tabview.set("🔧  Revisões Pendentes")
        pump(app, 40 if no_shots else 120)
        shots.append(snap("13_central_notificacoes", modal=ncm))

        manut_rows = ncm.tbl_manut.get_children()
        assert manut_rows, "Central de Notificações sem revisões pendentes na aba"
        first_nid = manut_rows[0]
        wpp_before = len(MOCK_LOG["whatsapp"])
        ncm.tbl_manut.selection_set(first_nid)
        ncm._send_manut_whatsapp()
        pump(app, 60 if no_shots else 150)

        assert len(MOCK_LOG["whatsapp"]) == wpp_before + 1, (
            f"MOCK_LOG['whatsapp'] deveria crescer +1 (antes={wpp_before}, depois={len(MOCK_LOG['whatsapp'])})"
        )
        updated_notif = db_one("SELECT status, enviado_em FROM whatsapp_notifications WHERE id = ?", (int(first_nid),))
        assert updated_notif and updated_notif["status"] == "enviado", (
            f"Status da notificação #{first_nid} esperado 'enviado', veio {dict(updated_notif) if updated_notif else None}"
        )

        # Segunda chamada a generate_pending() não deve duplicar
        created_2 = notification_service.generate_pending()
        assert created_2 == 0, f"Segunda chamada generate_pending() deveria retornar 0, retornou {created_2}"

        ncm._close()
        pump(app, 40 if no_shots else 150)
        return (
            f"{len(alerts)} alerta(s) disparado(s), generate_pending={created_1}, "
            f"envio via Central OK (status='enviado'), 2ª geração={created_2} (sem duplicar).",
            shots,
        )

    run_step(13, "Alertas de Manutenção e Central de Notificações", step_13)

    # ------------------------------------------------------------------
    # PASSO 14: Histórico, Agenda, Catálogo Técnico, Impressoras
    # ------------------------------------------------------------------
    def step_14(snap):
        shots = []
        # Histórico pela placa
        hv, _ = timed_show(HistoryView, "history")
        hv.search_entry.delete(0, "end")
        hv.search_entry.insert(0, "OHH-3751")
        hv.search_history()
        pump(app, 200)
        shots.append(snap("14_historico_veiculo"))

        # Agenda
        sv, _ = timed_show(ScheduleView, "schedule")
        shots.append(snap("14_agenda"))

        # Catálogo Técnico (marca -> modelo -> versão)
        cv, _ = timed_show(CatalogoTecnicoView, "catalogo")
        pump(app, 180)
        marcas = [m for m in cv.combo_marca.cget("values") if m and "Selecione" not in m]
        if marcas:
            cv.combo_marca.set(marcas[0])
            cv._on_marca_changed(marcas[0])
            pump(app, 120)
            modelos = [m for m in cv.combo_modelo.cget("values") if m and "Selecione" not in m]
            if modelos:
                cv.combo_modelo.set(modelos[0])
                cv._on_modelo_changed(modelos[0])
                pump(app, 120)
                versoes = [v_ for v_ in cv.combo_versao.cget("values") if v_ and "Selecione" not in v_]
                if versoes:
                    cv.combo_versao.set(versoes[0])
                    cv._on_versao_changed(versoes[0])
                    pump(app, 180)
        shots.append(snap("14_catalogo_tecnico"))

        # Impressoras
        pv, _ = timed_show(PrinterView, "printer")
        shots.append(snap("14_impressoras"))
        return "Histórico (OHH-3751), Agenda, Catálogo Técnico e Impressoras verificados.", shots

    run_step(14, "Histórico, Agenda, Catálogo Técnico e Impressoras", step_14)

    # ------------------------------------------------------------------
    # PASSO 15: Dashboard final + Verificações de lógica e atalhos
    # ------------------------------------------------------------------
    def step_15(snap):
        shots = []
        dv, ms = timed_show(DashboardView, "dashboard")
        pump(app, 250)
        shots.append(snap("15_dashboard_final"))

        # --- ASSERTS DE INTEGRIDADE NO BANCO ---
        # 1) Estoque de cada produto == soma de stock_movements (exceto ZERO-001 inserido direto sem mov)
        prods = db_query("SELECT id, sku, nome, estoque_atual FROM products WHERE COALESCE(is_servico,0)=0")
        negativos = [p["sku"] for p in prods if float(p["estoque_atual"] or 0) < 0]
        assert not negativos, f"Produtos com estoque negativo: {negativos}"

        mismatches = []
        for p in prods:
            if p["sku"] == "ZERO-001":
                continue
            mov = db_one("SELECT COALESCE(SUM(quantidade), 0) as s FROM stock_movements WHERE product_id = ?", (p["id"],))
            if abs(float(p["estoque_atual"]) - float(mov["s"])) > 0.001:
                mismatches.append(f"{p['sku']}: prod={p['estoque_atual']} vs mov={mov['s']}")
        assert not mismatches, f"Divergência estoque vs stock_movements: {mismatches}"

        # 2) Total das vendas == soma dos itens - desconto_total
        sales = db_query("SELECT * FROM sales")
        assert len(sales) >= 3, f"Esperado >=3 vendas registradas, achou {len(sales)}"
        for s in sales:
            its = db_query("SELECT * FROM sales_items WHERE sale_id = ?", (s["id"],))
            if its:
                calc = sum(float(i["quantidade"]) * float(i["preco_unitario"]) - float(i["desconto_item"] or 0) for i in its)
                calc = max(0.0, calc - float(s["desconto_total"] or 0))
                if abs(calc - float(s["total"])) > 0.05:
                    log_bug("Vendas", f"Total venda #{s['id']}", f"total={s['total']} vs calc={calc:.2f}", "MEDIA")

        # 3) Teste de atalhos anunciados (verificação de bindings)
        shortcut_checks = []
        for cls, key, keys in (
            (PDVView, "pdv", ("<F2>", "<F3>", "<Escape>")),
            (NFeView, "nfe", ("<F9>",)),
            (ProductsView, "products", ("<F2>", "<F5>")),
            (CustomersView, "customers", ("<F2>", "<F5>", "<Delete>")),
        ):
            timed_show(cls, key)
            for k in keys:
                bound = bool(app.bind(k) or app.current_view.bind(k))
                if not bound:
                    shortcut_checks.append(f"{key}:{k} não vinculado")
        if shortcut_checks:
            log_bug("Atalhos", "Bindings de teclado", ", ".join(shortcut_checks), "BAIXA")

        return (
            f"Dashboard final verificado ({ms:.1f}ms). Estoque==stock_movements OK, 0 negativos, "
            f"{len(sales)} vendas conferidas. WhatsApp mock={len(MOCK_LOG['whatsapp'])}, "
            f"Print mock={len(MOCK_LOG['print_raw'])}, PDF/startfile mock={len(MOCK_LOG['startfile'])}.",
            shots,
        )

    run_step(15, "Dashboard final + verificações de integridade e atalhos", step_15)

    try:
        app.destroy()
    except Exception:
        pass

    payload = {
        "resolution": f"{width}x{height}",
        "db_path": str(TEST_DB),
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "screenshots_dir": screenshots_dir.name,
        "timings": ctx["timings"],
        "steps": steps_report,
        "bugs": bugs_found,
        "visual_notes": visual_notes,
        "mock_summary": {k: len(v) for k, v in MOCK_LOG.items()},
    }
    results_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return payload


def generate_html_report(res_1080: dict, res_768: dict, out_html: Path):
    def render_run(res):
        rows = []
        sc_dir = res["screenshots_dir"]
        for st in res["steps"]:
            badge_cls = "ok" if st["status"] == "PASSOU" else "fail"
            imgs_html = "".join(
                f'<a href="{sc_dir}/{html.escape(s)}" target="_blank">'
                f'<img src="{sc_dir}/{html.escape(s)}" alt="{html.escape(s)}" loading="lazy"/>'
                f'<div class="cap">{html.escape(s)}</div></a>'
                for s in st["screenshots"]
            )
            tb_html = (
                f'<pre class="tb">{html.escape(st["traceback"])}</pre>'
                if st["traceback"]
                else ""
            )
            rows.append(
                f"""
                <div class="step">
                  <div class="step-head">
                    <span class="badge {badge_cls}">{html.escape(st["status"])}</span>
                    <strong>Passo {st["step"]:02d}: {html.escape(st["title"])}</strong>
                    <span class="ms">{st["elapsed_ms"]} ms</span>
                  </div>
                  <p>{html.escape(st["details"])}</p>
                  {tb_html}
                  <div class="gallery">{imgs_html}</div>
                </div>
                """
            )
        timings_rows = "".join(
            f"<tr><td>{html.escape(k)}</td><td>{v} ms</td></tr>"
            for k, v in res.get("timings", {}).items()
        )
        return "\n".join(rows), timings_rows

    steps_1080, tim_1080 = render_run(res_1080)
    steps_768, tim_768 = render_run(res_768) if res_768 else ("<p>Não executado.</p>", "")

    all_bugs = res_1080.get("bugs", []) + (res_768.get("bugs", []) if res_768 else [])
    if all_bugs:
        bugs_html = "".join(
            f"<tr><td>{html.escape(b['screen'])}</td><td>{html.escape(b['action'])}</td>"
            f"<td>{html.escape(b['error'])}</td><td><strong>{html.escape(b['severity'])}</strong></td></tr>"
            for b in all_bugs
        )
    else:
        bugs_html = '<tr><td colspan="4">Nenhum bug funcional detectado nos fluxos automatizados.</td></tr>'

    passed_1080 = sum(1 for s in res_1080["steps"] if s["status"] == "PASSOU")
    total_1080 = len(res_1080["steps"])
    passed_768 = sum(1 for s in res_768["steps"] if s["status"] == "PASSOU") if res_768 else 0
    total_768 = len(res_768["steps"]) if res_768 else 0

    doc = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8"/>
<title>Relatório E2E — Um Dia na Oficina (Odair AutoCenter)</title>
<style>
  body {{ background:#161616; color:#f1f1f1; font-family:Segoe UI, sans-serif; margin:0; padding:24px; }}
  h1, h2 {{ color:#F5B800; }}
  .summary {{ display:flex; gap:16px; flex-wrap:wrap; margin-bottom:24px; }}
  .card {{ background:#232323; border:1px solid #333; border-radius:12px; padding:16px; min-width:220px; }}
  .step {{ background:#232323; border:1px solid #333; border-radius:12px; padding:16px; margin-bottom:16px; }}
  .step-head {{ display:flex; align-items:center; gap:10px; }}
  .ms {{ margin-left:auto; color:#a0a0a0; font-family:Consolas, monospace; }}
  .badge {{ padding:3px 10px; border-radius:999px; font-size:12px; font-weight:700; }}
  .badge.ok {{ background:#14321f; color:#4ade80; }}
  .badge.fail {{ background:#3a1414; color:#f87171; }}
  .gallery {{ display:flex; gap:12px; flex-wrap:wrap; margin-top:10px; }}
  .gallery a {{ text-decoration:none; color:#a0a0a0; max-width:340px; }}
  .gallery img {{ width:100%; border-radius:8px; border:1px solid #404040; display:block; }}
  .cap {{ font-size:11px; margin-top:4px; }}
  pre.tb {{ background:#1a1010; color:#f87171; padding:10px; border-radius:8px; overflow:auto; font-size:12px; }}
  table {{ width:100%; border-collapse:collapse; background:#232323; border-radius:8px; overflow:hidden; margin-bottom:20px; }}
  th, td {{ border-bottom:1px solid #333; padding:8px 12px; text-align:left; font-size:13px; }}
  th {{ background:#2a2a2a; color:#a0a0a0; }}
</style>
</head>
<body>
  <h1>Relatório E2E — Um Dia na Oficina</h1>
  <div class="summary">
    <div class="card"><div><strong>Banco de Teste</strong></div><div><code>{html.escape(res_1080["db_path"])}</code></div></div>
    <div class="card"><div><strong>1920×1080</strong></div><div>{passed_1080} / {total_1080} passos PASSOU</div></div>
    <div class="card"><div><strong>1366×768</strong></div><div>{passed_768} / {total_768} passos PASSOU</div></div>
    <div class="card"><div><strong>Mocks (1080p)</strong></div><div>{html.escape(str(res_1080["mock_summary"]))}</div></div>
  </div>

  <h2>Bugs Encontrados</h2>
  <table>
    <thead><tr><th>Tela / Passo</th><th>Ação</th><th>Erro</th><th>Severidade</th></tr></thead>
    <tbody>{bugs_html}</tbody>
  </table>

  <h2>Tempos de Abertura (1920×1080)</h2>
  <table><thead><tr><th>Tela / Modal</th><th>Tempo</th></tr></thead><tbody>{tim_1080}</tbody></table>

  <h2>Execução 1 — 1920×1080</h2>
  {steps_1080}

  <h2>Execução 2 — 1366×768</h2>
  <table><thead><tr><th>Tela / Modal</th><th>Tempo</th></tr></thead><tbody>{tim_768}</tbody></table>
  {steps_768}
</body>
</html>
"""
    out_html.write_text(doc, encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--single", action="store_true", help="Executa apenas uma resolução")
    parser.add_argument("--width", type=int, default=1920)
    parser.add_argument("--height", type=int, default=1080)
    parser.add_argument("--out", type=str, default="screenshots")
    parser.add_argument("--json", type=str, default="results_1080.json")
    args = parser.parse_args()

    if args.single:
        run_simulation(args.width, args.height, TESTS_DIR / args.out, TESTS_DIR / args.json)
        return

    # Execução 1: 1920x1080
    print("=== EXECUÇÃO 1: 1920x1080 ===")
    r1 = subprocess.run(
        [sys.executable, str(Path(__file__).resolve()), "--single", "--width", "1920", "--height", "1080", "--out", "screenshots", "--json", "results_1080.json"],
        cwd=str(ROOT),
    )

    # Execução 2: 1366x768
    print("\n=== EXECUÇÃO 2: 1366x768 ===")
    r2 = subprocess.run(
        [sys.executable, str(Path(__file__).resolve()), "--single", "--width", "1366", "--height", "768", "--out", "screenshots_1366", "--json", "results_768.json"],
        cwd=str(ROOT),
    )

    res_1080 = json.loads((TESTS_DIR / "results_1080.json").read_text(encoding="utf-8"))
    res_768 = json.loads((TESTS_DIR / "results_768.json").read_text(encoding="utf-8"))
    out_html = TESTS_DIR / "relatorio.html"
    generate_html_report(res_1080, res_768, out_html)
    print(f"\n[OK] Relatório gerado em: {out_html}")
    if r1.returncode != 0 or r2.returncode != 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
