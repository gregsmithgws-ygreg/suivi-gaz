"""Écran Intervention : charge neuf + récup usagé."""
from __future__ import annotations

from datetime import date
from typing import Callable, Optional

import customtkinter as ctk

from app.widgets import show_error, show_info, ask_string
from db import Database


class InterventionScreen(ctk.CTkFrame):
    def __init__(self, master, db: Database, get_intervenant_id: Callable[[], Optional[int]], **kwargs):
        super().__init__(master, **kwargs)
        self.db = db
        self.get_intervenant_id = get_intervenant_id
        self._charges: list[dict] = []
        self._recup: list[dict] = []
        self._build()

    def _build(self):
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=16, pady=(16, 8))
        ctk.CTkLabel(
            top, text="Nouvelle intervention", font=ctk.CTkFont(size=20, weight="bold")
        ).pack(side="left")
        ctk.CTkButton(top, text="Rafraîchir listes", width=130, command=self.refresh).pack(
            side="right"
        )

        form = ctk.CTkScrollableFrame(self)
        form.pack(fill="both", expand=True, padx=16, pady=8)

        # Date / client / machine
        row1 = ctk.CTkFrame(form, fg_color="transparent")
        row1.pack(fill="x", pady=4)
        ctk.CTkLabel(row1, text="Date", width=100, anchor="w").pack(side="left")
        self.date_entry = ctk.CTkEntry(row1, width=140)
        self.date_entry.insert(0, date.today().isoformat())
        self.date_entry.pack(side="left", padx=4)

        row2 = ctk.CTkFrame(form, fg_color="transparent")
        row2.pack(fill="x", pady=4)
        ctk.CTkLabel(row2, text="Client", width=100, anchor="w").pack(side="left")
        self.client_var = ctk.StringVar()
        self.client_combo = ctk.CTkComboBox(row2, variable=self.client_var, width=280, values=[])
        self.client_combo.pack(side="left", padx=4)
        ctk.CTkButton(row2, text="+ Client", width=90, command=self._add_client).pack(
            side="left", padx=4
        )

        row3 = ctk.CTkFrame(form, fg_color="transparent")
        row3.pack(fill="x", pady=4)
        ctk.CTkLabel(row3, text="Machine", width=100, anchor="w").pack(side="left")
        self.machine_entry = ctk.CTkEntry(row3, width=280, placeholder_text="Équipement / SN")
        self.machine_entry.pack(side="left", padx=4)

        row4 = ctk.CTkFrame(form, fg_color="transparent")
        row4.pack(fill="x", pady=4)
        ctk.CTkLabel(row4, text="Notes", width=100, anchor="w").pack(side="left")
        self.notes_entry = ctk.CTkEntry(row4, width=400)
        self.notes_entry.pack(side="left", padx=4)

        # --- Charge neuf ---
        ctk.CTkLabel(
            form, text="Charge gaz neuf", font=ctk.CTkFont(size=15, weight="bold")
        ).pack(anchor="w", pady=(16, 4))
        ch = ctk.CTkFrame(form, corner_radius=8)
        ch.pack(fill="x", pady=4)
        inner = ctk.CTkFrame(ch, fg_color="transparent")
        inner.pack(fill="x", padx=8, pady=8)
        ctk.CTkLabel(inner, text="Bouteille").pack(side="left")
        self.charge_bout_var = ctk.StringVar()
        self.charge_bout = ctk.CTkComboBox(inner, variable=self.charge_bout_var, width=320, values=[])
        self.charge_bout.pack(side="left", padx=6)
        ctk.CTkLabel(inner, text="kg").pack(side="left")
        self.charge_kg = ctk.CTkEntry(inner, width=80)
        self.charge_kg.pack(side="left", padx=4)
        ctk.CTkButton(inner, text="Ajouter", width=90, command=self._add_charge).pack(
            side="left", padx=6
        )
        self.charge_list = ctk.CTkTextbox(form, height=80)
        self.charge_list.pack(fill="x", pady=4)
        self.charge_list.configure(state="disabled")

        # --- Récup usagé ---
        ctk.CTkLabel(
            form, text="Récupération gaz usagé", font=ctk.CTkFont(size=15, weight="bold")
        ).pack(anchor="w", pady=(16, 4))
        rc = ctk.CTkFrame(form, corner_radius=8)
        rc.pack(fill="x", pady=4)
        r1 = ctk.CTkFrame(rc, fg_color="transparent")
        r1.pack(fill="x", padx=8, pady=6)
        ctk.CTkLabel(r1, text="Bouteille usagée").pack(side="left")
        self.recup_bout_var = ctk.StringVar()
        self.recup_bout = ctk.CTkComboBox(r1, variable=self.recup_bout_var, width=280, values=[])
        self.recup_bout.pack(side="left", padx=6)
        ctk.CTkButton(r1, text="+ Nouvelle", width=100, command=self._new_usage_bottle).pack(
            side="left", padx=4
        )

        r2 = ctk.CTkFrame(rc, fg_color="transparent")
        r2.pack(fill="x", padx=8, pady=6)
        ctk.CTkLabel(r2, text="kg récup").pack(side="left")
        self.recup_kg = ctk.CTkEntry(r2, width=80)
        self.recup_kg.pack(side="left", padx=4)
        ctk.CTkLabel(r2, text="N° CERFA").pack(side="left", padx=(12, 0))
        self.cerfa_entry = ctk.CTkEntry(r2, width=160)
        self.cerfa_entry.pack(side="left", padx=4)
        ctk.CTkButton(r2, text="Ajouter", width=90, command=self._add_recup).pack(
            side="left", padx=6
        )
        self.recup_list = ctk.CTkTextbox(form, height=80)
        self.recup_list.pack(fill="x", pady=4)
        self.recup_list.configure(state="disabled")

        # Save
        bot = ctk.CTkFrame(self, fg_color="transparent")
        bot.pack(fill="x", padx=16, pady=12)
        ctk.CTkButton(
            bot, text="Enregistrer l'intervention", width=220, height=36, command=self._save
        ).pack(side="left")
        ctk.CTkButton(
            bot, text="Réinitialiser", width=120, fg_color="gray", command=self._reset
        ).pack(side="left", padx=8)

        self._bout_neuf_map: dict[str, int] = {}
        self._bout_usage_map: dict[str, int] = {}
        self._client_map: dict[str, int] = {}

    def refresh(self):
        clients = self.db.list_clients()
        self._client_map = {r["nom"]: int(r["id"]) for r in clients}
        names = list(self._client_map.keys()) or ["(aucun)"]
        self.client_combo.configure(values=names)
        if names and names[0] != "(aucun)":
            self.client_combo.set(names[0])

        neuf = self.db.list_bouteilles_neuf_disponibles()
        self._bout_neuf_map = {
            f"{r['numero']} — {r['fluide']} ({r['masse_kg']} kg, {r['detenteur']})": int(r["id"])
            for r in neuf
        }
        vals = list(self._bout_neuf_map.keys()) or ["(aucune bouteille neuf)"]
        self.charge_bout.configure(values=vals)
        self.charge_bout.set(vals[0])

        iid = self.get_intervenant_id()
        usage = self.db.list_bouteilles_usage_disponibles(iid)
        self._bout_usage_map = {
            f"{r['numero']} — {r['fluide']} ({r['masse_kg']} kg)": int(r["id"])
            for r in usage
        }
        uvals = list(self._bout_usage_map.keys()) or ["(créer une bouteille usagée)"]
        self.recup_bout.configure(values=uvals)
        self.recup_bout.set(uvals[0])

    def _add_client(self):
        nom = ask_string(self, "Nouveau client", "Nom du client :")
        if not nom or not nom.strip():
            return
        adresse = ask_string(self, "Nouveau client", "Adresse (optionnel) :") or ""
        try:
            self.db.create_client(nom.strip(), adresse.strip())
            self.refresh()
            self.client_combo.set(nom.strip())
            show_info(self, f"Client « {nom.strip()} » créé.")
        except Exception as e:
            show_error(self, str(e))

    def _new_usage_bottle(self):
        fluides = self.db.list_fluides()
        if not fluides:
            show_error(
                self,
                "Aucun fluide en base. Ajoutez-en d'abord via Inventaire* → Fluides.",
            )
            return
        labels = [
            f"{r['code']}  [{r['famille'] or '?'} · PRG {r['prg'] if r['prg'] is not None else '—'}]"
            for r in fluides
        ]
        label_to_id = {lab: int(r["id"]) for lab, r in zip(labels, fluides)}

        win = ctk.CTkToplevel(self)
        win.title("Nouvelle bouteille usagée")
        win.geometry("480x360")
        win.transient(self)
        win.grab_set()
        ctk.CTkLabel(
            win,
            text="Bouteille récup — tare + poids affiché (vide ⇒ poids ≈ tare)",
            font=ctk.CTkFont(weight="bold"),
        ).pack(padx=16, pady=(16, 8), anchor="w")

        form = ctk.CTkFrame(win, fg_color="transparent")
        form.pack(fill="x", padx=16)

        ctk.CTkLabel(form, text="N° / SN *", width=140, anchor="w").grid(
            row=0, column=0, sticky="w", pady=4
        )
        num_ent = ctk.CTkEntry(form, width=260)
        num_ent.grid(row=0, column=1, pady=4)

        ctk.CTkLabel(form, text="Fluide *", width=140, anchor="w").grid(
            row=1, column=0, sticky="w", pady=4
        )
        flu_var = ctk.StringVar(value=labels[0])
        ctk.CTkComboBox(form, values=labels, variable=flu_var, width=260).grid(
            row=1, column=1, pady=4
        )

        ctk.CTkLabel(form, text="Tare kg *", width=140, anchor="w").grid(
            row=2, column=0, sticky="w", pady=4
        )
        tare_ent = ctk.CTkEntry(form, width=260, placeholder_text="obligatoire")
        tare_ent.grid(row=2, column=1, pady=4)

        ctk.CTkLabel(form, text="Poids affiché kg *", width=140, anchor="w").grid(
            row=3, column=0, sticky="w", pady=4
        )
        poids_ent = ctk.CTkEntry(
            form, width=260, placeholder_text="balance (vide ≈ tare)"
        )
        poids_ent.grid(row=3, column=1, pady=4)

        def save():
            numero = num_ent.get().strip()
            if not numero:
                show_error(win, "N° / SN obligatoire.")
                return
            tare_s = (tare_ent.get() or "").strip()
            poids_s = (poids_ent.get() or "").strip()
            if not tare_s:
                show_error(win, "Tare obligatoire.")
                return
            if not poids_s:
                show_error(win, "Poids affiché (balance) obligatoire.")
                return
            try:
                tare = float(tare_s.replace(",", "."))
                poids = float(poids_s.replace(",", "."))
            except ValueError:
                show_error(win, "Tare / poids invalides.")
                return
            fid = label_to_id.get(flu_var.get())
            if not fid:
                show_error(win, "Fluide invalide.")
                return
            iid = self.get_intervenant_id()
            try:
                bid = self.db.create_bouteille(
                    numero=numero,
                    fluide_id=fid,
                    etat="usage",
                    tare_kg=tare,
                    poids_affiche_kg=poids,
                    detenteur_id=iid,
                    intervenant_id=iid,
                    motif="création récup (intervention)",
                )
            except Exception as e:
                show_error(win, str(e))
                return
            win.destroy()
            self.refresh()
            for label, i in self._bout_usage_map.items():
                if i == bid:
                    self.recup_bout.set(label)
                    break
            kg = round(poids - tare, 3)
            show_info(self, f"Bouteille usagée {numero} créée — {kg} kg gaz.")

        ctk.CTkButton(win, text="Créer", width=120, command=save).pack(pady=20)

    def _refresh_charge_list(self):
        self.charge_list.configure(state="normal")
        self.charge_list.delete("1.0", "end")
        for i, c in enumerate(self._charges, 1):
            self.charge_list.insert(
                "end", f"{i}. bouteille #{c['bouteille_id']} — {c['masse_kg']} kg\n"
            )
        self.charge_list.configure(state="disabled")

    def _refresh_recup_list(self):
        self.recup_list.configure(state="normal")
        self.recup_list.delete("1.0", "end")
        for i, r in enumerate(self._recup, 1):
            self.recup_list.insert(
                "end",
                f"{i}. bouteille #{r['bouteille_id']} — {r['masse_kg']} kg — CERFA {r['cerfa_numero']}\n",
            )
        self.recup_list.configure(state="disabled")

    def _add_charge(self):
        label = self.charge_bout_var.get() or self.charge_bout.get()
        bid = self._bout_neuf_map.get(label)
        if not bid:
            show_error(self, "Sélectionnez une bouteille neuf.")
            return
        try:
            kg = float((self.charge_kg.get() or "").replace(",", "."))
        except ValueError:
            show_error(self, "Masse kg invalide.")
            return
        if kg <= 0:
            show_error(self, "Masse doit être > 0.")
            return
        self._charges.append({"bouteille_id": bid, "masse_kg": kg, "label": label})
        self.charge_kg.delete(0, "end")
        self._refresh_charge_list()

    def _add_recup(self):
        label = self.recup_bout_var.get() or self.recup_bout.get()
        bid = self._bout_usage_map.get(label)
        if not bid:
            show_error(self, "Sélectionnez ou créez une bouteille usagée.")
            return
        try:
            kg = float((self.recup_kg.get() or "").replace(",", "."))
        except ValueError:
            show_error(self, "Masse kg invalide.")
            return
        cerfa = (self.cerfa_entry.get() or "").strip()
        if not cerfa:
            show_error(self, "N° CERFA obligatoire.")
            return
        self._recup.append(
            {"bouteille_id": bid, "masse_kg": kg, "cerfa_numero": cerfa, "label": label}
        )
        self.recup_kg.delete(0, "end")
        self.cerfa_entry.delete(0, "end")
        self._refresh_recup_list()

    def _reset(self):
        self._charges.clear()
        self._recup.clear()
        self._refresh_charge_list()
        self._refresh_recup_list()
        self.date_entry.delete(0, "end")
        self.date_entry.insert(0, date.today().isoformat())
        self.machine_entry.delete(0, "end")
        self.notes_entry.delete(0, "end")
        self.refresh()

    def _save(self):
        iid = self.get_intervenant_id()
        if not iid:
            show_error(self, "Intervenant non sélectionné.")
            return
        client_name = self.client_var.get() or self.client_combo.get()
        cid = self._client_map.get(client_name)
        if not cid:
            show_error(self, "Sélectionnez un client.")
            return
        if not self._charges and not self._recup:
            show_error(self, "Ajoutez au moins une ligne charge ou récup.")
            return
        try:
            new_id = self.db.create_intervention(
                intervenant_id=iid,
                client_id=cid,
                date_iso=self.date_entry.get().strip(),
                equipement=self.machine_entry.get().strip(),
                notes=self.notes_entry.get().strip(),
                charges=self._charges,
                recup=self._recup,
            )
            show_info(self, f"Intervention #{new_id} enregistrée.")
            self._reset()
        except Exception as e:
            show_error(self, str(e))
