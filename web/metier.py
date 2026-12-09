"""Écrans métier web : Intervention, Restitution, Inventaire* (port legacy CTk)."""
from __future__ import annotations

import math
from datetime import date
from functools import wraps

from flask import (Blueprint, abort, current_app, flash, jsonify, redirect,
                   render_template, request, send_from_directory, session, url_for)

import db as dbmod

bp = Blueprint("metier", __name__)


def _db() -> dbmod.Database:
    return current_app.config["DB"]


def _iid():
    v = session.get("intervenant_id")
    return int(v) if v is not None else None


def _num(v, name, allow_empty=False):
    s = ("" if v is None else str(v)).strip().replace(",", ".")
    if not s:
        if allow_empty:
            return None
        raise ValueError(f"{name} obligatoire.")
    try:
        x = float(s)
    except ValueError:
        raise ValueError(f"{name} invalide.")
    if not math.isfinite(x) or x < 0 or x > 1000:
        raise ValueError(f"{name} hors limites (0 à 1000 kg).")
    return x


def need_inter(f):
    @wraps(f)
    def w(*a, **k):
        if _iid() is None:
            if request.path.startswith("/api/"):
                return jsonify({"ok": False, "error": "Intervenant non choisi"}), 401
            return redirect(url_for("choisir_intervenant"))
        return f(*a, **k)
    return w


def need_inv(f):
    @wraps(f)
    def w(*a, **k):
        if not session.get("inv_ok"):
            if request.path.startswith("/api/"):
                return jsonify({"ok": False, "error": "Accès inventaire requis"}), 403
            return redirect(url_for("metier.inventaire_login"))
        return f(*a, **k)
    return w


def rows(rs):
    return [dict(r) for r in rs]


# ---------------- Intervention ----------------
@bp.route("/intervention")
@need_inter
def intervention():
    d = _db()
    return render_template("intervention.html", clients=rows(d.list_clients()),
                           fluides=rows(d.list_fluides()), today=date.today().isoformat())


@bp.route("/api/bouteilles")
@need_inter
def api_bouteilles():
    d = _db()
    return jsonify({"neuf": rows(d.list_bouteilles_neuf_disponibles()),
                    "usage": rows(d.list_bouteilles_usage_disponibles(_iid()))})


@bp.route("/api/intervention", methods=["POST"])
@need_inter
def api_intervention():
    d = _db()
    iid = _iid()
    p = request.get_json(silent=True) or {}
    try:
        client_id = p.get("client_id")
        new_client = (p.get("client_nom") or "").strip()
        if new_client:
            client_id = d.create_client(new_client, p.get("client_adresse") or "")
        if not client_id:
            raise ValueError("Client obligatoire.")
        client_id = int(client_id)
        dt = (p.get("date") or date.today().isoformat())[:10]
        charges, recups = [], []
        for c in p.get("charges") or []:
            bb = d.get_bouteille(int(c["bouteille_id"]))
            if not bb or bb["etat"] != "neuf" or bb["statut"] != "en_service":
                raise ValueError("Charge : la bouteille doit être neuf et en service.")
            charges.append({"bouteille_id": int(c["bouteille_id"]),
                            "masse_kg": _num(c.get("masse_kg"), "Masse charge")})
        created = []
        for r in p.get("recup") or []:
            masse = _num(r.get("masse_kg"), "Masse récup")
            cerfa = (r.get("cerfa_numero") or "").strip()
            if not cerfa:
                raise ValueError("N° CERFA obligatoire pour chaque récup.")
            bid = r.get("bouteille_id")
            if not bid:  # nouvelle bouteille usagée vide
                num = (r.get("new_numero") or "").strip()
                if not num:
                    raise ValueError("Récup : choisir une bouteille usagée ou saisir un n° neuf.")
                if d.get_bouteille_by_numero(num):
                    raise ValueError(f"N° {num} existe déjà.")
                tare = _num(r.get("new_tare_kg"), "Tare bouteille récup")
                bid = d.create_bouteille(num, int(r["new_fluide_id"]), "usage", tare, tare,
                                         detenteur_id=iid, intervenant_id=iid,
                                         motif="création récup (web intervention)")
                created.append(num)
            bb = d.get_bouteille(int(bid))
            if not bb or bb["etat"] != "usage" or bb["statut"] != "en_service":
                raise ValueError("Récup : la bouteille doit être usagée et en service.")
            recups.append({"bouteille_id": int(bid), "masse_kg": masse, "cerfa_numero": cerfa})
        if not charges and not recups:
            raise ValueError("Au moins une ligne charge ou récup.")
        nid = d.create_intervention(iid, client_id, dt, p.get("equipement") or "",
                                    p.get("notes") or "", charges, recups)
    except (ValueError, KeyError, TypeError) as e:
        return jsonify({"ok": False, "error": str(e)}), 400
    except Exception as e:  # sqlite
        return jsonify({"ok": False, "error": f"Erreur base : {e}"}), 400
    flash(f"Intervention #{nid} enregistrée ({len(charges)} charge(s), {len(recups)} récup(s)).", "ok")
    return jsonify({"ok": True, "id": nid, "bouteilles_creees": created})


# ---------------- Restitution ----------------
@bp.route("/restitution")
@need_inter
def restitution():
    d = _db()
    mine = [r for r in rows(d.mes_bouteilles(_iid()))]
    return render_template("restitution.html", bouteilles=mine, today=date.today().isoformat())


@bp.route("/api/bouteille/<path:numero>")
@need_inter
def api_bouteille(numero):
    d = _db()
    b = d.get_bouteille_by_numero(numero)
    if not b:
        return jsonify({"ok": False, "error": "Bouteille introuvable"}), 404
    b = dict(b)
    b["masse_kg"] = round(d.masse_bouteille(b["id"]), 3)
    b["cerfa_lies"] = rows(d.list_cerfa_for_bouteille(b["id"]))
    b["cerfa_dispo"] = rows(d.list_cerfa_rattacheables()) if b["etat"] == "usage" else []
    return jsonify({"ok": True, "bouteille": b})


@bp.route("/api/restitution", methods=["POST"])
@need_inter
def api_restitution():
    d = _db()
    p = request.get_json(silent=True) or {}
    try:
        numero = (p.get("numero") or "").strip()
        if not numero:
            raise ValueError("N° bouteille obligatoire.")
        b = d.get_bouteille_by_numero(numero)
        if not b:
            raise ValueError(f"Bouteille introuvable : {numero}")
        tare = _num(p.get("tare_kg"), "Tare")
        poids = _num(p.get("poids_affiche_kg"), "Poids affiché")
        gaz = round(poids - tare, 6)
        if gaz < -1e-9:
            raise ValueError(f"Poids affiché ({poids}) < tare ({tare}).")
        gaz = max(gaz, 0.0)
        cerfa_ids = [int(x) for x in (p.get("cerfa_ids") or [])]
        if b["etat"] == "usage" and not cerfa_ids and not d.list_cerfa_for_bouteille(b["id"]):
            raise ValueError("Usagé : au moins un CERFA des récup concernées.")
        rid = d.create_restitution(_iid(), numero, (p.get("date") or date.today().isoformat())[:10],
                                   tare, gaz, p.get("notes") or "", cerfa_ids)
    except (ValueError, TypeError) as e:
        return jsonify({"ok": False, "error": str(e)}), 400
    flash(f"Restitution {numero} enregistrée ({b['etat']}, gaz {round(gaz,3)} kg).", "ok")
    return jsonify({"ok": True, "id": rid, "gaz_kg": round(gaz, 3)})


# ---------------- Inventaire* ----------------
@bp.route("/inventaire/login", methods=["GET", "POST"])
def inventaire_login():
    d = _db()
    definir = not d.mdp_inventaire_defini()
    if request.method == "POST":
        if definir:
            # Premier accès : aucun mot de passe enregistré -> l'utilisateur le définit ici.
            nouveau = request.form.get("nouveau") or ""
            confirm = request.form.get("confirmation") or ""
            if len(nouveau) < dbmod.MDP_INVENTAIRE_MIN:
                flash(f"Mot de passe : {dbmod.MDP_INVENTAIRE_MIN} caractères minimum.", "error")
            elif nouveau != confirm:
                flash("Les deux saisies ne correspondent pas.", "error")
            else:
                d.set_mdp_inventaire(nouveau)
                session["inv_ok"] = True
                flash("Mot de passe Inventaire* défini.", "ok")
                return redirect(url_for("metier.inventaire"))
        elif d.check_mdp_inventaire(request.form.get("mdp") or ""):
            session["inv_ok"] = True
            return redirect(url_for("metier.inventaire"))
        else:
            flash("Mot de passe incorrect.", "error")
    return render_template("inventaire_login.html", definir=definir,
                           min_len=dbmod.MDP_INVENTAIRE_MIN)


@bp.route("/inventaire/logout")
def inventaire_logout():
    session.pop("inv_ok", None)
    return redirect(url_for("dash"))


@bp.route("/inventaire")
@need_inv
def inventaire():
    d = _db()
    stock = rows(d.v_stock("statut='en_service'"))
    tot = {"neuf": 0.0, "usage": 0.0}
    for r in stock:
        tot[r["etat"]] = round(tot[r["etat"]] + float(r["masse_kg"] or 0), 3)
    ajusts = rows(d.fetchall(
        "SELECT m.date,b.numero,m.type,m.delta_kg,m.motif,i.periode,i.annee FROM mouvements m "
        "JOIN bouteilles b ON b.id=m.bouteille_id LEFT JOIN inventaires i ON i.id=m.inventaire_id "
        "WHERE m.type IN ('ajust_surplus','ajust_perte') ORDER BY m.id DESC LIMIT 50"))
    exports = rows(d.fetchall("SELECT * FROM exports_log ORDER BY id DESC LIMIT 20"))
    y = date.today().year
    return render_template("inventaire.html", stock=stock, tot=tot, ajusts=ajusts,
                           cerfas=rows(d.list_cerfa_bouteilles_detail()),
                           manquants=len(d.v_cerfa_a_pointer()), exports=exports,
                           annee=y, periode="juin" if date.today().month <= 6 else "decembre")


@bp.route("/api/inventaire/stock")
@need_inv
def api_inv_stock():
    return jsonify(rows(_db().v_stock()))


@bp.route("/inventaire/ajustement", methods=["POST"])
@need_inv
def inventaire_ajustement():
    d = _db()
    f = request.form
    try:
        b = d.get_bouteille_by_numero(f.get("numero") or "")
        if not b:
            raise ValueError("Bouteille introuvable.")
        typ = f.get("type")
        if typ not in ("ajust_surplus", "ajust_perte"):
            raise ValueError("Type invalide.")
        masse = _num(f.get("masse_kg"), "Masse")
        if masse <= 0:
            raise ValueError("Masse > 0 requise.")
        if typ == "ajust_perte" and masse > d.masse_bouteille(b["id"]) + 1e-9:
            raise ValueError("Perte supérieure au stock de la bouteille.")
        inv = d.get_or_create_inventaire(f.get("periode"), int(f.get("annee")))
        motif = (f.get("motif") or "").strip()
        if not motif:
            raise ValueError("Motif obligatoire (traçabilité).")
        d.ajustement(b["id"], inv, typ, masse, _iid(), motif)
        flash(f"Ajustement {typ.replace('ajust_','')} {masse} kg sur {b['numero']} tracé.", "ok")
    except (ValueError, TypeError) as e:
        flash(str(e), "error")
    return redirect(url_for("metier.inventaire"))


@bp.route("/inventaire/cerfa/pointer", methods=["POST"])
@need_inv
def inventaire_pointer():
    f = request.form
    _db().pointer_cerfa(int(f["cerfa_id"]), int(f["bouteille_id"]), f.get("present") == "1", _iid())
    return redirect(url_for("metier.inventaire") + "#cerfa")


@bp.route("/inventaire/export/<typ>", methods=["POST"])
@need_inv
def inventaire_export(typ):
    if typ not in ("compta", "logistique", "trackdechets"):
        abort(404)
    path, n, nav, msg = _db().export_csv(typ, _iid())
    flash(f"Export {typ} : {n} ligne(s) → {path.name}", "ok")
    if nav:
        flash("⚠ " + msg, "warn")
    session["last_export"] = path.name
    return redirect(url_for("metier.inventaire") + "#exports")


@bp.route("/inventaire/fichier/<name>")
@need_inv
def inventaire_fichier(name):
    return send_from_directory(str(dbmod.EXPORTS_DIR), name, as_attachment=True)


@bp.route("/inventaire/mdp", methods=["POST"])
@need_inv
def inventaire_mdp():
    d = _db()
    f = request.form
    if not d.check_mdp_inventaire(f.get("ancien") or ""):
        flash("Ancien mot de passe incorrect.", "error")
    elif len(f.get("nouveau") or "") < dbmod.MDP_INVENTAIRE_MIN:
        flash(f"Nouveau mot de passe : {dbmod.MDP_INVENTAIRE_MIN} caractères minimum.", "error")
    else:
        d.set_mdp_inventaire(f["nouveau"])
        flash("Mot de passe inventaire modifié.", "ok")
    return redirect(url_for("metier.inventaire"))
