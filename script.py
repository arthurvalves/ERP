def modify_dashboard_refresh():
    with open('erp_frontend/dashboard_view.py', 'r', encoding='utf-8') as f:
        content = f.read()

    # Change _create_card to return the subtitle label so we can update it
    old_create = \"\"\"
        icon_lbl = ctk.CTkLabel(top, text=icon, font=(theme.FONT_FAMILY, 26), fg_color=theme.CARD_ALT, text_color=accent_color, corner_radius=theme.RADIUS, width=48, height=48)
        icon_lbl.pack(side=\"right\")
        ctk.CTkLabel(card, text=subtitle_text, font=(theme.FONT_FAMILY, 11, \"bold\"), text_color=theme.TEXT_MUTED).pack(anchor=\"w\", padx=20, pady=(0, 18))
        return value
\"\"\"
    new_create = \"\"\"
        icon_lbl = ctk.CTkLabel(top, text=icon, font=(theme.FONT_FAMILY, 26), fg_color=theme.CARD_ALT, text_color=accent_color, corner_radius=theme.RADIUS, width=48, height=48)
        icon_lbl.pack(side=\"right\")
        sub = ctk.CTkLabel(card, text=subtitle_text, font=(theme.FONT_FAMILY, 12, \"bold\"), text_color=theme.TEXT_MUTED)
        sub.pack(anchor=\"w\", padx=20, pady=(0, 18))
        return value, sub
\"\"\"
    content = content.replace(old_create, new_create)
    
    # Change assignment in setup_ui
    content = content.replace('self.metric_sales = self._create_card', 'self.metric_sales, self.sub_sales = self._create_card')
    content = content.replace('self.metric_active_os = self._create_card', 'self.metric_active_os, self.sub_active_os = self._create_card')
    content = content.replace('self.metric_low_stock = self._create_card', 'self.metric_low_stock, self.sub_low_stock = self._create_card')

    # Add last month comparison in refresh
    old_refresh = \"\"\"
            cur.execute(\"SELECT COALESCE(SUM(total), 0) AS total_sales FROM sales WHERE strftime('%Y-%m', data) = strftime('%Y-%m', 'now')\")
            total_sales = cur.fetchone()[\"total_sales\"] or 0
            cur.execute(\"SELECT COUNT(*) AS active_os FROM service_orders WHERE status = 'Aberta' OR status = 'Em Andamento'\")
            active_os = cur.fetchone()[\"active_os\"] or 0
            cur.execute(\"SELECT COUNT(*) AS low_stock FROM products WHERE estoque_atual <= estoque_minimo AND estoque_minimo > 0\")
            low_stock = cur.fetchone()[\"low_stock\"] or 0

            self.metric_sales.configure(text=f\"R$ {total_sales:.2f}\")
            self.metric_active_os.configure(text=str(active_os))
            self.metric_low_stock.configure(text=f\"{low_stock} itens\")
\"\"\"
    new_refresh = \"\"\"
            cur.execute(\"SELECT COALESCE(SUM(total), 0) AS total_sales FROM sales WHERE strftime('%Y-%m', data) = strftime('%Y-%m', 'now')\")
            total_sales = cur.fetchone()[\"total_sales\"] or 0
            
            cur.execute(\"SELECT COALESCE(SUM(total), 0) AS last_month_sales FROM sales WHERE strftime('%Y-%m', data) = strftime('%Y-%m', 'now', '-1 month')\")
            last_month_sales = cur.fetchone()[\"last_month_sales\"] or 0
            
            if last_month_sales > 0:
                growth = ((total_sales - last_month_sales) / last_month_sales) * 100
                trend_color = theme.SUCCESS if growth >= 0 else theme.DANGER
                trend_icon = \"⬆\" if growth >= 0 else \"⬇\"
                self.sub_sales.configure(text=f\"{trend_icon} {abs(growth):.1f}% vs mês anterior\", text_color=trend_color)
            else:
                self.sub_sales.configure(text=\"Sem dados no mês anterior\")

            cur.execute(\"SELECT COUNT(*) AS active_os FROM service_orders WHERE status = 'Aberta' OR status = 'Em Andamento'\")
            active_os = cur.fetchone()[\"active_os\"] or 0
            cur.execute(\"SELECT COUNT(*) AS low_stock FROM products WHERE estoque_atual <= estoque_minimo AND estoque_minimo > 0\")
            low_stock = cur.fetchone()[\"low_stock\"] or 0

            self.metric_sales.configure(text=f\"R$ {total_sales:.2f}\")
            self.metric_active_os.configure(text=str(active_os))
            self.metric_low_stock.configure(text=f\"{low_stock} itens\")
\"\"\"
    content = content.replace(old_refresh, new_refresh)
    
    with open('erp_frontend/dashboard_view.py', 'w', encoding='utf-8') as f:
        f.write(content)

modify_dashboard_refresh()
