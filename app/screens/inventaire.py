"""Écran Inventaire* (protégé par mdp) : stock, fluides, achats, ajustements, exports, CERFA."""
from __future__ import annotations

from datetime import date
from typing import Callable, Optional

import customtkinter as ctk

from app.widgets import ask_string, confirm, show_error, show_info, show_warning
from db import Database


class InventaireScreen(ctk.CTkFrame):
    def __init__(self, master, db: Database, get_intervenant_id: Callable[[], Optional[int]], **kwargs):
        super().__init__(master, **kwargs)
        self.db = db
        self.get_intervenant_id = get_intervenant_id
        self._unlocked = False
        self._cerfa_vars: dict[tuple[int, int], ctk.BooleanVar] = {}
        self._build_locked()

    def _clear(self):
        for w in self.winfo_children():
            w.destroy()

    def _build_locked(self):
        self._clear()
        self._unlocked = False
        box = ctk.CTkFrame(self, corner_radius=12)
        box.place(relx=0.5, rely=0.4, anchor="center")
        ctk.CTkLabel(
            box, text="Inventaire *", font=ctk.CTkFont(size=20, weight="bold")
        ).pack(padx=40, pady=(24, 4))
        ctk.CTkLabel(
            box, text="Zone réservée — mot de passe requis", text_color="gray"
        ).pack(pady=(0, 12))
        self.mdp_entry = ctk.CTkEntry(box, width=220, show="*", placeholder_text="Mot de passe")
        self.mdp_entry.pack(pady=4)
        self.mdp_entry.bind("<Return>", lambda e: self._try_unlock())
        ctk.CTkButton(box, text="Déverrouiller", width=180, command=self._try_unlock).pack(
            pady=(12, 24)
        )

    def _try_unlock(self):
        if not self.db.mdp_inventaire_defini():
            show_error(
                self,
                "Aucun mot de passe Inventaire* n’est défini.\n"
                "Définissez-le au premier accès à Inventaire* dans l’interface web "
                "(python run_web.py), ou relancez init_db.py avec la variable "
                "SUIVI_INVENTAIRE_PWD.",
            )
            return
        mdp = self.mdp_entry.get()
        if self.db.check_mdp_inventaire(mdp):
            self._unlocked = True
            self._build_unlocked()
            self.refresh()
        else:
            show_error(self, "Mot de passe incorrect.")

    def lock(self):
        self._build_locked()

    def _build_unlocked(self):
        self._clear()
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=16, pady=(16, 4))
        ctk.CTkLabel(
            top, text="Inventaire *", font=ctk.CTkFont(size=20, weight="bold")
        ).pack(side="left")
        ctk.CTkButton(top, text="Verrouiller", width=110, fg_color="gray", command=self.lock).pack(
            side="right", padx=4
        )
        ctk.CTkButton(top, text="Rafraîchir", width=100, command=self.refresh).pack(
            side="right", padx=4
        )

        self.tabs = ctk.CTkTabview(self)
        self.tabs.pack(fill="both", expand=True, padx=12, pady=8)

        self.tab_stock = self.tabs.add("Stock")
        self.tab_fluides = self.tabs.add("Fluides")
        self.tab_achat = self.tabs.add("Achat bouteille")
        self.tab_ajust = self.tabs.add("Ajustements")
        self.tab_export = self.tabs.add("Exports")
        self.tab_cerfa = self.tabs.add("Pointage CERFA")

        self._build_stock()
        self._build_fluides()
        self._build_achat()
        self._build_ajust()
        self._build_export()
        self._build_cerfa()

    # ---- Stock ----
    def _build_stock(self):
        self.stock_table = ctk.CTkScrollableFrame(self.tab_stock)
        self.stock_table.pack(fill="both", expand=True, padx=8, pady=8)

    def _refresh_stock(self):
        for w in self.stock_table.winfo_children():
            w.destroy()
        header = ctk.CTkFrame(self.stock_table, fg_color=("gray80", "gray25"))
        header.pack(fill="x", pady=(0, 4))
        cols = [
            ("N°", 110),
            ("Fluide", 70),
            ("État", 60),
            ("Détenteur", 80),
            ("Masse kg", 80),
            ("Statut", 90),
        ]
        for t, w in cols:
            ctk.CTkLabel(header, text=t, width=w, anchor="w").pack(side="left", padx=4, pady=4)

        rows = self.db.v_stock()
        if not rows:
            ctk.CTkLabel(
                self.stock_table,
                text="Stock vide — créez des bouteilles (onglet Achat) à partir du référentiel fluides.",
                text_color="gray",
            ).pack(pady=20)
            return
        for r in rows:
            line = ctk.CTkFrame(self.stock_table, fg_color="transparent")
            line.pack(fill="x", pady=1)
            for val, w in [
                (r["numero"], 110),
                (r["fluide"], 70),
                (r["etat"], 60),
                (r["detenteur"], 80),
                (r["masse_kg"], 80),
                (r["statut"], 90),
            ]:
                ctk.CTkLabel(line, text=str(val), width=w, anchor="w").pack(
                    side="left", padx=4
                )

    # ---- Fluides ----
    def _build_fluides(self):
        f = self.tab_fluides
        bar = ctk.CTkFrame(f, fg_color="transparent")
        bar.pack(fill="x", padx=8, pady=8)
        ctk.CTkButton(bar, text="+ Ajouter fluide", width=140, command=self._add_fluide).pack(
            side="left", padx=4
        )
        ctk.CTkButton(bar, text="Modifier", width=100, command=self._edit_fluide).pack(
            side="left", padx=4
        )
        ctk.CTkButton(
            bar, text="Supprimer", width=100, fg_color="#8B0000", command=self._del_fluide
        ).pack(side="left", padx=4)
        self.fluide_list = ctk.CTkScrollableFrame(f, height=300)
        self.fluide_list.pack(fill="both", expand=True, padx=8, pady=8)
        self._fluide_selected: Optional[int] = None

    def _refresh_fluides(self):
        for w in self.fluide_list.winfo_children():
            w.destroy()
        self._fluide_selected = None
        rows = self.db.list_fluides(actifs_only=False)
        if not rows:
            ctk.CTkLabel(
                self.fluide_list,
                text="Aucun fluide en référentiel.",
                text_color="gray",
            ).pack(pady=16)
            return
        header = ctk.CTkFrame(self.fluide_list, fg_color=("gray80", "gray25"))
        header.pack(fill="x", pady=(0, 4))
        for t, w in [
            ("Code", 90),
            ("Famille", 70),
            ("PRG", 70),
            ("Nom", 220),
            ("Actif", 50),
        ]:
            ctk.CTkLabel(header, text=t, width=w, anchor="w").pack(side="left", padx=4, pady=4)
        for r in rows:
            fid = int(r["id"])
            line = ctk.CTkFrame(self.fluide_list, fg_color="transparent")
            line.pack(fill="x", pady=1)
            btn = ctk.CTkButton(
                line,
                text=str(r["code"]),
                width=90,
                anchor="w",
                fg_color=("gray75", "gray30"),
                command=lambda i=fid: self._select_fluide(i),
            )
            btn.pack(side="left", padx=4)
            for val, w in [
                (r["famille"] or "—", 70),
                (r["prg"] if r["prg"] is not None else "—", 70),
                (r["nom"] or "", 220),
                ("oui" if r["actif"] else "non", 50),
            ]:
                ctk.CTkLabel(line, text=str(val), width=w, anchor="w").pack(
                    side="left", padx=4
                )

    def _select_fluide(self, fid: int):
        self._fluide_selected = fid

    def _add_fluide(self):
        code = ask_string(self, "Nouveau fluide", "Code fluide (ex. R-32) :")
        if not code:
            return
        nom = ask_string(self, "Nouveau fluide", "Nom / libellé (optionnel) :") or ""
        famille = ask_string(
            self,
            "Nouveau fluide",
            "Famille (HFC, HFO, HCFC, HC, CO2, NH3, autre) :",
        ) or ""
        prg_s = ask_string(self, "Nouveau fluide", "PRG / GWP (entier, optionnel) :") or ""
        prg = int(prg_s) if prg_s.strip().lstrip("-").isdigit() else None
        ashrae = ask_string(self, "Nouveau fluide", "ASHRAE (optionnel, défaut = code) :") or ""
        formule = ask_string(self, "Nouveau fluide", "Formule / composition (optionnel) :") or ""
        try:
            self.db.create_fluide(
                code,
                nom,
                prg,
                famille=famille,
                ashrae=ashrae or code.strip(),
                formule=formule,
            )
            show_info(self, f"Fluide {code.strip().upper()} ajouté.")
            self.refresh()
        except Exception as e:
            show_error(self, str(e))

    def _edit_fluide(self):
        if not self._fluide_selected:
            show_error(self, "Sélectionnez un fluide dans la liste (clic sur le code).")
            return
        row = self.db.fetchone("SELECT * FROM fluides WHERE id=?", (self._fluide_selected,))
        if not row:
            return
        code = ask_string(self, "Modifier fluide", f"Code [{row['code']}] :") or row["code"]
        nom = ask_string(self, "Modifier fluide", f"Nom [{row['nom'] or ''}] :")
        if nom is None:
            nom = row["nom"] or ""
        famille = ask_string(
            self,
            "Modifier fluide",
            f"Famille [{row['famille'] or ''}] (HFC/HFO/HCFC/HC/CO2/NH3/autre) :",
        )
        if famille is None:
            famille = row["famille"] or ""
        prg_s = ask_string(
            self, "Modifier fluide", f"PRG/GWP [{row['prg'] if row['prg'] is not None else ''}] :"
        )
        if prg_s is None:
            prg = row["prg"]
        elif prg_s.strip() == "":
            prg = None
        elif prg_s.strip().lstrip("-").isdigit():
            prg = int(prg_s)
        else:
            show_error(self, "PRG invalide.")
            return
        ashrae = ask_string(
            self, "Modifier fluide", f"ASHRAE [{row['ashrae'] or ''}] :"
        )
        if ashrae is None:
            ashrae = row["ashrae"] or ""
        formule = ask_string(
            self, "Modifier fluide", f"Formule [{row['formule'] or ''}] :"
        )
        if formule is None:
            formule = row["formule"] or ""
        actif_s = ask_string(
            self,
            "Modifier fluide",
            f"Actif 1/0 [{1 if row['actif'] else 0}] :",
        )
        if actif_s is None or actif_s.strip() == "":
            actif = int(row["actif"] or 0)
        elif actif_s.strip() in ("0", "1"):
            actif = int(actif_s.strip())
        else:
            show_error(self, "Actif doit être 0 ou 1.")
            return
        try:
            self.db.update_fluide(
                self._fluide_selected,
                code,
                nom,
                prg,
                famille=famille,
                ashrae=ashrae,
                formule=formule,
                actif=actif,
            )
            show_info(self, "Fluide mis à jour.")
            self.refresh()
        except Exception as e:
            show_error(self, str(e))

    def _del_fluide(self):
        if not self._fluide_selected:
            show_error(self, "Sélectionnez un fluide.")
            return
        if not confirm(self, "Supprimer ce fluide ?"):
            return
        try:
            self.db.delete_fluide(self._fluide_selected)
            show_info(self, "Fluide supprimé.")
            self.refresh()
        except Exception as e:
            show_error(self, str(e))

    # ---- Achat ----
    def _build_achat(self):
        f = self.tab_achat
        ctk.CTkLabel(
            f, text="Ajouter une bouteille — tare + poids affiché balance (obligatoires)", font=ctk.CTkFont(weight="bold")
        ).pack(anchor="w", padx=12, pady=(12, 8))

        def row(label):
            r = ctk.CTkFrame(f, fg_color="transparent")
            r.pack(fill="x", padx=12, pady=4)
            ctk.CTkLabel(r, text=label, width=140, anchor="w").pack(side="left")
            return r

        r = row("N° bouteille")
        self.achat_num = ctk.CTkEntry(r, width=200)
        self.achat_num.pack(side="left")

        r = row("Fluide")
        self.achat_fluide_var = ctk.StringVar()
        self.achat_fluide = ctk.CTkComboBox(r, variable=self.achat_fluide_var, width=200, values=[])
        self.achat_fluide.pack(side="left")

        r = row("État")
        self.achat_etat = ctk.CTkComboBox(r, values=["neuf", "usage"], width=200)
        self.achat_etat.set("neuf")
        self.achat_etat.pack(side="left")

        r = row("Tare kg *")
        self.achat_tare = ctk.CTkEntry(r, width=200, placeholder_text="obligatoire")
        self.achat_tare.pack(side="left")

        r = row("Poids affiché kg *")
        self.achat_poids = ctk.CTkEntry(
            r, width=200, placeholder_text="lecture balance (gaz+tare)"
        )
        self.achat_poids.pack(side="left")
        ctk.CTkLabel(
            r, text="  kg gaz = poids − tare", text_color="gray"
        ).pack(side="left", padx=8)

        r = row("Capacité kg")
        self.achat_capa = ctk.CTkEntry(r, width=200)
        self.achat_capa.pack(side="left")

        r = row("Détenteur")
        self.achat_det_var = ctk.StringVar()
        self.achat_det = ctk.CTkComboBox(r, variable=self.achat_det_var, width=200, values=[])
        self.achat_det.pack(side="left")

        r = row("Date")
        self.achat_date = ctk.CTkEntry(r, width=200)
        self.achat_date.insert(0, date.today().isoformat())
        self.achat_date.pack(side="left")

        ctk.CTkButton(f, text="Enregistrer l'achat", width=200, command=self._save_achat).pack(
            anchor="w", padx=12, pady=16
        )

    def _refresh_achat_lists(self):
        fluides = self.db.list_fluides(actifs_only=True)
        labels = [
            f"{r['code']}  [{r['famille'] or '?'} · PRG {r['prg'] if r['prg'] is not None else '—'}]"
            for r in fluides
        ] or ["(aucun fluide)"]
        self._fluide_code_map = {
            f"{r['code']}  [{r['famille'] or '?'} · PRG {r['prg'] if r['prg'] is not None else '—'}]": int(r["id"])
            for r in fluides
        }
        # fallback: aussi par code seul
        for r in fluides:
            self._fluide_code_map[r["code"]] = int(r["id"])
        codes = labels
        self.achat_fluide.configure(values=codes)
        self.achat_fluide.set(codes[0])

        inters = self.db.list_intervenants()
        opts = ["COMMUN (stock global)"] + [f"{r['nom']} ({r['initiales']})" for r in inters]
        self._det_map = {"COMMUN (stock global)": None}
        for r in inters:
            self._det_map[f"{r['nom']} ({r['initiales']})"] = int(r["id"])
        self.achat_det.configure(values=opts)
        self.achat_det.set(opts[0])

    def _save_achat(self):
        num = (self.achat_num.get() or "").strip()
        if not num:
            show_error(self, "N° bouteille obligatoire.")
            return
        code = self.achat_fluide_var.get() or self.achat_fluide.get()
        fid = self._fluide_code_map.get(code)
        if not fid:
            show_error(self, "Sélectionnez un fluide (créez-en un d'abord).")
            return
        tare_s = (self.achat_tare.get() or "").strip()
        poids_s = (self.achat_poids.get() or "").strip()
        if not tare_s:
            show_error(self, "Tare obligatoire.")
            return
        if not poids_s:
            show_error(self, "Poids affiché (balance) obligatoire.")
            return
        try:
            tare = float(tare_s.replace(",", "."))
            poids = float(poids_s.replace(",", "."))
            capa_s = (self.achat_capa.get() or "").strip()
            capa = float(capa_s.replace(",", ".")) if capa_s else None
        except ValueError:
            show_error(self, "Valeurs numériques invalides.")
            return
        det_label = self.achat_det_var.get() or self.achat_det.get()
        det = self._det_map.get(det_label)
        iid = self.get_intervenant_id()
        try:
            bid = self.db.create_bouteille(
                numero=num,
                fluide_id=fid,
                etat=self.achat_etat.get(),
                capacite_kg=capa,
                tare_kg=tare,
                poids_affiche_kg=poids,
                detenteur_id=det,
                date_mvt=self.achat_date.get().strip(),
                intervenant_id=iid,
                motif="achat",
            )
            kg = round(poids - tare, 3)
            show_info(self, f"Bouteille #{bid} ({num}) créée — {kg} kg gaz (poids {poids} − tare {tare}).")
            self.achat_num.delete(0, "end")
            self.achat_tare.delete(0, "end")
            self.achat_poids.delete(0, "end")
            self.refresh()
        except Exception as e:
            show_error(self, str(e))

    # ---- Ajustements ----
    def _build_ajust(self):
        f = self.tab_ajust
        ctk.CTkLabel(
            f,
            text="Ajustement surplus / perte rattaché à un inventaire juin ou décembre",
            wraplength=600,
        ).pack(anchor="w", padx=12, pady=(12, 8))

        def row(label):
            r = ctk.CTkFrame(f, fg_color="transparent")
            r.pack(fill="x", padx=12, pady=4)
            ctk.CTkLabel(r, text=label, width=160, anchor="w").pack(side="left")
            return r

        r = row("Bouteille")
        self.ajust_bout_var = ctk.StringVar()
        self.ajust_bout = ctk.CTkComboBox(r, variable=self.ajust_bout_var, width=320, values=[])
        self.ajust_bout.pack(side="left")

        r = row("Type")
        self.ajust_type = ctk.CTkComboBox(
            r, values=["ajust_surplus", "ajust_perte"], width=200
        )
        self.ajust_type.set("ajust_perte")
        self.ajust_type.pack(side="left")

        r = row("Masse |Δ| kg")
        self.ajust_masse = ctk.CTkEntry(r, width=120)
        self.ajust_masse.pack(side="left")

        r = row("Période")
        self.ajust_periode = ctk.CTkComboBox(r, values=["juin", "decembre"], width=140)
        self.ajust_periode.set("juin" if date.today().month <= 6 else "decembre")
        self.ajust_periode.pack(side="left")

        r = row("Année")
        self.ajust_annee = ctk.CTkEntry(r, width=100)
        self.ajust_annee.insert(0, str(date.today().year))
        self.ajust_annee.pack(side="left")

        r = row("Motif")
        self.ajust_motif = ctk.CTkEntry(r, width=320)
        self.ajust_motif.pack(side="left")

        ctk.CTkButton(
            f, text="Enregistrer l'ajustement", width=220, command=self._save_ajust
        ).pack(anchor="w", padx=12, pady=16)

        ctk.CTkLabel(f, text="Inventaires existants", font=ctk.CTkFont(weight="bold")).pack(
            anchor="w", padx=12, pady=(8, 4)
        )
        self.inv_list = ctk.CTkTextbox(f, height=120)
        self.inv_list.pack(fill="x", padx=12, pady=4)
        self.inv_list.configure(state="disabled")

    def _refresh_ajust(self):
        stock = self.db.v_stock("statut='en_service'")
        self._ajust_map = {
            f"{r['numero']} — {r['fluide']} ({r['masse_kg']} kg)": int(r["id"])
            for r in stock
        }
        vals = list(self._ajust_map.keys()) or ["(aucune)"]
        self.ajust_bout.configure(values=vals)
        self.ajust_bout.set(vals[0])

        invs = self.db.list_inventaires()
        self.inv_list.configure(state="normal")
        self.inv_list.delete("1.0", "end")
        if not invs:
            self.inv_list.insert("end", "Aucun inventaire créé pour l'instant.\n")
        else:
            for i in invs:
                clot = "clôturé" if i["cloture"] else "ouvert"
                self.inv_list.insert(
                    "end", f"#{i['id']} {i['periode']} {i['annee']} ({i['date']}) — {clot}\n"
                )
        self.inv_list.configure(state="disabled")

    def _save_ajust(self):
        label = self.ajust_bout_var.get() or self.ajust_bout.get()
        bid = self._ajust_map.get(label)
        if not bid:
            show_error(self, "Sélectionnez une bouteille.")
            return
        try:
            masse = float((self.ajust_masse.get() or "").replace(",", "."))
            annee = int(self.ajust_annee.get().strip())
        except ValueError:
            show_error(self, "Masse ou année invalide.")
            return
        try:
            inv_id = self.db.get_or_create_inventaire(self.ajust_periode.get(), annee)
            self.db.ajustement(
                bouteille_id=bid,
                inventaire_id=inv_id,
                type_ajust=self.ajust_type.get(),
                delta_abs_kg=masse,
                intervenant_id=self.get_intervenant_id(),
                motif=self.ajust_motif.get().strip(),
            )
            show_info(
                self,
                f"Ajustement enregistré (inventaire #{inv_id} {self.ajust_periode.get()} {annee}).",
            )
            self.ajust_masse.delete(0, "end")
            self.refresh()
        except Exception as e:
            show_error(self, str(e))

    # ---- Exports ----
    def _build_export(self):
        f = self.tab_export
        ctk.CTkLabel(
            f,
            text="Exports CSV → dossier exports/ (formats simples). "
            "L'export Trackdéchets n'est jamais bloqué si des originaux CERFA manquent.",
            wraplength=640,
            justify="left",
        ).pack(anchor="w", padx=12, pady=12)

        for typ, label in [
            ("compta", "Export Compta (totaux par fluide/état)"),
            ("logistique", "Export Logistique (détail bouteilles)"),
            ("trackdechets", "Export Trackdéchets (usagé + alerte CERFA)"),
        ]:
            ctk.CTkButton(
                f,
                text=label,
                width=360,
                command=lambda t=typ: self._do_export(t),
            ).pack(anchor="w", padx=12, pady=6)

        self.export_log = ctk.CTkTextbox(f, height=160)
        self.export_log.pack(fill="x", padx=12, pady=12)
        self.export_log.configure(state="disabled")

    def _do_export(self, typ: str):
        try:
            path, n, nb_av, avert = self.db.export_csv(typ, self.get_intervenant_id())
            msg = f"Export {typ} : {n} ligne(s)\nFichier : {path}"
            if nb_av:
                show_warning(self, f"{msg}\n\n⚠ {avert}")
            else:
                show_info(self, msg)
            self.refresh()
        except Exception as e:
            show_error(self, str(e))

    def _refresh_export_log(self):
        rows = self.db.fetchall(
            "SELECT * FROM exports_log ORDER BY id DESC LIMIT 20"
        )
        self.export_log.configure(state="normal")
        self.export_log.delete("1.0", "end")
        if not rows:
            self.export_log.insert("end", "Aucun export pour l'instant.\n")
        else:
            for r in rows:
                line = f"{r['horodatage']} | {r['type']} | {r['fichier']} | {r['nb_lignes']} lignes"
                if r["nb_avertissements"]:
                    line += f" | ⚠ {r['nb_avertissements']} — {r['avertissement'] or ''}"
                self.export_log.insert("end", line + "\n")
        self.export_log.configure(state="disabled")

    # ---- CERFA ----
    def _build_cerfa(self):
        f = self.tab_cerfa
        bar = ctk.CTkFrame(f, fg_color="transparent")
        bar.pack(fill="x", padx=8, pady=8)
        ctk.CTkLabel(
            bar,
            text="Cocher = original papier présent. N'empêche jamais l'export TD.",
            wraplength=500,
        ).pack(side="left")
        ctk.CTkButton(bar, text="Enregistrer pointages", width=160, command=self._save_pointages).pack(
            side="right", padx=4
        )
        self.cerfa_table = ctk.CTkScrollableFrame(f)
        self.cerfa_table.pack(fill="both", expand=True, padx=8, pady=8)

    def _refresh_cerfa(self):
        for w in self.cerfa_table.winfo_children():
            w.destroy()
        self._cerfa_vars.clear()
        rows = self.db.list_cerfa_bouteilles_detail()
        if not rows:
            ctk.CTkLabel(
                self.cerfa_table, text="Aucun lien CERFA ↔ bouteille.", text_color="gray"
            ).pack(pady=16)
            return
        header = ctk.CTkFrame(self.cerfa_table, fg_color=("gray80", "gray25"))
        header.pack(fill="x", pady=(0, 4))
        for t, w in [("Original", 70), ("Bouteille", 110), ("CERFA", 110), ("Client", 160), ("kg", 60)]:
            ctk.CTkLabel(header, text=t, width=w, anchor="w").pack(side="left", padx=4, pady=4)

        for r in rows:
            key = (int(r["cerfa_id"]), int(r["bouteille_id"]))
            var = ctk.BooleanVar(value=bool(r["original_present"]))
            self._cerfa_vars[key] = var
            line = ctk.CTkFrame(self.cerfa_table, fg_color="transparent")
            line.pack(fill="x", pady=1)
            ctk.CTkCheckBox(line, text="", variable=var, width=70).pack(side="left", padx=4)
            for val, w in [
                (r["bouteille"], 110),
                (r["cerfa"], 110),
                (r["client"], 160),
                (r["masse_kg"] if r["masse_kg"] is not None else "", 60),
            ]:
                ctk.CTkLabel(line, text=str(val), width=w, anchor="w").pack(
                    side="left", padx=4
                )

    def _save_pointages(self):
        iid = self.get_intervenant_id()
        try:
            for (cid, bid), var in self._cerfa_vars.items():
                self.db.pointer_cerfa(cid, bid, bool(var.get()), iid)
            show_info(self, "Pointages CERFA enregistrés.")
            self.refresh()
        except Exception as e:
            show_error(self, str(e))

    # ---- refresh global ----
    def refresh(self):
        if not self._unlocked:
            return
        self._refresh_stock()
        self._refresh_fluides()
        self._refresh_achat_lists()
        self._refresh_ajust()
        self._refresh_export_log()
        self._refresh_cerfa()
