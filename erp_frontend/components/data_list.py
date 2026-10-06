import customtkinter as ctk
from typing import List, Dict, Any, Callable
from erp_frontend import theme
from erp_frontend.components.ui import Badge

class DataListRow(ctk.CTkFrame):
    def __init__(self, master, data: Dict[str, Any], columns: List[Dict[str, Any]], 
                 on_click=None, on_double_click=None, on_right_click=None, **kwargs):
        super().__init__(master, fg_color="transparent", corner_radius=0, **kwargs)
        self.data = data
        self.on_click = on_click
        self.on_double_click = on_double_click
        self.on_right_click = on_right_click
        
        self.pack(fill="x", pady=1)
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        
        # Binds
        self.bind("<Button-1>", self._handle_click)
        self.bind("<Double-Button-1>", self._handle_double_click)
        self.bind("<Button-3>", self._handle_right_click)
        
        # Create columns
        for col in columns:
            width = col.get("width", 100)
            anchor = col.get("anchor", "w")
            field = col.get("field")
            is_badge = col.get("is_badge", False)
            
            value = self.data.get(field, "")
            
            frame = ctk.CTkFrame(self, width=width, fg_color="transparent", height=40)
            frame.pack_propagate(False)
            frame.pack(side="left", fill="y", padx=theme.SP_2)
            
            # Pass events down
            frame.bind("<Button-1>", self._handle_click)
            frame.bind("<Double-Button-1>", self._handle_double_click)
            frame.bind("<Button-3>", self._handle_right_click)
            
            if is_badge:
                badge_kind = col.get("badge_kind_func", lambda x: "pending")(value)
                b = Badge(frame, text=str(value), kind=badge_kind)
                if anchor == "w": b.pack(side="left", pady=theme.SP_2)
                elif anchor == "e": b.pack(side="right", pady=theme.SP_2)
                else: b.pack(pady=theme.SP_2)
                
                b.bind("<Button-1>", self._handle_click)
                b.bind("<Double-Button-1>", self._handle_double_click)
                b.bind("<Button-3>", self._handle_right_click)
                b.lbl.bind("<Button-1>", self._handle_click)
                b.lbl.bind("<Double-Button-1>", self._handle_double_click)
                b.lbl.bind("<Button-3>", self._handle_right_click)
            else:
                lbl = ctk.CTkLabel(frame, text=str(value), font=theme.font_body(13), text_color=theme.TEXT, anchor=anchor)
                lbl.pack(fill="both", expand=True)
                lbl.bind("<Button-1>", self._handle_click)
                lbl.bind("<Double-Button-1>", self._handle_double_click)
                lbl.bind("<Button-3>", self._handle_right_click)

    def _on_enter(self, e):
        self.configure(fg_color=theme.CARD_HOVER)
        
    def _on_leave(self, e):
        self.configure(fg_color="transparent")
        
    def _handle_click(self, e):
        if self.on_click: self.on_click(self.data)
        
    def _handle_double_click(self, e):
        if self.on_double_click: self.on_double_click(self.data)
        
    def _handle_right_click(self, e):
        if self.on_right_click: self.on_right_click(e, self.data)


class DataList(ctk.CTkScrollableFrame):
    def __init__(self, master, columns: List[Dict[str, Any]], 
                 on_item_click=None, on_item_double_click=None, on_item_right_click=None, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self.columns = columns
        self.on_item_click = on_item_click
        self.on_item_double_click = on_item_double_click
        self.on_item_right_click = on_item_right_click
        
        self._setup_header()
        
    def _setup_header(self):
        header_frame = ctk.CTkFrame(self, fg_color=theme.CARD_ALT, corner_radius=theme.RADIUS)
        header_frame.pack(fill="x", pady=(0, theme.SP_2))
        
        for col in self.columns:
            width = col.get("width", 100)
            anchor = col.get("anchor", "w")
            title = col.get("title", "")
            
            frame = ctk.CTkFrame(header_frame, width=width, fg_color="transparent", height=30)
            frame.pack_propagate(False)
            frame.pack(side="left", fill="y", padx=theme.SP_2)
            
            lbl = ctk.CTkLabel(frame, text=title.upper(), font=theme.font_bold(12), text_color=theme.TEXT_MUTED, anchor=anchor)
            lbl.pack(fill="both", expand=True)
            
    def set_data(self, data: List[Dict[str, Any]]):
        for widget in self.winfo_children():
            if widget != self.winfo_children()[0]: # keep header
                widget.destroy()
                
        # max 100
        for item in data[:100]:
            DataListRow(
                self, 
                data=item, 
                columns=self.columns,
                on_click=self.on_item_click,
                on_double_click=self.on_item_double_click,
                on_right_click=self.on_item_right_click
            )
