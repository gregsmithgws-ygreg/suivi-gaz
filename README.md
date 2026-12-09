# Suivi gaz

> **English summary.** *Suivi gaz* is a small web app (Python, Flask, SQLite) for tracking refrigerant gas cylinders, new and recovered, held by a small team of field technicians. Each technician has a dashboard with three Chart.js pie charts (new kg, used kg, number of cylinders per gas) and cylinder-shaped badges for new and recovered stock. Every weighing requires both the tare and the displayed weight. The app also covers interventions (charging / recovering gas, CERFA numbers), cylinder returns, and a password-protected inventory area (stock overview, adjustments, CSV exports, CERFA tracking, Trackdéchets / BSFF notes). It is a spin-off of [TechLabo](https://github.com/gregsmithgws-ygreg/techlabo-showcase), built with Grok. MIT license.

Appli **Python + Flask + SQLite** pour le suivi des bouteilles de gaz frigorigène (**neuf** / **récupéré**) d’une petite équipe d’intervenants.

L’interface cible est **web** (navigateur sur PC d’atelier ou tablette Android) :
- 3 camemberts **Chart.js** (neuf kg / usagé kg / nombre de bouteilles, par gaz)
- pastilles en **forme de bouteille** (CSS), colonnes Neuf | Récup.
- création et restitution de bouteille : **tare + poids affiché** obligatoires
- référentiel fluides par défaut : 13 gaz

La couche métier SQLite (`db.py` / `schema.sql`) est la source de vérité. Le dossier `app/` (CustomTkinter) est **legacy** (desktop Windows, optionnel).

## Plateforme

| Cible | Statut |
|-------|--------|
| **Navigateur** (PC atelier / tech) | **Cible** — Flask + HTML/CSS/JS |
| Tablette Android | **Visée** via navigateur (pas d’app native) |
| CustomTkinter Windows | **Legacy** |

## Installation et lancement

Prérequis : Python 3.10+.

```bash
cd suivi-gaz
python -m venv .venv
# Windows : .venv\Scripts\activate
# Linux / macOS : source .venv/bin/activate
pip install -r requirements.txt
python init_db.py
python run_web.py
```

Ouvrir http://localhost:5000 — choisir un intervenant → **Mon dash**.

Sous Windows, `run.bat` lance l’UI web en écoute réseau (`SUIVI_HOST=0.0.0.0`).

### Variables d’environnement

| Variable | Défaut | Rôle |
|----------|--------|------|
| `SUIVI_HOST` | `localhost` | Adresse d’écoute (`0.0.0.0` pour un accès depuis le réseau / une tablette) |
| `SUIVI_PORT` | `5000` | Port HTTP |
| `SUIVI_OPEN` | — | `1` : ouvre le navigateur au démarrage |
| `SUIVI_INVENTAIRE_PWD` | — | Mot de passe Inventaire* utilisé par `python init_db.py` (stocké haché). S’il est absent, le mot de passe se définit au premier accès (voir ci-dessous). |
| `SUIVI_SECRET_KEY` | — | Clé de session Flask. Sinon, une clé aléatoire est générée et conservée dans `.suivi_secret` (ignoré par git). |

## Mot de passe Inventaire*

Aucun mot de passe n’est fourni dans le code. Deux façons de le définir :

1. **Au premier accès** : ouvrez **Inventaire\*** dans l’UI web. Si aucun mot de passe n’est enregistré, la page demande d’en choisir un (6 caractères minimum, avec confirmation).
2. **À l’initialisation** : définissez la variable `SUIVI_INVENTAIRE_PWD` avant `python init_db.py` :

   ```bash
   # Windows (PowerShell)
   $env:SUIVI_INVENTAIRE_PWD = "un-mot-de-passe"
   # Linux / macOS
   export SUIVI_INVENTAIRE_PWD="un-mot-de-passe"
   python init_db.py
   ```

Le mot de passe est stocké **haché** (werkzeug, scrypt) dans la table `parametres`, clé `mdp_inventaire`. Il peut être changé depuis la page Inventaire* (ancien + nouveau). Une ancienne base où il était en clair est migrée automatiquement en haché à la première connexion réussie.

`python init_db.py` **recrée** la base : le mot de passe est donc réinitialisé (supprimé, ou repris de `SUIVI_INVENTAIRE_PWD`).

Dans le legacy CustomTkinter, si aucun mot de passe n’est défini, l’écran Inventaire* indique comment en définir un.

## Écrans

Navigation : **Mon dash | Intervention | Restitution | Inventaire\***

1. **Choix intervenant** au démarrage (liste `intervenants`) — pas de login complexe.
2. **Mon dash** :
   - Boutons **Rafraîchir** + **Déclarer un inventaire** (fluides, quantités kg, n°/SN → tables `inventaires_tech` / `inventaires_tech_lignes`).
   - **3 camemberts** côte à côte : neuf kg / usagé kg / nombre de bouteilles, par gaz (couleurs stables par code fluide).
   - Sous les camemberts : **deux colonnes** Neuf | Récup. avec **pastilles en forme de bouteille** (fluide + kg ; n°/SN au survol) et bouton **créer bouteille**.
3. **Intervention** : date, client, machine, lignes charge neuf et/ou récup usagé (+ n° CERFA).
4. **Restitution** : onglets *Neuf vide* | *Usagé* — tare + poids affiché (gaz dérivé).
5. **Inventaire\*** (protégé par mot de passe) : vue `v_stock`, fluides, achats, ajustements tracés, exports CSV (compta, logistique, Trackdéchets), pointage des originaux CERFA.

## Règle de pesée (tare obligatoire)

À la **création** (dash / achat / récup vide) et à la **restitution** :

1. **Tare kg** — obligatoire
2. **Poids affiché kg** — lecture balance (gaz + tare), obligatoire
3. **kg gaz** = poids affiché − tare (stocké via un mouvement)

Valable neuf comme récup vide (vide ⇒ poids ≈ tare ⇒ kg ≈ 0). `bouteilles.tare_kg` est `NOT NULL`.

## CERFA, Trackdéchets / BSFF

- Les n° CERFA sont rattachés aux bouteilles ; le pointage des originaux papier se fait dans Inventaire*. Un original manquant est **signalé** (vue `v_cerfa_a_pointer`), pas bloquant.
- La vue `v_export_trackdechets` liste les bouteilles usagées exportables vers Trackdéchets (bordereau BSFF, champ `bsff_trackdechets`). La déclaration se fait **manuellement** sur Trackdéchets : pas d’API.

## Données de démo

`python init_db.py` recrée `suivi_gaz.db` avec des données **fictives** :

- 3 intervenants : Alice Martin / Bruno Petit / Chloé Roux
- 2 clients : Boulangerie Dupont / Clinique Saint-Jean
- **référentiel fluides par défaut** (13 codes) :
  `R23`, `R404A`, `R134A`, `R507A`, `MO89` (mélange type R413A), `R448A`, `R452A`, `R508B`,
  `R410`, `R449`, `R407`, `R417`, `R455`
  — codes sans lettre (`R410`…) stockés **tels quels** (pas de normalisation en R410A).
  PRG (GWP100, AR4) : `R407` = NULL (A/C/F ambigu) ; grades usuels notés dans `nom`.
- **aucune bouteille** au départ : créer via dash « + Créer bouteille » ou Inventaire* → Achat
- aucun mot de passe Inventaire* (sauf si `SUIVI_INVENTAIRE_PWD` est défini)

## Arborescence

```
suivi-gaz/
├── run_web.py           # Lance l’UI web Flask
├── run.bat              # Windows : lance l’UI web en écoute réseau
├── init_db.py           # Recrée suivi_gaz.db + seed (13 fluides, données fictives)
├── db.py                # Accès SQLite (schéma V6)
├── schema.sql           # Schéma ; tare_kg NOT NULL ; pesée poids − tare
├── requirements.txt     # flask (+ legacy CustomTkinter commenté)
├── main.py              # Legacy CustomTkinter
├── exports/             # Exports CSV générés (ignorés par git)
├── web/                 # UI web (cible)
│   ├── app.py
│   ├── metier.py        # Intervention, restitution, inventaire
│   ├── templates/
│   └── static/          # CSS pastilles + JS (Chart.js)
├── app/                 # Legacy CustomTkinter
│   └── screens/
└── LICENSE              # MIT
```

## Legacy CustomTkinter (Windows desktop)

```bash
pip install customtkinter matplotlib
python main.py
```

Préférer `python run_web.py`.

## Limites connues

- Serveur de développement Flask (`debug=True`) : à ne pas exposer sur Internet ; usage prévu sur un poste ou un réseau local d’atelier.
- Graphiques Chart.js chargés depuis un CDN (jsdelivr) : connexion Internet nécessaire pour les camemberts, sauf hébergement local du fichier.
- Tablette : via navigateur ; pas d’APK native.
- Pas de packaging `.exe` / PyInstaller.
- Pas de déclaration Trackdéchets en ligne.
- Pas de rôles : seul le mot de passe Inventaire* protège la zone globale, et le choix d’intervenant n’est pas authentifié.
- SQLite local, pas de sync multi-poste.
- Inventaire tech = déclaration / audit ; pas de recalage automatique des masses.
- Pas de suite de tests automatisés.

## Origine

Spin-off de **TechLabo**, application terrain pour techniciens d’équipements de laboratoire, construit avec **Grok**.

## Licence

[MIT](LICENSE) — Copyright (c) 2026 Ygreg
