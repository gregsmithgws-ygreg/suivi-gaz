#!/usr/bin/env python3
"""Recrée suivi_gaz.db (schéma V6, compatible V5 + inventaires_tech) + seed. Usage : python init_db.py

Référentiel fluides par défaut :
R23, R404A, R134A, R507A, MO89, R448A, R452A, R508B, R410, R449, R407, R417, R455.

GWP100 = valeurs AR4 (base réglementaire UE F-Gas / 517/2014 et 2024/573)
sauf notes ci-dessous. Sources : IPCC AR4/AR5 ; annexe GWP règlement F-Gas ;
tables UBA / ADEME courantes frigo France.

Codes sans suffixe lettre (R410, R449, R407, R417, R455) : stockés **exactement**
tels que fournis (pas de normalisation en R410A / R449A / …). Le PRG associé
est celui du grade usuel le plus proche (R410A, R449A, R417A, R455A) ; pour
R407 (A/C/F ambigus) PRG = NULL — voir README.

MO89 = mélange commercial (souvent R413A) — code `MO89`, famille HFC.
Pas de bouteilles / mouvements au démarrage (saisie métier en test).
"""
import os
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DB = ROOT / "suivi_gaz.db"

import db as dbmod  # noqa: E402

# (code, nom, prg/GWP100|None, famille, ashrae, formule)
# prg = Potentiel de Réchauffement Global (= gwp) — entier AR4 sauf note.
FLUIDES_REF = [
    ("R23", "Trifluorométhane", 14800, "HFC", "R-23", "CHF3"),
    ("R404A", "Mélange R-125/R-143a/R-134a", 3922, "HFC", "R-404A", "R-125/R-143a/R-134a"),
    ("R134A", "1,1,1,2-Tétrafluoroéthane", 1430, "HFC", "R-134a", "CH2FCF3"),
    ("R507A", "Mélange R-125/R-143a", 3985, "HFC", "R-507A", "R-125/R-143a"),
    ("MO89", "MO89 (mélange type R413A)", 2053, "HFC", "MO89 / R-413A", "R-134a/R-218/R-600a"),
    ("R448A", "Mélange HFC/HFO (XR40)", 1387, "HFO", "R-448A", "HFC/HFO blend"),
    ("R452A", "Mélange HFC/HFO (XP44)", 2140, "HFO", "R-452A", "HFC/HFO blend"),
    ("R508B", "Mélange R-23/R-116 (Suva 95)", 13396, "HFC", "R-508B", "R-23/R-116"),
    # Codes sans lettre A/C… conservés tels quels :
    ("R410", "R410 (grade usuel ≈ R410A)", 2088, "HFC", "R410", "R-32/R-125"),
    ("R449", "R449 (grade usuel ≈ R449A)", 1397, "HFO", "R449", "HFC/HFO blend"),
    ("R407", "R407 (A/C/F non précisé)", None, "HFC", "R407", None),
    ("R417", "R417 (grade usuel ≈ R417A)", 2346, "HFC", "R417", "R-125/R-134a/R-600"),
    ("R455", "R455 (grade usuel ≈ R455A)", 148, "HFO", "R455", "HFO blend"),
]


def main():
    pwd = os.environ.get("SUIVI_INVENTAIRE_PWD", "")
    if pwd and len(pwd) < dbmod.MDP_INVENTAIRE_MIN:
        raise SystemExit(
            f"SUIVI_INVENTAIRE_PWD : {dbmod.MDP_INVENTAIRE_MIN} caractères minimum."
        )
    if DB.exists():
        DB.unlink()
    c = sqlite3.connect(DB)
    c.execute("PRAGMA foreign_keys = ON")
    c.executescript((ROOT / "schema.sql").read_text(encoding="utf-8"))
    x = c.execute
    # Mot de passe Inventaire* : lu dans SUIVI_INVENTAIRE_PWD (stocké haché).
    # Sinon, aucun mot de passe n'est enregistré : l'UI web demande de le définir
    # au premier accès à Inventaire*.
    if pwd:
        c.execute(
            "INSERT INTO parametres VALUES ('mdp_inventaire', ?)",
            (dbmod.hash_mdp(pwd),),
        )
        mdp_msg = "mot de passe Inventaire* défini depuis SUIVI_INVENTAIRE_PWD (haché)"
    else:
        mdp_msg = (
            "aucun mot de passe Inventaire* : à définir au premier accès à Inventaire* "
            "(UI web) ou via SUIVI_INVENTAIRE_PWD"
        )
    for n, ini in [("Alice Martin", "AM"), ("Bruno Petit", "BP"), ("Chloé Roux", "CR")]:
        x("INSERT INTO intervenants(nom,initiales) VALUES (?,?)", (n, ini))
    # Référentiel fluides par défaut uniquement. Aucune bouteille / mouvement.
    c.executemany(
        "INSERT INTO fluides(code,nom,prg,famille,ashrae,formule,actif) "
        "VALUES (?,?,?,?,?,?,1)",
        FLUIDES_REF,
    )
    x(
        "INSERT INTO clients(nom,adresse) VALUES "
        "('Boulangerie Dupont','Lyon'),('Clinique Saint-Jean','Villeurbanne')"
    )
    c.commit()
    c.close()
    print(f"OK : {DB} ({len(FLUIDES_REF)} fluides référentiel)")
    print(f"     {mdp_msg}")


if __name__ == "__main__":
    main()
