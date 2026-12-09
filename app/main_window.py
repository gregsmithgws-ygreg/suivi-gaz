"""Fenêtre principale : navigation latérale + écrans."""
from __future__ import annotations

from typing import Optional

import customtkinter as ctk

from app.screens.dashboard import DashboardScreen
from app.screens.intervenant import IntervenantSelect
from app.screens.intervention import InterventionScreen
from app.screens.inventaire import InventaireScreen
from app.screens.restitution import RestitutionScreen
from db import Database


NAV = [
    ("dashboard", "Mon dash"),
    ("intervention", "Intervention"),
    ("restitution", "Restitution"),
    ("inventaire", "Inventaire*"),
]


class MainWindow(ctk.CTk):
    def __init__(self, db: Database):
        super().__init__()
        self.db = db
        self.intervenant_id: Optional[int] = None

        self.title("Suivi gaz — V6")
        self.geometry("1180x780")
        self.minsize(900, 600)

        ctk.set_appearance_mode("system")
        ctk.set_default_color_theme("blue")

        self.container = ctk.CTkFrame(self, fg_color="transparent")
        self.container.pack(fill="both", expand=True)

        self._show_intervenant_select()

    def get_intervenant_id(self) -> Optional[int]:
        return self.intervenant_id

    def _clear_container(self):
        for w in self.container.winfo_children():
            w.destroy()

    def _show_intervenant_select(self):
        self._clear_container()
        IntervenantSelect(
            self.container, self.db, on_selected=self._on_intervenant
        ).pack(fill="both", expand=True)

    def _on_intervenant(self, iid: int):
        self.intervenant_id = iid
        self._build_app_shell()

    def _build_app_shell(self):
        self._clear_container()

        inter = self.db.get_intervenant(self.intervenant_id)
        nom = inter["nom"] if inter else "?"

        # Sidebar
        self.sidebar = ctk.CTkFrame(self.container, width=180, corner_radius=0)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        ctk.CTkLabel(
            self.sidebar,
            text="Suivi gaz",
            font=ctk.CTkFont(size=16, weight="bold"),
        ).pack(padx=12, pady=(20, 4))
        ctk.CTkLabel(
            self.sidebar, text=nom, text_color="gray", font=ctk.CTkFont(size=12)
        ).pack(padx=12, pady=(0, 16))

        self.nav_buttons: dict[str, ctk.CTkButton] = {}
        for key, label in NAV:
            btn = ctk.CTkButton(
                self.sidebar,
                text=label,
                width=150,
                height=36,
                anchor="w",
                command=lambda k=key: self.show_screen(k),
            )
            btn.pack(padx=12, pady=4)
            self.nav_buttons[key] = btn

        ctk.CTkButton(
            self.sidebar,
            text="Changer d'intervenant",
            width=150,
            height=30,
            fg_color="gray",
            command=self._show_intervenant_select,
        ).pack(side="bottom", padx=12, pady=16)

        # Content
        self.content = ctk.CTkFrame(self.container, corner_radius=0, fg_color="transparent")
        self.content.pack(side="left", fill="both", expand=True)

        self.screens: dict[str, ctk.CTkFrame] = {}
        self.screens["dashboard"] = DashboardScreen(
            self.content, self.db, self.get_intervenant_id
        )
        self.screens["intervention"] = InterventionScreen(
            self.content, self.db, self.get_intervenant_id
        )
        self.screens["restitution"] = RestitutionScreen(
            self.content, self.db, self.get_intervenant_id
        )
        self.screens["inventaire"] = InventaireScreen(
            self.content, self.db, self.get_intervenant_id
        )

        for s in self.screens.values():
            s.place(relx=0, rely=0, relwidth=1, relheight=1)

        self.show_screen("dashboard")

    def show_screen(self, key: str):
        for k, btn in self.nav_buttons.items():
            if k == key:
                btn.configure(fg_color=("#3a7ebf", "#1f538d"))
            else:
                btn.configure(fg_color=("gray75", "gray30"))

        screen = self.screens[key]
        screen.tkraise()
        if hasattr(screen, "refresh"):
            try:
                screen.refresh()
            except Exception:
                pass
