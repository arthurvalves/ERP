from datetime import datetime
from tkinter import messagebox
import customtkinter as ctk

from erp_backend.services import notification_service, whatsapp_service
from erp_frontend import theme
from erp_frontend.components import ui, ui_effects
from erp_frontend.components.table import TableComponent


def _format_created(raw: str) -> str:
    if not raw:
        return "--"
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            dt = datetime.strptime(str(raw)[:19], fmt)
            return dt.strftime("%d/%m/%Y %H:%M") if fmt.endswith("%S") else dt.strftime("%d/%m/%Y")
        except ValueError:
            continue
    return str(raw)[:16]


def _snippet(msg: str, limit: int = 85) -> str:
    clean = " ".join(str(msg or "").split())
    return clean if len(clean) <= limit else clean[: limit - 1] + "…"


class NotificationCenterModal(ctk.CTkToplevel):
    """Fila semiautomática de notificações WhatsApp (parcelas e revisões pendentes)."""

    def __init__(self, master):
        super().__init__(master)
        self.configure(fg_color=theme.BG)
        self.withdraw()
        self.title("Central de Notificações")
        self.transient(master)
        self.grab_set()

        self._parcelas_map = {}
        self._manut_map = {}

        self._setup_ui()
        self._load_all()
        self.bind("<Escape>", lambda e: self._close())
        self.protocol("WM_DELETE_WINDOW", self._close)
        self._show_window()

    def _show_window(self):
        w, h = theme.get_responsive_modal_size(self, "XL")
        ui_effects.show_modal(self, w, h)

    def _close(self):
        ui_effects.fade_out_and_destroy(self)

    # ── UI ──────────────────────────────────────────────
    def _setup_ui(self):
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=20, pady=(20, 0))
        ctk.CTkLabel(
            header,
            text="📬  Central de Notificações",
            font=theme.font_title(24),
            text_color=theme.TEXT,
        ).pack(side="left")
        ctk.CTkButton(
            header,
            text="FECHAR",
            command=self._close,
            **theme.btn_secondary(),
        ).pack(side="right")

        self.tabview = ctk.CTkTabview(
            self,
            fg_color=theme.CARD,
            corner_radius=theme.RADIUS_CARD,
            border_width=1,
            border_color=theme.BORDER_SUBTLE,
            segmented_button_fg_color=theme.CARD_ALT,
            segmented_button_selected_color=theme.PRIMARY,
            segmented_button_selected_hover_color=theme.PRIMARY_HOVER,
            segmented_button_unselected_color=theme.SECONDARY,
            segmented_button_unselected_hover_color=theme.CARD_HOVER,
        )
        self.tabview.pack(fill="both", expand=True, padx=theme.SP_5, pady=theme.SP_5)

        cols = ("CLIENTE", "TELEFONE", "DESCRIÇÃO", "CRIADO EM")

        # ── Aba 1: Parcelas ──
        tab_parcelas = self.tabview.add("💳  Parcelas a Vencer")
        self._wrap_parcelas = ctk.CTkFrame(tab_parcelas, fg_color="transparent")
        self._wrap_parcelas.pack(fill="both", expand=True, padx=10, pady=(10, 5))

        self.tbl_parcelas = TableComponent(self._wrap_parcelas, cols)
        self.tbl_parcelas.column("CLIENTE", width=220, anchor="w")
        self.tbl_parcelas.column("TELEFONE", width=150)
        self.tbl_parcelas.column("DESCRIÇÃO", width=460, anchor="w")
        self.tbl_parcelas.column("CRIADO EM", width=140)
        self.tbl_parcelas.pack(fill="both", expand=True)

        self._empty_parcelas = ui.EmptyState(
            self._wrap_parcelas,
            icon="check",
            title="Nenhuma parcela pendente de envio",
            subtitle="Todas as mensagens desta fila já foram tratadas.",
        )

        btn_frame_p = ctk.CTkFrame(tab_parcelas, fg_color="transparent")
        btn_frame_p.pack(fill="x", padx=10, pady=(5, 10))
        ctk.CTkButton(
            btn_frame_p,
            text="📲  Abrir no WhatsApp",
            command=self._send_parcela_whatsapp,
            height=40,
            **theme.btn_success(font=theme.font_bold(13)),
        ).pack(side="left", padx=(0, 8))
        ctk.CTkButton(
            btn_frame_p,
            text="Ignorar",
            command=lambda: self._ignore_selected("receivable"),
            height=40,
            width=110,
            **theme.btn_secondary(font=theme.font_bold(13)),
        ).pack(side="left", padx=(0, 8))
        ctk.CTkButton(
            btn_frame_p,
            text="Atualizar",
            command=self._refresh_queue,
            height=40,
            width=120,
            **theme.btn_primary(font=theme.font_bold(13)),
        ).pack(side="right")

        # ── Aba 2: Manutenções ──
        tab_manut = self.tabview.add("🔧  Revisões Pendentes")
        self._wrap_manut = ctk.CTkFrame(tab_manut, fg_color="transparent")
        self._wrap_manut.pack(fill="both", expand=True, padx=10, pady=(10, 5))

        self.tbl_manut = TableComponent(self._wrap_manut, cols)
        self.tbl_manut.column("CLIENTE", width=220, anchor="w")
        self.tbl_manut.column("TELEFONE", width=150)
        self.tbl_manut.column("DESCRIÇÃO", width=460, anchor="w")
        self.tbl_manut.column("CRIADO EM", width=140)
        self.tbl_manut.pack(fill="both", expand=True)

        self._empty_manut = ui.EmptyState(
            self._wrap_manut,
            icon="check",
            title="Nenhuma revisão pendente de envio",
            subtitle="Todas as mensagens desta fila já foram tratadas.",
        )

        btn_frame_m = ctk.CTkFrame(tab_manut, fg_color="transparent")
        btn_frame_m.pack(fill="x", padx=10, pady=(5, 10))
        ctk.CTkButton(
            btn_frame_m,
            text="📲  Abrir no WhatsApp",
            command=self._send_manut_whatsapp,
            height=40,
            **theme.btn_success(font=theme.font_bold(13)),
        ).pack(side="left", padx=(0, 8))
        ctk.CTkButton(
            btn_frame_m,
            text="Ignorar",
            command=lambda: self._ignore_selected("maintenance"),
            height=40,
            width=110,
            **theme.btn_secondary(font=theme.font_bold(13)),
        ).pack(side="left", padx=(0, 8))
        ctk.CTkButton(
            btn_frame_m,
            text="Atualizar",
            command=self._refresh_queue,
            height=40,
            width=120,
            **theme.btn_primary(font=theme.font_bold(13)),
        ).pack(side="right")

    # ── DATA ────────────────────────────────────────────
    def _load_all(self):
        self._load_parcelas()
        self._load_manutencoes()

    def _refresh_queue(self):
        try:
            created = notification_service.generate_pending()
            self._load_all()
            if created > 0:
                ui_effects.show_toast(self, f"{created} nova(s) notificação(ões) adicionada(s).", "info")
            else:
                ui_effects.show_toast(self, "Fila atualizada.", "success")
        except Exception as e:
            ui_effects.show_toast(self, f"Erro ao atualizar fila: {e}", "error")

    def _load_parcelas(self):
        for item in self.tbl_parcelas.get_children():
            self.tbl_parcelas.delete(item)
        self._parcelas_map = {}

        rows = notification_service.list_pending("receivable")
        if not rows:
            self.tbl_parcelas.pack_forget()
            if self._empty_parcelas.winfo_manager() != "pack":
                self._empty_parcelas.pack(fill="both", expand=True)
            return

        self._empty_parcelas.pack_forget()
        if self.tbl_parcelas.winfo_manager() != "pack":
            self.tbl_parcelas.pack(fill="both", expand=True)

        for r in rows:
            nid = str(r["id"])
            self._parcelas_map[nid] = r
            self.tbl_parcelas.insert(
                "",
                "end",
                iid=nid,
                values=(
                    r.get("cliente_nome") or "--",
                    r.get("telefone") or "--",
                    _snippet(r.get("mensagem")),
                    _format_created(r.get("sent_at")),
                ),
            )

    def _load_manutencoes(self):
        for item in self.tbl_manut.get_children():
            self.tbl_manut.delete(item)
        self._manut_map = {}

        rows = notification_service.list_pending("maintenance")
        if not rows:
            self.tbl_manut.pack_forget()
            if self._empty_manut.winfo_manager() != "pack":
                self._empty_manut.pack(fill="both", expand=True)
            return

        self._empty_manut.pack_forget()
        if self.tbl_manut.winfo_manager() != "pack":
            self.tbl_manut.pack(fill="both", expand=True)

        for r in rows:
            nid = str(r["id"])
            self._manut_map[nid] = r
            self.tbl_manut.insert(
                "",
                "end",
                iid=nid,
                values=(
                    r.get("cliente_nome") or "--",
                    r.get("telefone") or "--",
                    _snippet(r.get("mensagem")),
                    _format_created(r.get("sent_at")),
                ),
            )

    # ── AÇÕES ───────────────────────────────────────────
    def _open_selected_whatsapp(self, table, data_map, empty_msg):
        selected = table.selection()
        if not selected:
            ui_effects.show_toast(self, empty_msg, "warning")
            return

        nid_str = selected[0]
        row = data_map.get(nid_str)
        if not row:
            return

        phone = whatsapp_service.normalize_phone(row.get("telefone"))
        if not phone:
            ui_effects.show_toast(self, "Telefone inválido.", "error")
            return

        try:
            whatsapp_service._dispatch_whatsapp_message(phone, row.get("mensagem") or "")
            notification_service.mark_sent(int(nid_str))
            self._load_all()
            first_name = (row.get("cliente_nome") or "Cliente").split(" ")[0]
            ui_effects.show_toast(self, f"WhatsApp aberto para {first_name}!", "success")
        except Exception as e:
            ui_effects.show_toast(self, f"Erro ao abrir WhatsApp: {e}", "error")

    def _send_parcela_whatsapp(self):
        self._open_selected_whatsapp(
            self.tbl_parcelas,
            self._parcelas_map,
            "Selecione uma parcela primeiro.",
        )

    def _send_manut_whatsapp(self):
        self._open_selected_whatsapp(
            self.tbl_manut,
            self._manut_map,
            "Selecione uma revisão primeiro.",
        )

    def _ignore_selected(self, tipo: str):
        table = self.tbl_parcelas if tipo == "receivable" else self.tbl_manut
        data_map = self._parcelas_map if tipo == "receivable" else self._manut_map
        selected = table.selection()
        if not selected:
            ui_effects.show_toast(self, "Selecione uma notificação primeiro.", "warning")
            return

        nid_str = selected[0]
        row = data_map.get(nid_str)
        nome = (row or {}).get("cliente_nome") or "este cliente"
        if not messagebox.askyesno("Ignorar Notificação", f"Deseja ignorar a notificação de {nome}?"):
            return

        try:
            notification_service.mark_ignored(int(nid_str))
            self._load_all()
            ui_effects.show_toast(self, "Notificação ignorada.", "info")
        except Exception as e:
            ui_effects.show_toast(self, f"Erro ao ignorar: {e}", "error")
