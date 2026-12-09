"""Dashboard intervenant V6 : camemberts, pastilles bouteilles, inventaire tech."""
from __future__ import annotations

import hashlib
import tkinter as tk
from datetime import date
from typing import Callable, Optional

import customtkinter as ctk

from app.widgets import BottlePastille, show_error, show_info
from db import Database

# Couleurs stables par code fluide (palette lisible sur fond sombre/clair)
_PALETTE = [
    "#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd",
    "#8c564b", "#e377c2", "#7f7f7f", "#bcbd22", "#17becf",
    "#4e79a7", "#f28e2b", "#59a14f", "#e15759", "#b07aa1",
    "#9c755f", "#edc948", "#76b7b2", "#ff9da7", "#bab0ac",
]


def color_for_fluide(code: str) -> str:
    h = int(hashlib.md5(code.encode("utf-8")).hexdigest(), 16)
    return _PALETTE[h % len(_PALETTE)]


class DashboardScreen(ctk.CTkFrame):
    def __init__(
        self,
        master,
        db: Database,
        get_intervenant_id: Callable[[], Optional[int]],
        **kwargs,
    ):
        super().__init__(master, **kwargs)
        self.db = db
        self.get_intervenant_id = get_intervenant_id
        self._pie_canvases: list = []
        self._tooltip: Optional[tk.Toplevel] = None
        self._build()

    def _build(self):
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=16, pady=(16, 8))
        self.title_lbl = ctk.CTkLabel(
            header, text="Mon dashboard", font=ctk.CTkFont(size=20, weight="bold")
        )
        self.title_lbl.pack(side="left")

        btns = ctk.CTkFrame(header, fg_color="transparent")
        btns.pack(side="right")
        ctk.CTkButton(
            btns, text="Déclarer un inventaire", width=180, command=self._ouvrir_inventaire
        ).pack(side="left", padx=4)
        ctk.CTkButton(btns, text="Rafraîchir", width=100, command=self.refresh).pack(
            side="left", padx=4
        )

        # Zone scrollable principale
        self.scroll = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.scroll.pack(fill="both", expand=True, padx=8, pady=(0, 8))

        # 3 camemberts
        pies_wrap = ctk.CTkFrame(self.scroll, fg_color="transparent")
        pies_wrap.pack(fill="x", padx=8, pady=4)
        self.pie_frames: list[ctk.CTkFrame] = []
        for title in ("Neuf (kg)", "Usagé (kg)", "Bouteilles (nb)"):
            col = ctk.CTkFrame(pies_wrap, corner_radius=10)
            col.pack(side="left", fill="both", expand=True, padx=6, pady=4)
            ctk.CTkLabel(col, text=title, font=ctk.CTkFont(size=14, weight="bold")).pack(
                pady=(8, 2)
            )
            holder = ctk.CTkFrame(col, fg_color="transparent", height=200)
            holder.pack(fill="both", expand=True, padx=4, pady=(0, 8))
            holder.pack_propagate(False)
            self.pie_frames.append(holder)

        # Deux colonnes Neuf | Récup
        cols = ctk.CTkFrame(self.scroll, fg_color="transparent")
        cols.pack(fill="both", expand=True, padx=8, pady=8)
        cols.grid_columnconfigure(0, weight=1)
        cols.grid_columnconfigure(1, weight=1)

        self.col_neuf = self._build_etat_column(cols, "Neuf", "neuf", 0)
        self.col_usage = self._build_etat_column(cols, "Récup. (usagé)", "usage", 1)

    def _build_etat_column(self, parent, title: str, etat: str, col: int) -> dict:
        frame = ctk.CTkFrame(parent, corner_radius=10)
        frame.grid(row=0, column=col, sticky="nsew", padx=6, pady=4)
        head = ctk.CTkFrame(frame, fg_color="transparent")
        head.pack(fill="x", padx=10, pady=(10, 4))
        ctk.CTkLabel(head, text=title, font=ctk.CTkFont(size=16, weight="bold")).pack(
            side="left"
        )
        ctk.CTkButton(
            head,
            text="+ Créer bouteille",
            width=140,
            height=28,
            command=lambda e=etat: self._creer_bouteille(e),
        ).pack(side="right")
        body = ctk.CTkScrollableFrame(frame, height=280)
        body.pack(fill="both", expand=True, padx=8, pady=(0, 10))
        return {"frame": frame, "body": body, "etat": etat}

    # --- Camemberts matplotlib ---

    def _clear_pies(self):
        for holder in self.pie_frames:
            for w in holder.winfo_children():
                w.destroy()
        self._pie_canvases.clear()

    def _draw_pie(self, holder: ctk.CTkFrame, items: list[dict], unit: str):
        """Dessine un camembert ; fallback texte si matplotlib indisponible / headless."""
        if not items or sum(float(i["valeur"]) for i in items) <= 0:
            ctk.CTkLabel(
                holder, text="Aucune donnée", text_color="gray"
            ).place(relx=0.5, rely=0.5, anchor="center")
            return

        try:
            import matplotlib

            matplotlib.use("TkAgg")
            from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
            from matplotlib.figure import Figure
        except Exception:
            # Fallback liste colorée
            for it in items:
                row = ctk.CTkFrame(holder, fg_color="transparent")
                row.pack(anchor="w", padx=8, pady=2)
                sw = ctk.CTkLabel(
                    row,
                    text="  ",
                    width=18,
                    fg_color=color_for_fluide(it["fluide"]),
                    corner_radius=3,
                )
                sw.pack(side="left", padx=(0, 6))
                ctk.CTkLabel(
                    row, text=f"{it['fluide']} : {it['valeur']} {unit}"
                ).pack(side="left")
            return

        labels = [i["fluide"] for i in items]
        sizes = [float(i["valeur"]) for i in items]
        colors = [color_for_fluide(c) for c in labels]

        fig = Figure(figsize=(2.6, 2.2), dpi=100)
        fig.patch.set_facecolor("#2b2b2b")
        ax = fig.add_subplot(111)
        ax.set_facecolor("#2b2b2b")
        wedges, *_ = ax.pie(
            sizes,
            colors=colors,
            startangle=90,
            wedgeprops=dict(width=0.55, edgecolor="#2b2b2b", linewidth=1),
        )
        ax.legend(
            wedges,
            [f"{l} ({s:g}{unit})" for l, s in zip(labels, sizes)],
            loc="center left",
            bbox_to_anchor=(0.95, 0.5),
            fontsize=7,
            frameon=False,
            labelcolor="white",
        )
        fig.tight_layout(pad=0.2)
        canvas = FigureCanvasTkAgg(fig, master=holder)
        canvas.draw()
        widget = canvas.get_tk_widget()
        widget.pack(fill="both", expand=True)
        self._pie_canvases.append((fig, canvas))

    # --- Refresh ---

    def refresh(self):
        iid = self.get_intervenant_id()
        if not iid:
            return
        inter = self.db.get_intervenant(iid)
        self.title_lbl.configure(
            text=f"Mon dashboard — {inter['nom']}" if inter else "Mon dashboard"
        )

        agreg = self.db.agregats_dash_par_fluide(iid)
        self._clear_pies()
        self._draw_pie(self.pie_frames[0], agreg["neuf_kg"], " kg")
        self._draw_pie(self.pie_frames[1], agreg["usage_kg"], " kg")
        self._draw_pie(self.pie_frames[2], agreg["nb_bouteilles"], "")

        self._remplir_colonne(self.col_neuf, iid)
        self._remplir_colonne(self.col_usage, iid)

    def _remplir_colonne(self, col: dict, iid: int):
        body = col["body"]
        for w in body.winfo_children():
            w.destroy()
        rows = self.db.mes_bouteilles_par_etat(iid, col["etat"])
        if not rows:
            ctk.CTkLabel(
                body, text="Aucune bouteille.", text_color="gray"
            ).pack(pady=16)
            return
        # Grille de pastilles
        wrap = ctk.CTkFrame(body, fg_color="transparent")
        wrap.pack(fill="both", expand=True)
        for idx, r in enumerate(rows):
            color = color_for_fluide(r["fluide"])
            pastille = BottlePastille(
                wrap,
                fluide=r["fluide"],
                masse_kg=float(r["masse_kg"] or 0),
                numero=r["numero"],
                color=color,
                on_hover=self._show_tooltip,
                on_leave=self._hide_tooltip,
            )
            pastille.grid(row=idx // 3, column=idx % 3, padx=8, pady=8)

    # --- Tooltip ---

    def _show_tooltip(self, widget, text: str):
        self._hide_tooltip()
        tip = tk.Toplevel(self)
        tip.wm_overrideredirect(True)
        tip.attributes("-topmost", True)
        lbl = tk.Label(
            tip,
            text=text,
            background="#222",
            foreground="white",
            relief="solid",
            borderwidth=1,
            padx=8,
            pady=4,
            font=("Segoe UI", 10),
        )
        lbl.pack()
        x = widget.winfo_rootx() + 20
        y = widget.winfo_rooty() + widget.winfo_height() + 4
        tip.geometry(f"+{x}+{y}")
        self._tooltip = tip

    def _hide_tooltip(self):
        if self._tooltip is not None:
            try:
                self._tooltip.destroy()
            except Exception:
                pass
            self._tooltip = None

    # --- Créer bouteille (tech) ---

    def _creer_bouteille(self, etat: str):
        iid = self.get_intervenant_id()
        if not iid:
            return
        fluides = self.db.list_fluides(actifs_only=True)
        if not fluides:
            show_error(self, "Aucun fluide en référentiel.")
            return

        win = ctk.CTkToplevel(self)
        win.title(f"Créer bouteille {'neuf' if etat == 'neuf' else 'usagée'}")
        win.geometry("480x400")
        win.transient(self.winfo_toplevel())
        win.grab_set()

        ctk.CTkLabel(
            win,
            text=f"Nouvelle bouteille — {etat}",
            font=ctk.CTkFont(size=16, weight="bold"),
        ).pack(padx=16, pady=(16, 4), anchor="w")
        ctk.CTkLabel(
            win,
            text="Pesée balance : tare obligatoire + poids affiché (gaz + tare). "
            "kg gaz = poids affiché − tare (vide ⇒ poids ≈ tare).",
            text_color="gray",
            wraplength=440,
            justify="left",
        ).pack(padx=16, pady=(0, 8), anchor="w")

        form = ctk.CTkFrame(win, fg_color="transparent")
        form.pack(fill="x", padx=16)

        ctk.CTkLabel(form, text="N° / SN", width=140, anchor="w").grid(row=0, column=0, sticky="w", pady=4)
        num_ent = ctk.CTkEntry(form, width=260)
        num_ent.grid(row=0, column=1, pady=4)

        codes = [f["code"] for f in fluides]
        code_to_id = {f["code"]: int(f["id"]) for f in fluides}
        ctk.CTkLabel(form, text="Fluide", width=140, anchor="w").grid(row=1, column=0, sticky="w", pady=4)
        flu_var = ctk.StringVar(value=codes[0])
        ctk.CTkComboBox(form, variable=flu_var, values=codes, width=260).grid(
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
        poids_ent = ctk.CTkEntry(form, width=260, placeholder_text="lecture balance (gaz+tare)")
        poids_ent.grid(row=3, column=1, pady=4)

        kg_lbl = ctk.CTkLabel(form, text="kg gaz (calculé) : —", width=260, anchor="w", text_color="gray")
        kg_lbl.grid(row=4, column=1, sticky="w", pady=4)
        ctk.CTkLabel(form, text="", width=140).grid(row=4, column=0)

        def _recalc(*_a):
            try:
                tare = float((tare_ent.get() or "").replace(",", "."))
                poids = float((poids_ent.get() or "").replace(",", "."))
                kg = round(poids - tare, 3)
                kg_lbl.configure(
                    text=f"kg gaz (calculé) : {kg}",
                    text_color=("gray10", "gray90") if kg >= 0 else "red",
                )
            except ValueError:
                kg_lbl.configure(text="kg gaz (calculé) : —", text_color="gray")

        tare_ent.bind("<KeyRelease>", _recalc)
        poids_ent.bind("<KeyRelease>", _recalc)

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
                show_error(win, "Tare / poids affiché invalides.")
                return
            try:
                self.db.create_bouteille(
                    numero=numero,
                    fluide_id=code_to_id[flu_var.get()],
                    etat=etat,
                    tare_kg=tare,
                    poids_affiche_kg=poids,
                    detenteur_id=iid,
                    intervenant_id=iid,
                    motif="création tech (dashboard)",
                )
            except Exception as e:
                show_error(win, str(e))
                return
            kg = round(poids - tare, 3)
            win.destroy()
            show_info(self, f"Bouteille {numero} créée ({etat}) — {kg} kg gaz.")
            self.refresh()

        ctk.CTkButton(win, text="Créer", width=120, command=save).pack(pady=20)

    # --- Déclarer inventaire tech ---

    def _ouvrir_inventaire(self):
        iid = self.get_intervenant_id()
        if not iid:
            return

        win = ctk.CTkToplevel(self)
        win.title("Déclarer un inventaire")
        win.geometry("720x520")
        win.transient(self.winfo_toplevel())
        win.grab_set()

        ctk.CTkLabel(
            win,
            text="Inventaire tech — quantités + n°/SN bouteilles",
            font=ctk.CTkFont(size=16, weight="bold"),
        ).pack(padx=16, pady=(16, 4), anchor="w")
        ctk.CTkLabel(
            win,
            text="Snapshot déclaré (n’ajuste pas automatiquement le stock). "
            "Prérempli avec vos fluides / bouteilles. "
            "kg = gaz net (poids balance − tare) ; la tare reste celle de la bouteille.",
            text_color="gray",
            wraplength=680,
            justify="left",
        ).pack(padx=16, pady=(0, 8), anchor="w")

        # Lignes éditables
        scroll = ctk.CTkScrollableFrame(win, height=340)
        scroll.pack(fill="both", expand=True, padx=12, pady=4)

        header = ctk.CTkFrame(scroll, fg_color=("gray80", "gray25"))
        header.pack(fill="x", pady=(0, 4))
        for txt, w in [("Fluide", 110), ("État", 80), ("kg", 70), ("N° / SN", 280)]:
            ctk.CTkLabel(header, text=txt, width=w, anchor="w").pack(
                side="left", padx=4, pady=4
            )

        fluides = self.db.list_fluides(actifs_only=True)
        codes = [f["code"] for f in fluides]
        code_to_id = {f["code"]: int(f["id"]) for f in fluides}
        if not codes:
            show_error(win, "Aucun fluide en référentiel.")
            win.destroy()
            return

        line_widgets: list[dict] = []

        def add_line(fluide="", etat="neuf", kg="", sn=""):
            row = ctk.CTkFrame(scroll, fg_color="transparent")
            row.pack(fill="x", pady=2)
            fvar = ctk.StringVar(value=fluide or codes[0])
            evar = ctk.StringVar(value=etat)
            ctk.CTkComboBox(row, variable=fvar, values=codes, width=110).pack(
                side="left", padx=4
            )
            ctk.CTkComboBox(
                row, variable=evar, values=["neuf", "usage"], width=80
            ).pack(side="left", padx=4)
            kg_ent = ctk.CTkEntry(row, width=70)
            kg_ent.insert(0, kg)
            kg_ent.pack(side="left", padx=4)
            sn_ent = ctk.CTkEntry(row, width=280)
            sn_ent.insert(0, sn)
            sn_ent.pack(side="left", padx=4)

            def remove():
                line_widgets.remove(entry)
                row.destroy()

            ctk.CTkButton(row, text="×", width=28, fg_color="gray", command=remove).pack(
                side="left", padx=2
            )
            entry = {"fluide": fvar, "etat": evar, "kg": kg_ent, "sn": sn_ent}
            line_widgets.append(entry)

        # Préremplir depuis bouteilles du tech
        mes = self.db.mes_bouteilles(iid)
        if mes:
            for r in mes:
                add_line(
                    fluide=r["fluide"],
                    etat=r["etat"],
                    kg=str(r["masse_kg"]),
                    sn=r["numero"],
                )
        else:
            # Au moins une ligne vide + fluides déjà détenus s'il y en a
            for f in self.db.fluides_du_tech(iid):
                add_line(fluide=f["code"], etat="neuf", kg="", sn="")
            if not line_widgets:
                add_line()

        bar = ctk.CTkFrame(win, fg_color="transparent")
        bar.pack(fill="x", padx=12, pady=10)
        ctk.CTkButton(bar, text="+ Ligne", width=100, command=lambda: add_line()).pack(
            side="left", padx=4
        )

        def save():
            lignes = []
            for w in line_widgets:
                raw_kg = (w["kg"].get() or "").strip().replace(",", ".")
                if raw_kg == "":
                    continue
                try:
                    qty = float(raw_kg)
                except ValueError:
                    show_error(win, f"Quantité invalide : {raw_kg}")
                    return
                code = w["fluide"].get()
                if code not in code_to_id:
                    show_error(win, f"Fluide inconnu : {code}")
                    return
                sn = w["sn"].get().strip()
                bid = None
                if sn:
                    b = self.db.get_bouteille_by_numero(sn)
                    if b:
                        bid = int(b["id"])
                lignes.append(
                    {
                        "fluide_id": code_to_id[code],
                        "etat": w["etat"].get(),
                        "quantite_kg": qty,
                        "numeros_sn": sn or None,
                        "bouteille_id": bid,
                    }
                )
            if not lignes:
                show_error(win, "Saisissez au moins une quantité.")
                return
            try:
                inv_id = self.db.create_inventaire_tech(
                    intervenant_id=iid,
                    lignes=lignes,
                    date_iso=date.today().isoformat(),
                    notes="déclaré depuis dashboard",
                )
            except Exception as e:
                show_error(win, str(e))
                return
            win.destroy()
            show_info(
                self,
                f"Inventaire tech n°{inv_id} enregistré ({len(lignes)} ligne(s)).",
            )

        ctk.CTkButton(bar, text="Enregistrer", width=140, command=save).pack(
            side="right", padx=4
        )
        ctk.CTkButton(
            bar, text="Annuler", width=100, fg_color="gray", command=win.destroy
        ).pack(side="right", padx=4)
