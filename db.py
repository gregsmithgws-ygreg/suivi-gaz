#!/usr/bin/env python3
"""Accès SQLite propre pour Suivi gaz (schéma V6, compatible V5)."""
from __future__ import annotations

import csv
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path
from typing import Any, Iterable, Optional

ROOT = Path(__file__).resolve().parent
DEFAULT_DB = ROOT / "suivi_gaz.db"
EXPORTS_DIR = ROOT / "exports"

MDP_INVENTAIRE_MIN = 6


def hash_mdp(mdp: str) -> str:
    """Hachage werkzeug (scrypt par défaut). Import local : werkzeug arrive avec Flask."""
    from werkzeug.security import generate_password_hash

    return generate_password_hash(mdp)


_HASH_PREFIXES = ("scrypt:", "pbkdf2:")


def today_iso() -> str:
    return date.today().isoformat()


def now_local() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class Database:
    def __init__(self, path: Optional[Path | str] = None):
        self.path = Path(path) if path else DEFAULT_DB

    def exists(self) -> bool:
        return self.path.exists()

    def init_if_missing(self) -> None:
        """Recrée la DB via init_db si absente."""
        if self.exists():
            return
        from init_db import main as init_main

        init_main()

    @contextmanager
    def connect(self):
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def execute(self, sql: str, params: Iterable[Any] = ()) -> None:
        with self.connect() as c:
            c.execute(sql, tuple(params))

    def executemany(self, sql: str, seq: Iterable[Iterable[Any]]) -> None:
        with self.connect() as c:
            c.executemany(sql, list(seq))

    def fetchall(self, sql: str, params: Iterable[Any] = ()) -> list[sqlite3.Row]:
        with self.connect() as c:
            return list(c.execute(sql, tuple(params)))

    def fetchone(self, sql: str, params: Iterable[Any] = ()) -> Optional[sqlite3.Row]:
        with self.connect() as c:
            return c.execute(sql, tuple(params)).fetchone()

    def fetchval(self, sql: str, params: Iterable[Any] = (), default=None):
        row = self.fetchone(sql, params)
        if row is None:
            return default
        return row[0]

    # --- Paramètres / intervenants ---

    def get_param(self, cle: str, default: Optional[str] = None) -> Optional[str]:
        v = self.fetchval("SELECT valeur FROM parametres WHERE cle=?", (cle,))
        return default if v is None else v

    def set_param(self, cle: str, valeur: str) -> None:
        self.execute(
            "INSERT INTO parametres(cle,valeur) VALUES(?,?) "
            "ON CONFLICT(cle) DO UPDATE SET valeur=excluded.valeur",
            (cle, valeur),
        )

    # --- Mot de passe Inventaire* (stocké haché, jamais en clair) ---

    def mdp_inventaire_defini(self) -> bool:
        """True si un mot de passe Inventaire* est enregistré."""
        return bool(self.get_param("mdp_inventaire"))

    def set_mdp_inventaire(self, mdp: str) -> None:
        self.set_param("mdp_inventaire", hash_mdp(mdp))

    def check_mdp_inventaire(self, mdp: str) -> bool:
        stored = self.get_param("mdp_inventaire") or ""
        if not stored or not mdp:
            return False
        if stored.startswith(_HASH_PREFIXES):
            from werkzeug.security import check_password_hash

            return check_password_hash(stored, mdp)
        # Ancienne base où le mot de passe était en clair : comparaison puis migration en haché.
        if secrets.compare_digest(mdp.encode("utf-8"), stored.encode("utf-8")):
            self.set_mdp_inventaire(mdp)
            return True
        return False

    def list_intervenants(self, actifs_only: bool = True) -> list[sqlite3.Row]:
        if actifs_only:
            return self.fetchall(
                "SELECT * FROM intervenants WHERE actif=1 ORDER BY nom"
            )
        return self.fetchall("SELECT * FROM intervenants ORDER BY nom")

    def get_intervenant(self, iid: int) -> Optional[sqlite3.Row]:
        return self.fetchone("SELECT * FROM intervenants WHERE id=?", (iid,))

    # --- Clients / fluides ---

    def list_clients(self) -> list[sqlite3.Row]:
        return self.fetchall("SELECT * FROM clients ORDER BY nom")

    def create_client(self, nom: str, adresse: str = "", siret: str = "") -> int:
        with self.connect() as c:
            cur = c.execute(
                "INSERT INTO clients(nom,adresse,siret) VALUES(?,?,?)",
                (nom.strip(), adresse or None, siret or None),
            )
            return int(cur.lastrowid)

    def list_fluides(self, actifs_only: bool = True) -> list[sqlite3.Row]:
        if actifs_only:
            return self.fetchall(
                "SELECT * FROM fluides WHERE actif=1 ORDER BY code"
            )
        return self.fetchall("SELECT * FROM fluides ORDER BY code")

    def create_fluide(
        self,
        code: str,
        nom: str = "",
        prg: Optional[int] = None,
        famille: str = "",
        ashrae: str = "",
        formule: str = "",
        actif: int = 1,
    ) -> int:
        with self.connect() as c:
            cur = c.execute(
                "INSERT INTO fluides(code,nom,prg,famille,ashrae,formule,actif) "
                "VALUES(?,?,?,?,?,?,?)",
                (
                    code.strip(),
                    nom or None,
                    prg,
                    (famille or None) and famille.strip() or None,
                    (ashrae or None) and ashrae.strip() or None,
                    (formule or None) and formule.strip() or None,
                    1 if actif else 0,
                ),
            )
            return int(cur.lastrowid)

    def update_fluide(
        self,
        fid: int,
        code: str,
        nom: str = "",
        prg: Optional[int] = None,
        famille: str = "",
        ashrae: str = "",
        formule: str = "",
        actif: int = 1,
    ) -> None:
        self.execute(
            "UPDATE fluides SET code=?, nom=?, prg=?, famille=?, ashrae=?, formule=?, actif=? "
            "WHERE id=?",
            (
                code.strip(),
                nom or None,
                prg,
                (famille or None) and famille.strip() or None,
                (ashrae or None) and ashrae.strip() or None,
                (formule or None) and formule.strip() or None,
                1 if actif else 0,
                fid,
            ),
        )

    def delete_fluide(self, fid: int) -> None:
        used = self.fetchval(
            "SELECT COUNT(*) FROM bouteilles WHERE fluide_id=?", (fid,), 0
        )
        if used:
            raise ValueError("Impossible de supprimer : fluide encore lié à des bouteilles.")
        self.execute("DELETE FROM fluides WHERE id=?", (fid,))

    # --- Stock / bouteilles ---

    def v_stock(self, where: str = "", params: Iterable[Any] = ()) -> list[sqlite3.Row]:
        sql = "SELECT * FROM v_stock"
        if where:
            sql += " WHERE " + where
        sql += " ORDER BY etat, fluide, numero"
        return self.fetchall(sql, params)

    def masse_bouteille(self, bid: int) -> float:
        return float(
            self.fetchval(
                "SELECT COALESCE(SUM(delta_kg),0) FROM mouvements WHERE bouteille_id=?",
                (bid,),
                0,
            )
        )

    def get_bouteille(self, bid: int) -> Optional[sqlite3.Row]:
        return self.fetchone("SELECT * FROM bouteilles WHERE id=?", (bid,))

    def get_bouteille_by_numero(self, numero: str) -> Optional[sqlite3.Row]:
        return self.fetchone(
            "SELECT * FROM bouteilles WHERE numero=?", (numero.strip(),)
        )

    def list_bouteilles_neuf_disponibles(self) -> list[sqlite3.Row]:
        """Bouteilles neuf en service avec masse > 0 (communes ou attribuées)."""
        return self.fetchall(
            """
            SELECT b.id, b.numero, f.code AS fluide, b.detenteur_id,
                   COALESCE(i.initiales,'COMMUN') AS detenteur,
                   ROUND(COALESCE(SUM(m.delta_kg),0),3) AS masse_kg
            FROM bouteilles b
            JOIN fluides f ON f.id=b.fluide_id
            LEFT JOIN intervenants i ON i.id=b.detenteur_id
            LEFT JOIN mouvements m ON m.bouteille_id=b.id
            WHERE b.etat='neuf' AND b.statut='en_service'
            GROUP BY b.id
            HAVING masse_kg > 0.0005
            ORDER BY f.code, b.numero
            """
        )

    def list_bouteilles_usage_disponibles(
        self, intervenant_id: Optional[int] = None
    ) -> list[sqlite3.Row]:
        """Bouteilles usagées en service (optionnellement du tech)."""
        sql = """
            SELECT b.id, b.numero, f.code AS fluide, b.detenteur_id,
                   COALESCE(i.initiales,'COMMUN') AS detenteur,
                   ROUND(COALESCE(SUM(m.delta_kg),0),3) AS masse_kg
            FROM bouteilles b
            JOIN fluides f ON f.id=b.fluide_id
            LEFT JOIN intervenants i ON i.id=b.detenteur_id
            LEFT JOIN mouvements m ON m.bouteille_id=b.id
            WHERE b.etat='usage' AND b.statut='en_service'
        """
        params: list[Any] = []
        if intervenant_id is not None:
            sql += " AND (b.detenteur_id IS NULL OR b.detenteur_id=?)"
            params.append(intervenant_id)
        sql += " GROUP BY b.id ORDER BY f.code, b.numero"
        return self.fetchall(sql, params)

    def mes_bouteilles(self, intervenant_id: int) -> list[sqlite3.Row]:
        return self.v_stock(
            "detenteur = (SELECT initiales FROM intervenants WHERE id=?) AND statut='en_service'",
            (intervenant_id,),
        )

    def totaux_perso(self, intervenant_id: int) -> dict[str, float]:
        rows = self.mes_bouteilles(intervenant_id)
        neuf = usagé = vides = 0.0
        n_vides = 0
        for r in rows:
            m = float(r["masse_kg"] or 0)
            if r["etat"] == "neuf":
                neuf += m
                if m <= 0.05:
                    n_vides += 1
                    vides += m
            else:
                usagé += m
        return {
            "neuf_kg": round(neuf, 3),
            "usage_kg": round(usagé, 3),
            "vides_nb": n_vides,
            "vides_kg": round(vides, 3),
            "nb_bouteilles": len(rows),
        }

    def create_bouteille(
        self,
        numero: str,
        fluide_id: int,
        etat: str,
        tare_kg: float,
        poids_affiche_kg: float,
        capacite_kg: Optional[float] = None,
        detenteur_id: Optional[int] = None,
        date_mvt: Optional[str] = None,
        intervenant_id: Optional[int] = None,
        motif: str = "achat",
    ) -> int:
        """Crée une bouteille : tare + poids affiché balance (obligatoires).

        kg gaz = poids_affiche_kg − tare_kg (neuf comme récup vide ;
        vide ⇒ poids ≈ tare ⇒ kg ≈ 0).
        """
        if etat not in ("neuf", "usage"):
            raise ValueError("etat doit être neuf ou usage")
        try:
            tare = float(tare_kg)
            poids = float(poids_affiche_kg)
        except (TypeError, ValueError) as e:
            raise ValueError("Tare et poids affiché doivent être numériques.") from e
        import math
        if not (math.isfinite(tare) and math.isfinite(poids)):
            raise ValueError("Tare et poids affiché doivent être des nombres finis.")
        if tare < 0:
            raise ValueError("Tare obligatoire et doit être ≥ 0.")
        if poids < 0:
            raise ValueError("Poids affiché (masse brute balance) obligatoire et ≥ 0.")
        quantite_kg = round(poids - tare, 6)
        if quantite_kg < -1e-9:
            raise ValueError(
                f"Poids affiché ({poids}) < tare ({tare}) : kg gaz négatif impossible."
            )
        if quantite_kg < 0:
            quantite_kg = 0.0
        d = date_mvt or today_iso()
        with self.connect() as c:
            cur = c.execute(
                """
                INSERT INTO bouteilles(numero,fluide_id,etat,capacite_kg,tare_kg,detenteur_id,statut)
                VALUES(?,?,?,?,?,?, 'en_service')
                """,
                (
                    numero.strip(),
                    fluide_id,
                    etat,
                    capacite_kg,
                    tare,
                    detenteur_id,
                ),
            )
            bid = int(cur.lastrowid)
            if quantite_kg > 1e-9:
                c.execute(
                    """
                    INSERT INTO mouvements(date,bouteille_id,type,delta_kg,intervenant_id,motif)
                    VALUES(?,?, 'achat', ?, ?, ?)
                    """,
                    (d, bid, quantite_kg, intervenant_id, motif),
                )
            return bid

    # --- Interventions ---

    def create_intervention(
        self,
        intervenant_id: int,
        client_id: int,
        date_iso: str,
        equipement: str = "",
        notes: str = "",
        charges: Optional[list[dict]] = None,
        recup: Optional[list[dict]] = None,
    ) -> int:
        """
        charges: [{bouteille_id, masse_kg}]
        recup: [{bouteille_id, masse_kg, cerfa_numero}]
               bouteille_id peut être une usagée existante ; sinon créer avant l'appel.
        """
        charges = charges or []
        recup = recup or []
        if not charges and not recup:
            raise ValueError("Au moins une ligne charge ou récup est requise.")
        with self.connect() as c:
            cur = c.execute(
                """
                INSERT INTO interventions(date,intervenant_id,client_id,equipement,notes)
                VALUES(?,?,?,?,?)
                """,
                (
                    date_iso,
                    intervenant_id,
                    client_id,
                    equipement or None,
                    notes or None,
                ),
            )
            iid = int(cur.lastrowid)

            for ch in charges:
                bid = int(ch["bouteille_id"])
                masse = float(ch["masse_kg"])
                if masse <= 0:
                    raise ValueError("Masse charge doit être > 0")
                stock = c.execute(
                    "SELECT COALESCE(SUM(delta_kg),0) FROM mouvements WHERE bouteille_id=?",
                    (bid,),
                ).fetchone()[0]
                if float(stock) + 1e-9 < masse:
                    raise ValueError(
                        f"Stock insuffisant sur bouteille {bid} ({stock} kg < {masse} kg)"
                    )
                cur_l = c.execute(
                    """
                    INSERT INTO intervention_lignes(intervention_id,sens,bouteille_id,masse_kg)
                    VALUES(?, 'charge', ?, ?)
                    """,
                    (iid, bid, masse),
                )
                lid = int(cur_l.lastrowid)
                c.execute(
                    """
                    INSERT INTO mouvements(date,bouteille_id,type,delta_kg,intervenant_id,
                                           intervention_ligne_id,motif)
                    VALUES(?, ?, 'charge', ?, ?, ?, ?)
                    """,
                    (date_iso, bid, -masse, intervenant_id, lid, "charge intervention"),
                )

            for rc in recup:
                bid = int(rc["bouteille_id"])
                masse = float(rc["masse_kg"])
                cerfa_num = (rc.get("cerfa_numero") or "").strip()
                if masse <= 0:
                    raise ValueError("Masse récup doit être > 0")
                if not cerfa_num:
                    raise ValueError("N° CERFA obligatoire pour une récupération")
                # Attribuer la bouteille au tech si libre
                c.execute(
                    """
                    UPDATE bouteilles SET detenteur_id=COALESCE(detenteur_id, ?)
                    WHERE id=? AND etat='usage'
                    """,
                    (intervenant_id, bid),
                )
                cur_l = c.execute(
                    """
                    INSERT INTO intervention_lignes(intervention_id,sens,bouteille_id,masse_kg)
                    VALUES(?, 'recup', ?, ?)
                    """,
                    (iid, bid, masse),
                )
                lid = int(cur_l.lastrowid)
                c.execute(
                    """
                    INSERT INTO mouvements(date,bouteille_id,type,delta_kg,intervenant_id,
                                           intervention_ligne_id,motif)
                    VALUES(?, ?, 'recup', ?, ?, ?, ?)
                    """,
                    (date_iso, bid, masse, intervenant_id, lid, "récup intervention"),
                )
                # CERFA : créer si nouveau, sinon réutiliser
                existing = c.execute(
                    "SELECT id FROM cerfa WHERE numero=?", (cerfa_num,)
                ).fetchone()
                if existing:
                    cerfa_id = int(existing[0])
                else:
                    cur_c = c.execute(
                        """
                        INSERT INTO cerfa(numero,client_id,intervention_id,date_saisie)
                        VALUES(?,?,?,?)
                        """,
                        (cerfa_num, client_id, iid, date_iso),
                    )
                    cerfa_id = int(cur_c.lastrowid)
                # Lien provisoire masse (rattachement formel à la restitution)
                # On mémorise aussi ici pour faciliter le rattachement ultérieur
                c.execute(
                    """
                    INSERT INTO cerfa_bouteilles(cerfa_id,bouteille_id,masse_kg,original_present)
                    VALUES(?,?,?,0)
                    ON CONFLICT(cerfa_id,bouteille_id) DO UPDATE SET
                      masse_kg=COALESCE(cerfa_bouteilles.masse_kg,0)+excluded.masse_kg
                    """,
                    (cerfa_id, bid, masse),
                )
            return iid

    # --- Restitutions ---

    def create_restitution(
        self,
        intervenant_id: int,
        numero: str,
        date_iso: str,
        tare_kg: float,
        gaz_kg: float,
        notes: str = "",
        cerfa_ids: Optional[list[int]] = None,
    ) -> int:
        """
        Restitution neuf vide ou usagé.
        pesee_brute_kg = tare + gaz. Met à jour tare, statut restituee,
        mouvement restitution pour aligner la masse sur gaz_kg.
        Si usagé : rattache cerfa_ids (multi).
        """
        b = self.get_bouteille_by_numero(numero)
        if not b:
            raise ValueError(f"Bouteille introuvable : {numero}")
        if b["statut"] != "en_service":
            raise ValueError(f"Bouteille déjà {b['statut']}")
        bid = int(b["id"])
        etat = b["etat"]
        try:
            tare_kg = float(tare_kg)
            gaz_kg = float(gaz_kg)
        except (TypeError, ValueError) as e:
            raise ValueError("Tare et gaz doivent être numériques.") from e
        if tare_kg < 0:
            raise ValueError("Tare obligatoire et doit être ≥ 0.")
        if gaz_kg < 0:
            raise ValueError("Gaz kg doit être ≥ 0.")
        pesee = tare_kg + gaz_kg
        masse_actuelle = self.masse_bouteille(bid)
        delta = float(gaz_kg) - masse_actuelle  # aligne stock sur gaz pesé

        with self.connect() as c:
            cur = c.execute(
                """
                INSERT INTO restitutions(date,bouteille_id,intervenant_id,pesee_brute_kg,notes)
                VALUES(?,?,?,?,?)
                """,
                (date_iso, bid, intervenant_id, pesee, notes or None),
            )
            rid = int(cur.lastrowid)
            c.execute(
                "UPDATE bouteilles SET tare_kg=?, statut='restituee', detenteur_id=NULL WHERE id=?",
                (tare_kg, bid),
            )
            if abs(delta) > 1e-9:
                c.execute(
                    """
                    INSERT INTO mouvements(date,bouteille_id,type,delta_kg,intervenant_id,
                                           restitution_id,motif)
                    VALUES(?, ?, 'restitution', ?, ?, ?, ?)
                    """,
                    (
                        date_iso,
                        bid,
                        delta,
                        intervenant_id,
                        rid,
                        f"pesée restitution (gaz={gaz_kg})",
                    ),
                )
            else:
                # Trace même sans delta
                c.execute(
                    """
                    INSERT INTO mouvements(date,bouteille_id,type,delta_kg,intervenant_id,
                                           restitution_id,motif)
                    VALUES(?, ?, 'restitution', 0, ?, ?, ?)
                    """,
                    (date_iso, bid, intervenant_id, rid, "pesée restitution (sans écart)"),
                )

            if etat == "usage" and cerfa_ids:
                for cid in cerfa_ids:
                    c.execute(
                        """
                        INSERT INTO cerfa_bouteilles(cerfa_id,bouteille_id,masse_kg,original_present)
                        VALUES(?,?,NULL,0)
                        ON CONFLICT(cerfa_id,bouteille_id) DO NOTHING
                        """,
                        (int(cid), bid),
                    )
            return rid

    def list_cerfa_rattacheables(self, client_id: Optional[int] = None) -> list[sqlite3.Row]:
        sql = """
            SELECT c.id, c.numero, c.date_saisie, cl.nom AS client, c.client_id
            FROM cerfa c JOIN clients cl ON cl.id=c.client_id
        """
        params: list[Any] = []
        if client_id is not None:
            sql += " WHERE c.client_id=?"
            params.append(client_id)
        sql += " ORDER BY c.date_saisie DESC, c.numero"
        return self.fetchall(sql, params)

    def list_cerfa_for_bouteille(self, bid: int) -> list[sqlite3.Row]:
        return self.fetchall(
            """
            SELECT c.id, c.numero, cb.masse_kg, cb.original_present, cb.date_pointage,
                   cl.nom AS client
            FROM cerfa_bouteilles cb
            JOIN cerfa c ON c.id=cb.cerfa_id
            JOIN clients cl ON cl.id=c.client_id
            WHERE cb.bouteille_id=?
            ORDER BY c.numero
            """,
            (bid,),
        )

    # --- Inventaires / ajustements ---

    def get_or_create_inventaire(self, periode: str, annee: int) -> int:
        if periode not in ("juin", "decembre"):
            raise ValueError("periode = juin|decembre")
        row = self.fetchone(
            "SELECT id FROM inventaires WHERE periode=? AND annee=?",
            (periode, annee),
        )
        if row:
            return int(row["id"])
        with self.connect() as c:
            # date approximative
            mois = "06-30" if periode == "juin" else "12-31"
            cur = c.execute(
                "INSERT INTO inventaires(date,periode,annee) VALUES(?,?,?)",
                (f"{annee}-{mois}", periode, annee),
            )
            return int(cur.lastrowid)

    def list_inventaires(self) -> list[sqlite3.Row]:
        return self.fetchall(
            "SELECT * FROM inventaires ORDER BY annee DESC, periode DESC"
        )

    def ajustement(
        self,
        bouteille_id: int,
        inventaire_id: int,
        type_ajust: str,
        delta_abs_kg: float,
        intervenant_id: Optional[int] = None,
        motif: str = "",
        date_iso: Optional[str] = None,
    ) -> None:
        if type_ajust not in ("ajust_surplus", "ajust_perte"):
            raise ValueError("type_ajust invalide")
        if delta_abs_kg <= 0:
            raise ValueError("La masse d'ajustement doit être > 0")
        delta = delta_abs_kg if type_ajust == "ajust_surplus" else -delta_abs_kg
        d = date_iso or today_iso()
        self.execute(
            """
            INSERT INTO mouvements(date,bouteille_id,type,delta_kg,intervenant_id,
                                   inventaire_id,motif)
            VALUES(?,?,?,?,?,?,?)
            """,
            (d, bouteille_id, type_ajust, delta, intervenant_id, inventaire_id, motif or type_ajust),
        )

    # --- CERFA pointage ---

    def v_cerfa_a_pointer(self) -> list[sqlite3.Row]:
        return self.fetchall("SELECT * FROM v_cerfa_a_pointer ORDER BY bouteille, cerfa")

    def list_cerfa_bouteilles_detail(self) -> list[sqlite3.Row]:
        return self.fetchall(
            """
            SELECT cb.cerfa_id, cb.bouteille_id, b.numero AS bouteille, c.numero AS cerfa,
                   cl.nom AS client, cb.masse_kg, cb.original_present, cb.date_pointage
            FROM cerfa_bouteilles cb
            JOIN cerfa c ON c.id=cb.cerfa_id
            JOIN clients cl ON cl.id=c.client_id
            JOIN bouteilles b ON b.id=cb.bouteille_id
            ORDER BY cb.original_present, b.numero, c.numero
            """
        )

    def pointer_cerfa(
        self, cerfa_id: int, bouteille_id: int, present: bool, pointe_par: Optional[int]
    ) -> None:
        if present:
            self.execute(
                """
                UPDATE cerfa_bouteilles
                SET original_present=1, date_pointage=?, pointe_par=?
                WHERE cerfa_id=? AND bouteille_id=?
                """,
                (today_iso(), pointe_par, cerfa_id, bouteille_id),
            )
        else:
            self.execute(
                """
                UPDATE cerfa_bouteilles
                SET original_present=0, date_pointage=NULL, pointe_par=NULL
                WHERE cerfa_id=? AND bouteille_id=?
                """,
                (cerfa_id, bouteille_id),
            )

    # --- Exports ---

    def _ensure_exports_dir(self) -> Path:
        EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
        return EXPORTS_DIR

    def export_csv(
        self, type_export: str, intervenant_id: Optional[int] = None
    ) -> tuple[Path, int, int, str]:
        """
        Retourne (chemin, nb_lignes, nb_avertissements, message_avertissement).
        Ne bloque jamais pour CERFA manquants.
        """
        if type_export not in ("compta", "logistique", "trackdechets"):
            raise ValueError("type_export invalide")
        out_dir = self._ensure_exports_dir()
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = out_dir / f"export_{type_export}_{stamp}.csv"
        avertissement = ""
        nb_av = 0

        if type_export == "compta":
            rows = self.fetchall(
                """
                SELECT fluide, etat, ROUND(SUM(masse_kg),3) AS masse_kg, COUNT(*) AS nb_bouteilles
                FROM v_stock WHERE statut='en_service'
                GROUP BY fluide, etat ORDER BY fluide, etat
                """
            )
            headers = ["fluide", "etat", "masse_kg", "nb_bouteilles"]
            data = [dict(r) for r in rows]
        elif type_export == "logistique":
            rows = self.v_stock("statut='en_service'")
            headers = ["numero", "fluide", "etat", "detenteur", "masse_kg", "statut"]
            data = [dict(r) for r in rows]
        else:  # trackdechets
            rows = self.fetchall(
                "SELECT * FROM v_export_trackdechets ORDER BY fluide, numero"
            )
            headers = [
                "numero",
                "fluide",
                "statut",
                "bsff_trackdechets",
                "nb_cerfa",
                "originaux_manquants",
                "alerte",
            ]
            data = [dict(r) for r in rows]
            manquants = self.v_cerfa_a_pointer()
            nb_av = len(manquants)
            if nb_av:
                liste = ", ".join(
                    f"{m['bouteille']}/{m['cerfa']}" for m in manquants[:20]
                )
                if nb_av > 20:
                    liste += f" … (+{nb_av - 20})"
                avertissement = (
                    f"{nb_av} original(aux) CERFA non pointé(s) — signalement non bloquant : {liste}"
                )

        with path.open("w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=headers, extrasaction="ignore")
            w.writeheader()
            for row in data:
                w.writerow(row)

        self.execute(
            """
            INSERT INTO exports_log(horodatage,type,fichier,nb_lignes,nb_avertissements,avertissement)
            VALUES(?,?,?,?,?,?)
            """,
            (now_local(), type_export, str(path.name), len(data), nb_av, avertissement or None),
        )
        return path, len(data), nb_av, avertissement

    # --- Dashboard V6 : agrégats camemberts / inventaire tech ---

    def agregats_dash_par_fluide(self, intervenant_id: int) -> dict[str, list[dict]]:
        """Retourne {'neuf_kg': [...], 'usage_kg': [...], 'nb_bouteilles': [...]}
        chaque liste = [{fluide, valeur, famille}] pour camemberts.
        """
        rows = self.mes_bouteilles(intervenant_id)
        neuf: dict[str, float] = {}
        usage: dict[str, float] = {}
        counts: dict[str, int] = {}
        famille: dict[str, str] = {}
        for r in rows:
            code = r["fluide"]
            m = float(r["masse_kg"] or 0)
            famille[code] = r["fluide_famille"] or ""
            counts[code] = counts.get(code, 0) + 1
            if r["etat"] == "neuf":
                neuf[code] = neuf.get(code, 0.0) + m
            else:
                usage[code] = usage.get(code, 0.0) + m

        def pack(d, as_int=False):
            out = []
            for code in sorted(d.keys()):
                v = d[code]
                out.append(
                    {
                        "fluide": code,
                        "valeur": int(v) if as_int else round(float(v), 3),
                        "famille": famille.get(code, ""),
                    }
                )
            return out

        return {
            "neuf_kg": pack(neuf),
            "usage_kg": pack(usage),
            "nb_bouteilles": pack(counts, as_int=True),
        }

    def mes_bouteilles_par_etat(
        self, intervenant_id: int, etat: str
    ) -> list[sqlite3.Row]:
        if etat not in ("neuf", "usage"):
            raise ValueError("etat = neuf|usage")
        return self.v_stock(
            "detenteur = (SELECT initiales FROM intervenants WHERE id=?) "
            "AND statut='en_service' AND etat=?",
            (intervenant_id, etat),
        )

    def create_inventaire_tech(
        self,
        intervenant_id: int,
        lignes: list[dict],
        date_iso: Optional[str] = None,
        notes: str = "",
    ) -> int:
        """Enregistre un inventaire tech (snapshot).
        lignes: [{fluide_id, etat, quantite_kg, numeros_sn?, bouteille_id?}]
        """
        if not lignes:
            raise ValueError("Au moins une ligne d'inventaire est requise.")
        d = date_iso or today_iso()
        with self.connect() as c:
            cur = c.execute(
                """
                INSERT INTO inventaires_tech(date, intervenant_id, notes)
                VALUES(?,?,?)
                """,
                (d, intervenant_id, notes or None),
            )
            iid = int(cur.lastrowid)
            for lig in lignes:
                etat = lig["etat"]
                if etat not in ("neuf", "usage"):
                    raise ValueError("etat ligne = neuf|usage")
                qty = float(lig["quantite_kg"])
                if qty < 0:
                    raise ValueError("quantite_kg >= 0")
                c.execute(
                    """
                    INSERT INTO inventaires_tech_lignes(
                        inventaire_tech_id, fluide_id, etat, quantite_kg,
                        numeros_sn, bouteille_id)
                    VALUES(?,?,?,?,?,?)
                    """,
                    (
                        iid,
                        int(lig["fluide_id"]),
                        etat,
                        qty,
                        (lig.get("numeros_sn") or None),
                        lig.get("bouteille_id"),
                    ),
                )
            return iid

    def list_inventaires_tech(
        self, intervenant_id: Optional[int] = None
    ) -> list[sqlite3.Row]:
        if intervenant_id is None:
            return self.fetchall(
                """
                SELECT it.*, i.nom AS intervenant, i.initiales,
                       (SELECT COUNT(*) FROM inventaires_tech_lignes l
                        WHERE l.inventaire_tech_id=it.id) AS nb_lignes
                FROM inventaires_tech it
                JOIN intervenants i ON i.id=it.intervenant_id
                ORDER BY it.date DESC, it.id DESC
                """
            )
        return self.fetchall(
            """
            SELECT it.*, i.nom AS intervenant, i.initiales,
                   (SELECT COUNT(*) FROM inventaires_tech_lignes l
                    WHERE l.inventaire_tech_id=it.id) AS nb_lignes
            FROM inventaires_tech it
            JOIN intervenants i ON i.id=it.intervenant_id
            WHERE it.intervenant_id=?
            ORDER BY it.date DESC, it.id DESC
            """,
            (intervenant_id,),
        )

    def fluides_du_tech(self, intervenant_id: int) -> list[sqlite3.Row]:
        """Fluides présents sur les bouteilles du tech (pour préremplir inventaire)."""
        return self.fetchall(
            """
            SELECT DISTINCT f.id, f.code, f.nom, f.famille, f.prg
            FROM bouteilles b
            JOIN fluides f ON f.id=b.fluide_id
            WHERE b.detenteur_id=? AND b.statut='en_service' AND f.actif=1
            ORDER BY f.code
            """,
            (intervenant_id,),
        )

    def alertes_dashboard(self, intervenant_id: int) -> list[str]:

        msgs: list[str] = []
        # Bouteilles neuf quasi vides chez le tech
        vides = self.fetchall(
            """
            SELECT numero, ROUND(COALESCE(SUM(m.delta_kg),0),3) AS masse_kg
            FROM bouteilles b
            LEFT JOIN mouvements m ON m.bouteille_id=b.id
            WHERE b.detenteur_id=? AND b.etat='neuf' AND b.statut='en_service'
            GROUP BY b.id
            HAVING masse_kg <= 0.05
            """,
            (intervenant_id,),
        )
        for v in vides:
            msgs.append(f"Restitution conseillée : neuf vide {v['numero']} ({v['masse_kg']} kg)")

        # CERFA à pointer (global, informatif)
        n = self.fetchval("SELECT COUNT(*) FROM v_cerfa_a_pointer", (), 0)
        if n:
            msgs.append(f"{n} original(aux) CERFA à pointer (Inventaire → Pointage CERFA)")

        # Usagé détenu
        n_u = self.fetchval(
            """
            SELECT COUNT(*) FROM bouteilles
            WHERE detenteur_id=? AND etat='usage' AND statut='en_service'
            """,
            (intervenant_id,),
            0,
        )
        if n_u:
            msgs.append(f"{n_u} bouteille(s) usagée(s) en votre possession — penser restitution")
        return msgs


# Instance par défaut
db = Database()
