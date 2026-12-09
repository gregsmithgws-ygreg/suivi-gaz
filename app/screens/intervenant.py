"""Écran de choix de l'intervenant au démarrage."""
from __future__ import annotations

from typing import Callable, Optional

import customtkinter as ctk

from db import Database


class IntervenantSelect(ctk.CTkFrame):
    def __init__(
        self,
        master,
        db: Database,
        on_selected: Callable[[int], None],
        **kwargs,
    ):
        super().__init__(master, **kwargs)
        self.db = db
        self.on_selected = on_selected
        self._build()

    def _build(self):
        box = ctk.CTkFrame(self, corner_radius=12)
        box.place(relx=0.5, rely=0.45, anchor="center")

        ctk.CTkLabel(
            box,
            text="Suivi gaz",
            font=ctk.CTkFont(size=22, weight="bold"),
        ).pack(padx=40, pady=(28, 4))
        ctk.CTkLabel(
            box,
            text="Version test",
            text_color="gray",
        ).pack(pady=(0, 16))
        ctk.CTkLabel(box, text="Qui êtes-vous ?", font=ctk.CTkFont(size=16)).pack(
            pady=(0, 8)
        )

        self.var = ctk.StringVar(value="")
        intervenants = self.db.list_intervenants()
        if not intervenants:
            ctk.CTkLabel(
                box, text="Aucun intervenant en base. Relancer init_db.py.", text_color="red"
            ).pack(pady=12)
            return

        labels = [f"{r['nom']} ({r['initiales']})" for r in intervenants]
        self._map = {f"{r['nom']} ({r['initiales']})": int(r["id"]) for r in intervenants}
        self.combo = ctk.CTkComboBox(box, values=labels, variable=self.var, width=280)
        self.combo.set(labels[0])
        self.combo.pack(pady=8)

        ctk.CTkButton(box, text="Continuer", width=200, command=self._ok).pack(
            pady=(16, 28)
        )

    def _ok(self):
        label = self.var.get() or self.combo.get()
        iid = self._map.get(label)
        if iid is None:
            return
        self.on_selected(iid)
