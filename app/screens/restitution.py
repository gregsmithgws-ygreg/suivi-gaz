"""Écran Restitution : onglets neuf vide | usagé."""
from __future__ import annotations

from datetime import date
from typing import Callable, Optional

import customtkinter as ctk

from app.widgets import show_error, show_info
from db import Database


class RestitutionScreen(ctk.CTkFrame):
    def __init__(self, master, db: Database, get_intervenant_id: Callable[[], Optional[int]], **kwargs):
        super().__init__(master, **kwargs)
        self.db = db
        self.get_intervenant_id = get_intervenant_id
        self._cerfa_vars: dict[int, ctk.BooleanVar] = {}
        self._build()

    def _build(self):
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=16, pady=(16, 8))
        ctk.CTkLabel(
            top, text="Restitution de bouteille", font=ctk.CTkFont(size=20, weight="bold")
        ).pack(side="left")
        ctk.CTkButton(top, text="Rafraîchir", width=100, command=self.refresh).pack(
            side="right"
        )

        self.tabs = ctk.CTkTabview(self)
        self.tabs.pack(fill="both", expand=True, padx=16, pady=8)
        self.tab_neuf = self.tabs.add("Neuf vide")
        self.tab_usage = self.tabs.add("Usagé")

        self._build_neuf_tab()
        self._build_usage_tab()

    def _build_neuf_tab(self):
        f = self.tab_neuf
        ctk.CTkLabel(
            f, text="Restituer une bouteille neuf (vide ou quasi vide) — tare + poids affiché balance."
        ).pack(anchor="w", padx=8, pady=8)

        row = ctk.CTkFrame(f, fg_color="transparent")
        row.pack(fill="x", padx=8, pady=4)
        ctk.CTkLabel(row, text="Bouteille", width=100, anchor="w").pack(side="left")
        self.neuf_bout_var = ctk.StringVar()
        self.neuf_bout = ctk.CTkComboBox(row, variable=self.neuf_bout_var, width=360, values=[])
        self.neuf_bout.pack(side="left", padx=4)

        self._add_poids_fields(f, prefix="neuf")

        rowd = ctk.CTkFrame(f, fg_color="transparent")
        rowd.pack(fill="x", padx=8, pady=4)
        ctk.CTkLabel(rowd, text="Date", width=100, anchor="w").pack(side="left")
        self.neuf_date = ctk.CTkEntry(rowd, width=140)
        self.neuf_date.insert(0, date.today().isoformat())
        self.neuf_date.pack(side="left", padx=4)

        rown = ctk.CTkFrame(f, fg_color="transparent")
        rown.pack(fill="x", padx=8, pady=4)
        ctk.CTkLabel(rown, text="Notes", width=100, anchor="w").pack(side="left")
        self.neuf_notes = ctk.CTkEntry(rown, width=360)
        self.neuf_notes.pack(side="left", padx=4)

        ctk.CTkButton(
            f, text="Enregistrer restitution neuf", width=240, command=self._save_neuf
        ).pack(anchor="w", padx=8, pady=16)

    def _build_usage_tab(self):
        f = self.tab_usage
        ctk.CTkLabel(
            f, text="Restituer une bouteille usagée — tare + poids affiché + CERFA."
        ).pack(anchor="w", padx=8, pady=8)

        row = ctk.CTkFrame(f, fg_color="transparent")
        row.pack(fill="x", padx=8, pady=4)
        ctk.CTkLabel(row, text="Bouteille", width=100, anchor="w").pack(side="left")
        self.usage_bout_var = ctk.StringVar()
        self.usage_bout = ctk.CTkComboBox(
            row, variable=self.usage_bout_var, width=360, values=[], command=self._on_usage_selected
        )
        self.usage_bout.pack(side="left", padx=4)

        self._add_poids_fields(f, prefix="usage")

        rowd = ctk.CTkFrame(f, fg_color="transparent")
        rowd.pack(fill="x", padx=8, pady=4)
        ctk.CTkLabel(rowd, text="Date", width=100, anchor="w").pack(side="left")
        self.usage_date = ctk.CTkEntry(rowd, width=140)
        self.usage_date.insert(0, date.today().isoformat())
        self.usage_date.pack(side="left", padx=4)

        rown = ctk.CTkFrame(f, fg_color="transparent")
        rown.pack(fill="x", padx=8, pady=4)
        ctk.CTkLabel(rown, text="Notes", width=100, anchor="w").pack(side="left")
        self.usage_notes = ctk.CTkEntry(rown, width=360)
        self.usage_notes.pack(side="left", padx=4)

        ctk.CTkLabel(
            f, text="CERFA à rattacher (multi-sélection)", font=ctk.CTkFont(weight="bold")
        ).pack(anchor="w", padx=8, pady=(12, 4))
        self.cerfa_frame = ctk.CTkScrollableFrame(f, height=180)
        self.cerfa_frame.pack(fill="both", expand=True, padx=8, pady=4)

        ctk.CTkButton(
            f, text="Enregistrer restitution usagé", width=240, command=self._save_usage
        ).pack(anchor="w", padx=8, pady=16)

    def _add_poids_fields(self, parent, prefix: str):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", padx=8, pady=4)
        ctk.CTkLabel(row, text="Tare kg *", width=100, anchor="w").pack(side="left")
        tare = ctk.CTkEntry(row, width=100, placeholder_text="obligatoire")
        tare.pack(side="left", padx=4)
        ctk.CTkLabel(row, text="Poids affiché kg *", width=130, anchor="w").pack(
            side="left", padx=(12, 0)
        )
        poids = ctk.CTkEntry(row, width=100, placeholder_text="balance")
        poids.pack(side="left", padx=4)
        kg_lbl = ctk.CTkLabel(row, text="→ kg gaz : —", text_color="gray")
        kg_lbl.pack(side="left", padx=8)

        def _recalc(*_a):
            try:
                tr = float((tare.get() or "").replace(",", "."))
                pw = float((poids.get() or "").replace(",", "."))
                kg_lbl.configure(text=f"→ kg gaz : {round(pw - tr, 3)}")
            except ValueError:
                kg_lbl.configure(text="→ kg gaz : —")

        tare.bind("<KeyRelease>", _recalc)
        poids.bind("<KeyRelease>", _recalc)
        setattr(self, f"{prefix}_tare", tare)
        setattr(self, f"{prefix}_poids", poids)

    def refresh(self):
        iid = self.get_intervenant_id()
        # Neuf en service (attribués ou commun) — on liste ceux du tech + commun avec masse faible prioritaire
        stock = self.db.v_stock("etat='neuf' AND statut='en_service'")
        self._neuf_map = {
            f"{r['numero']} — {r['fluide']} ({r['masse_kg']} kg, {r['detenteur']})": r["numero"]
            for r in stock
        }
        nvals = list(self._neuf_map.keys()) or ["(aucune)"]
        self.neuf_bout.configure(values=nvals)
        self.neuf_bout.set(nvals[0])

        usage = self.db.v_stock("etat='usage' AND statut='en_service'")
        self._usage_map = {
            f"{r['numero']} — {r['fluide']} ({r['masse_kg']} kg, {r['detenteur']})": r["numero"]
            for r in usage
        }
        uvals = list(self._usage_map.keys()) or ["(aucune)"]
        self.usage_bout.configure(values=uvals)
        self.usage_bout.set(uvals[0])

        self._reload_cerfa_checks()

    def _on_usage_selected(self, _value=None):
        self._reload_cerfa_checks()

    def _reload_cerfa_checks(self):
        for w in self.cerfa_frame.winfo_children():
            w.destroy()
        self._cerfa_vars.clear()

        label = self.usage_bout_var.get() or self.usage_bout.get()
        numero = self._usage_map.get(label) if hasattr(self, "_usage_map") else None
        preselected: set[int] = set()
        if numero:
            b = self.db.get_bouteille_by_numero(numero)
            if b:
                linked = self.db.list_cerfa_for_bouteille(int(b["id"]))
                preselected = {int(r["id"]) for r in linked}

        cerfas = self.db.list_cerfa_rattacheables()
        if not cerfas:
            ctk.CTkLabel(
                self.cerfa_frame, text="Aucun CERFA en base.", text_color="gray"
            ).pack(anchor="w", padx=4, pady=8)
            return
        for c in cerfas:
            var = ctk.BooleanVar(value=int(c["id"]) in preselected)
            self._cerfa_vars[int(c["id"])] = var
            txt = f"{c['numero']} — {c['client']} ({c['date_saisie']})"
            ctk.CTkCheckBox(self.cerfa_frame, text=txt, variable=var).pack(
                anchor="w", padx=4, pady=2
            )

    def _parse_poids(self, tare_w, poids_w) -> tuple[float, float]:
        """Retourne (tare, gaz) avec gaz = poids_affiche − tare."""
        tare_s = (tare_w.get() or "").strip()
        poids_s = (poids_w.get() or "").strip()
        if not tare_s:
            raise ValueError("Tare obligatoire.")
        if not poids_s:
            raise ValueError("Poids affiché (balance) obligatoire.")
        try:
            tare = float(tare_s.replace(",", "."))
            poids = float(poids_s.replace(",", "."))
        except ValueError as e:
            raise ValueError("Tare / poids affiché invalides.") from e
        if tare < 0 or poids < 0:
            raise ValueError("Tare et poids affiché doivent être ≥ 0.")
        gaz = round(poids - tare, 6)
        if gaz < -1e-9:
            raise ValueError(f"Poids affiché ({poids}) < tare ({tare}).")
        if gaz < 0:
            gaz = 0.0
        return tare, gaz

    def _save_neuf(self):
        iid = self.get_intervenant_id()
        if not iid:
            show_error(self, "Intervenant non sélectionné.")
            return
        label = self.neuf_bout_var.get() or self.neuf_bout.get()
        numero = self._neuf_map.get(label)
        if not numero:
            show_error(self, "Sélectionnez une bouteille.")
            return
        try:
            tare, gaz = self._parse_poids(self.neuf_tare, self.neuf_poids)
            rid = self.db.create_restitution(
                intervenant_id=iid,
                numero=numero,
                date_iso=self.neuf_date.get().strip(),
                tare_kg=tare,
                gaz_kg=gaz,
                notes=self.neuf_notes.get().strip(),
            )
            show_info(self, f"Restitution neuf #{rid} enregistrée ({numero}).")
            self.refresh()
        except Exception as e:
            show_error(self, str(e))

    def _save_usage(self):
        iid = self.get_intervenant_id()
        if not iid:
            show_error(self, "Intervenant non sélectionné.")
            return
        label = self.usage_bout_var.get() or self.usage_bout.get()
        numero = self._usage_map.get(label)
        if not numero:
            show_error(self, "Sélectionnez une bouteille.")
            return
        cerfa_ids = [cid for cid, var in self._cerfa_vars.items() if var.get()]
        try:
            tare, gaz = self._parse_poids(self.usage_tare, self.usage_poids)
            rid = self.db.create_restitution(
                intervenant_id=iid,
                numero=numero,
                date_iso=self.usage_date.get().strip(),
                tare_kg=tare,
                gaz_kg=gaz,
                notes=self.usage_notes.get().strip(),
                cerfa_ids=cerfa_ids,
            )
            msg = f"Restitution usagé #{rid} enregistrée ({numero})."
            if cerfa_ids:
                msg += f"\n{len(cerfa_ids)} CERFA rattaché(s)."
            else:
                msg += "\nAucun CERFA rattaché (vous pourrez pointer plus tard)."
            show_info(self, msg)
            self.refresh()
        except Exception as e:
            show_error(self, str(e))
