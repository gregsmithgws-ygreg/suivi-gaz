"""Flask app — dash intervenant (Chart.js + pastilles bouteille). SQLite via db.py."""
from __future__ import annotations

import hashlib
import os
import secrets
from pathlib import Path

from flask import (
    Flask,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

import sys

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from db import Database  # noqa: E402

_PALETTE = [
    "#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd",
    "#8c564b", "#e377c2", "#7f7f7f", "#bcbd22", "#17becf",
    "#4e79a7", "#f28e2b", "#59a14f", "#e15759", "#b07aa1",
]


def color_for_fluide(code: str) -> str:
    h = int(hashlib.md5(code.encode("utf-8")).hexdigest(), 16)
    return _PALETTE[h % len(_PALETTE)]


def _secret_key() -> str:
    """Clé de session Flask : SUIVI_SECRET_KEY si définie, sinon clé aléatoire
    conservée dans .suivi_secret (ignoré par git)."""
    env = os.environ.get("SUIVI_SECRET_KEY")
    if env:
        return env
    f = ROOT / ".suivi_secret"
    try:
        if f.exists():
            v = f.read_text(encoding="utf-8").strip()
            if v:
                return v
        v = secrets.token_hex(32)
        f.write_text(v, encoding="utf-8")
        return v
    except OSError:
        return secrets.token_hex(32)


def create_app(db_path: Path | None = None) -> Flask:
    app = Flask(
        __name__,
        template_folder=str(Path(__file__).parent / "templates"),
        static_folder=str(Path(__file__).parent / "static"),
    )
    app.secret_key = _secret_key()
    db = Database(db_path)
    app.config["DB"] = db
    from web.metier import bp as metier_bp
    app.register_blueprint(metier_bp)

    @app.context_processor
    def inject_globals():
        return {"color_for_fluide": color_for_fluide}

    def _current_intervenant_id() -> int | None:
        iid = session.get("intervenant_id")
        return int(iid) if iid is not None else None

    @app.route("/")
    def index():
        if not db.exists():
            flash("Base absente — lancez python init_db.py", "error")
            return render_template("setup.html")
        inters = db.list_intervenants()
        iid = _current_intervenant_id()
        if iid is None and inters:
            return redirect(url_for("choisir_intervenant"))
        return redirect(url_for("dash"))

    @app.route("/intervenant", methods=["GET", "POST"])
    def choisir_intervenant():
        inters = db.list_intervenants()
        if request.method == "POST":
            try:
                iid = int(request.form.get("intervenant_id") or 0)
            except ValueError:
                flash("Intervenant invalide.", "error")
                return redirect(url_for("choisir_intervenant"))
            if not any(int(r["id"]) == iid for r in inters):
                flash("Intervenant inconnu.", "error")
                return redirect(url_for("choisir_intervenant"))
            session["intervenant_id"] = iid
            return redirect(url_for("dash"))
        return render_template("intervenant.html", intervenants=inters)

    @app.route("/dash")
    def dash():
        iid = _current_intervenant_id()
        if iid is None:
            return redirect(url_for("choisir_intervenant"))
        inter = db.get_intervenant(iid)
        if not inter:
            session.pop("intervenant_id", None)
            return redirect(url_for("choisir_intervenant"))
        neuf = [dict(r) for r in db.mes_bouteilles_par_etat(iid, "neuf")]
        usage = [dict(r) for r in db.mes_bouteilles_par_etat(iid, "usage")]
        for lst in (neuf, usage):
            for r in lst:
                r["color"] = color_for_fluide(r["fluide"])
        fluides = [dict(r) for r in db.list_fluides(actifs_only=True)]
        totaux = db.totaux_perso(iid)
        return render_template(
            "dash.html",
            intervenant=dict(inter),
            neuf=neuf,
            usage=usage,
            fluides=fluides,
            totaux=totaux,
        )

    @app.route("/api/dash/<int:intervenant_id>")
    def api_dash(intervenant_id: int):
        """JSON pour Chart.js : 3 séries (neuf kg, usage kg, nb bouteilles) par fluide."""
        rows = [dict(r) for r in db.mes_bouteilles(intervenant_id)]
        neuf: dict[str, float] = {}
        usage: dict[str, float] = {}
        counts: dict[str, int] = {}
        for r in rows:
            code = r["fluide"]
            m = float(r["masse_kg"] or 0)
            code = code or "?"
            counts[code] = counts.get(code, 0) + 1
            if r["etat"] == "neuf":
                neuf[code] = round(neuf.get(code, 0) + m, 3)
            else:
                usage[code] = round(usage.get(code, 0) + m, 3)

        def pack(d: dict, as_int: bool = False):
            labels = sorted(d.keys())
            return {
                "labels": labels,
                "values": [int(d[k]) if as_int else d[k] for k in labels],
                "colors": [color_for_fluide(k) for k in labels],
            }

        return jsonify(
            {
                "neuf_kg": pack(neuf),
                "usage_kg": pack(usage),
                "nb_bouteilles": pack(counts, as_int=True),
                "totaux": db.totaux_perso(intervenant_id),
            }
        )

    @app.route("/bouteille/creer", methods=["POST"])
    def creer_bouteille():
        iid = _current_intervenant_id()
        if iid is None:
            flash("Choisissez un intervenant.", "error")
            return redirect(url_for("choisir_intervenant"))
        numero = (request.form.get("numero") or "").strip()
        etat = (request.form.get("etat") or "").strip()
        fluide_id_s = (request.form.get("fluide_id") or "").strip()
        tare_s = (request.form.get("tare_kg") or "").strip()
        poids_s = (request.form.get("poids_affiche_kg") or "").strip()
        if not numero:
            flash("N° / SN obligatoire.", "error")
            return redirect(url_for("dash"))
        if etat not in ("neuf", "usage"):
            flash("État invalide.", "error")
            return redirect(url_for("dash"))
        if not tare_s or not poids_s:
            flash("Tare et poids affiché obligatoires.", "error")
            return redirect(url_for("dash"))
        try:
            fluide_id = int(fluide_id_s)
            tare = float(tare_s.replace(",", "."))
            poids = float(poids_s.replace(",", "."))
        except ValueError:
            flash("Valeurs numériques invalides (tare / poids / fluide).", "error")
            return redirect(url_for("dash"))
        import math
        if not (math.isfinite(tare) and math.isfinite(poids)) or tare > 1000 or poids > 1000:
            flash("Tare / poids hors limites (0 à 1000 kg).", "error")
            return redirect(url_for("dash"))
        if db.get_bouteille_by_numero(numero):
            flash(f"Le N° {numero} existe déjà.", "error")
            return redirect(url_for("dash"))
        try:
            db.create_bouteille(
                numero=numero,
                fluide_id=fluide_id,
                etat=etat,
                tare_kg=tare,
                poids_affiche_kg=poids,
                detenteur_id=iid,
                intervenant_id=iid,
                motif="création tech (web dash)",
            )
            kg = round(poids - tare, 3)
            flash(f"Bouteille {numero} créée ({etat}) — {kg} kg gaz.", "ok")
        except Exception as e:
            flash(str(e), "error")
        return redirect(url_for("dash"))

    return app


if __name__ == "__main__":
    create_app().run(host="localhost", port=5000, debug=True)  # http://localhost:5000
