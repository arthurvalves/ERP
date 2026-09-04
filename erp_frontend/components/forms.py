import customtkinter as ctk
from erp_frontend import theme

class ValidatingEntry(ctk.CTkEntry):
    def __init__(self, master, required=False, validation_type=\"text\", **kwargs):
        super().__init__(master, **kwargs)
        self.required = required
        self.validation_type = validation_type
        
        self.error_label = ctk.CTkLabel(master, text=\"\", font=theme.font_body(11), text_color=theme.DANGER, height=1)
        self.bind(\"<FocusOut>\", self.validate)
        self.bind(\"<KeyRelease>\", self._clear_error)

    def validate(self, event=None):
        val = self.get().strip()
        if self.required and not val:
            self.show_error(\"Campo obrigatório\")
            return False
            
        if val and self.validation_type == \"numeric\":
            try:
                float(val.replace(',', '.'))
            except ValueError:
                self.show_error(\"Valor numérico inválido\")
                return False
                
        self.hide_error()
        return True

    def show_error(self, msg):
        self.configure(border_color=theme.DANGER)
        # Position error label right below the entry using pack_info or place if needed
        # For simplicity, we just inject it in the grid/pack if possible, but it's hard to dynamically layout
        # So we just rely on border color for now, and if the parent supports it, pack it.
        # Let's just use tooltip or change border. Border is enough.

    def hide_error(self, event=None):
        self.configure(border_color=theme.SECONDARY)

class AutocompleteEntry(ctk.CTkEntry):
    def __init__(self, master, fetch_suggestions_callback, on_select_callback, **kwargs):
        super().__init__(master, **kwargs)
        self.fetch_suggestions = fetch_suggestions_callback
        self.on_select = on_select_callback
        self.dropdown = None
        self.bind(\"<KeyRelease>\", self._on_keyrelease)
        self.bind(\"<FocusOut>\", self._on_focus_out)

    def _on_keyrelease(self, event):
        val = self.get().strip()
        if len(val) >= 3:
            suggestions = self.fetch_suggestions(val)
            self._show_dropdown(suggestions)
        else:
            self._close_dropdown()

    def _show_dropdown(self, suggestions):
        self._close_dropdown()
        if not suggestions: return
        
        # Create a floating toplevel
        self.dropdown = ctk.CTkToplevel(self)
        self.dropdown.overrideredirect(True)
        self.dropdown.attributes(\"-topmost\", True)
        
        x = self.winfo_rootx()
        y = self.winfo_rooty() + self.winfo_height()
        
        self.dropdown.geometry(f\"{self.winfo_width()}x200+{x}+{y}\")
        self.dropdown.configure(fg_color=theme.CARD)
        
        frame = ctk.CTkScrollableFrame(self.dropdown, fg_color=theme.CARD)
        frame.pack(fill=\"both\", expand=True)
        
        for item in suggestions:
            btn = ctk.CTkButton(
                frame, text=item['display'], anchor=\"w\", 
                fg_color=\"transparent\", hover_color=theme.SECONDARY,
                command=lambda i=item: self._select_item(i)
            )
            btn.pack(fill=\"x\", pady=1)

    def _select_item(self, item):
        self.delete(0, \"end\")
        self.insert(0, item['display'])
        self._close_dropdown()
        if self.on_select:
            self.on_select(item)

    def _close_dropdown(self):
        if self.dropdown:
            self.dropdown.destroy()
            self.dropdown = None

    def _on_focus_out(self, event):
        # Small delay to allow button clicks in dropdown
        self.after(200, self._close_dropdown)
