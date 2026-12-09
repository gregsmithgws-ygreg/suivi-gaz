-- Suivi gaz — schéma V6 (dash intervenant : inventaire tech + pastilles)
-- Compatible V5 : tables métier inchangées ; ajouts inventaires_tech*.
-- Un seul stock (neuf + usagé) ; masses en kg ; dates ISO 'YYYY-MM-DD'.
PRAGMA foreign_keys = ON;

DROP VIEW IF EXISTS v_export_trackdechets;
DROP VIEW IF EXISTS v_cerfa_a_pointer;
DROP VIEW IF EXISTS v_stock;
DROP TABLE IF EXISTS inventaires_tech_lignes;
DROP TABLE IF EXISTS inventaires_tech;
DROP TABLE IF EXISTS exports_log;
DROP TABLE IF EXISTS mouvements;
DROP TABLE IF EXISTS inventaires;
DROP TABLE IF EXISTS restitutions;
DROP TABLE IF EXISTS cerfa_bouteilles;
DROP TABLE IF EXISTS cerfa;
DROP TABLE IF EXISTS intervention_lignes;
DROP TABLE IF EXISTS interventions;
DROP TABLE IF EXISTS bouteilles;
DROP TABLE IF EXISTS clients;
DROP TABLE IF EXISTS fluides;
DROP TABLE IF EXISTS intervenants;
DROP TABLE IF EXISTS parametres;

CREATE TABLE parametres (cle TEXT PRIMARY KEY, valeur TEXT NOT NULL);

CREATE TABLE intervenants (
  id INTEGER PRIMARY KEY, nom TEXT NOT NULL, initiales TEXT UNIQUE NOT NULL,
  actif INTEGER NOT NULL DEFAULT 1 CHECK (actif IN (0,1)));

-- Référentiel fluides (F-Gas) : code ASHRAE, PRG/GWP, famille HFC/HFO/…
-- Colonne `prg` = Potentiel de Réchauffement Global (GWP100) — nom FR historique, = gwp.
CREATE TABLE fluides (
  id INTEGER PRIMARY KEY,
  code TEXT UNIQUE NOT NULL,          -- ex. R404A, R410, MO89
  nom TEXT,                           -- libellé
  prg INTEGER,                        -- GWP100 (entier) ; alias métier = gwp
  famille TEXT,                       -- HFC, HFO, HCFC, HC, CO2, NH3, autre…
  ashrae TEXT,                        -- désignation ASHRAE / formule courte
  formule TEXT,                       -- formule chimique ou composition
  actif INTEGER NOT NULL DEFAULT 1 CHECK (actif IN (0,1))
);

CREATE TABLE clients (
  id INTEGER PRIMARY KEY, nom TEXT NOT NULL, adresse TEXT, siret TEXT);

-- Modèle unifié : etat = 'neuf' | 'usage'. detenteur_id NULL = bouteille commune (stock global).
-- Pesée : tare obligatoire ; à la création kg_gaz = poids_affiche − tare
-- (poids_affiche = masse brute lue sur la balance = gaz + tare).
CREATE TABLE bouteilles (
  id INTEGER PRIMARY KEY,
  numero TEXT UNIQUE NOT NULL,
  fluide_id INTEGER NOT NULL REFERENCES fluides(id),
  etat TEXT NOT NULL CHECK (etat IN ('neuf','usage')),
  capacite_kg REAL,
  tare_kg REAL NOT NULL CHECK (tare_kg >= 0),  -- obligatoire (création / restitution)
  detenteur_id INTEGER REFERENCES intervenants(id),
  statut TEXT NOT NULL DEFAULT 'en_service'
    CHECK (statut IN ('en_service','restituee','sortie')),
  bsff_trackdechets TEXT,          -- n° suivi BSFF saisi à la sortie
  date_sortie TEXT,
  CHECK (statut <> 'sortie' OR (etat='usage' AND bsff_trackdechets IS NOT NULL) OR etat='neuf'));

CREATE TABLE interventions (
  id INTEGER PRIMARY KEY, date TEXT NOT NULL,
  intervenant_id INTEGER NOT NULL REFERENCES intervenants(id),
  client_id INTEGER NOT NULL REFERENCES clients(id),
  equipement TEXT, notes TEXT);

-- Charge (depuis bouteille neuf) ou récup (vers bouteille usagée)
CREATE TABLE intervention_lignes (
  id INTEGER PRIMARY KEY,
  intervention_id INTEGER NOT NULL REFERENCES interventions(id) ON DELETE CASCADE,
  sens TEXT NOT NULL CHECK (sens IN ('charge','recup')),
  bouteille_id INTEGER NOT NULL REFERENCES bouteilles(id),
  masse_kg REAL NOT NULL CHECK (masse_kg > 0));

-- CERFA : n° saisi à la récup (pas de formulaire), client lié via le CERFA
CREATE TABLE cerfa (
  id INTEGER PRIMARY KEY,
  numero TEXT UNIQUE NOT NULL,
  client_id INTEGER NOT NULL REFERENCES clients(id),
  intervention_id INTEGER REFERENCES interventions(id),
  date_saisie TEXT NOT NULL);

-- Rattachement CERFA <-> bouteille usagée + pointage de l'original papier (par bouteille)
CREATE TABLE cerfa_bouteilles (
  cerfa_id INTEGER NOT NULL REFERENCES cerfa(id),
  bouteille_id INTEGER NOT NULL REFERENCES bouteilles(id),
  masse_kg REAL,
  original_present INTEGER NOT NULL DEFAULT 0 CHECK (original_present IN (0,1)),
  date_pointage TEXT, pointe_par INTEGER REFERENCES intervenants(id),
  PRIMARY KEY (cerfa_id, bouteille_id),
  CHECK (original_present = 0 OR date_pointage IS NOT NULL));

-- Restitution : tare obligatoire + poids affiché balance ; gaz = poids_affiche − tare (+ CERFA si usagé)
CREATE TABLE restitutions (
  id INTEGER PRIMARY KEY, date TEXT NOT NULL,
  bouteille_id INTEGER NOT NULL REFERENCES bouteilles(id),
  intervenant_id INTEGER NOT NULL REFERENCES intervenants(id),
  pesee_brute_kg REAL NOT NULL, notes TEXT);

-- Inventaire semestriel (P&L juin / décembre)
CREATE TABLE inventaires (
  id INTEGER PRIMARY KEY, date TEXT NOT NULL,
  periode TEXT NOT NULL CHECK (periode IN ('juin','decembre')), annee INTEGER NOT NULL,
  cloture INTEGER NOT NULL DEFAULT 0, UNIQUE (periode, annee));

-- Grand livre : masse d'une bouteille = SUM(delta_kg)
CREATE TABLE mouvements (
  id INTEGER PRIMARY KEY, date TEXT NOT NULL,
  bouteille_id INTEGER NOT NULL REFERENCES bouteilles(id),
  type TEXT NOT NULL CHECK (type IN ('achat','charge','recup','restitution',
        'ajust_surplus','ajust_perte','sortie')),
  delta_kg REAL NOT NULL,
  intervenant_id INTEGER REFERENCES intervenants(id),
  intervention_ligne_id INTEGER REFERENCES intervention_lignes(id),
  restitution_id INTEGER REFERENCES restitutions(id),
  inventaire_id INTEGER REFERENCES inventaires(id),
  motif TEXT,
  CHECK (type NOT IN ('ajust_surplus','ajust_perte') OR inventaire_id IS NOT NULL));

CREATE TABLE exports_log (
  id INTEGER PRIMARY KEY, horodatage TEXT NOT NULL DEFAULT (datetime('now','localtime')),
  type TEXT NOT NULL CHECK (type IN ('compta','logistique','trackdechets')),
  fichier TEXT, nb_lignes INTEGER,
  -- Signalement seulement (jamais bloquant) : ex. originaux CERFA non pointés. Saisie Trackdéchets manuelle.
  nb_avertissements INTEGER NOT NULL DEFAULT 0, avertissement TEXT);

-- Inventaire déclaré par le tech (dashboard V6) — snapshot, n'altère pas le stock seul
CREATE TABLE inventaires_tech (
  id INTEGER PRIMARY KEY,
  date TEXT NOT NULL,
  intervenant_id INTEGER NOT NULL REFERENCES intervenants(id),
  notes TEXT,
  cree_le TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE inventaires_tech_lignes (
  id INTEGER PRIMARY KEY,
  inventaire_tech_id INTEGER NOT NULL REFERENCES inventaires_tech(id) ON DELETE CASCADE,
  fluide_id INTEGER NOT NULL REFERENCES fluides(id),
  etat TEXT NOT NULL CHECK (etat IN ('neuf','usage')),
  quantite_kg REAL NOT NULL CHECK (quantite_kg >= 0),
  numeros_sn TEXT,                 -- n° / SN bouteilles (texte libre, ex. CSV)
  bouteille_id INTEGER REFERENCES bouteilles(id)
);

CREATE INDEX ix_mvt_bouteille ON mouvements(bouteille_id);
CREATE INDEX ix_inv_tech_interv ON inventaires_tech(intervenant_id);
CREATE INDEX ix_inv_tech_lignes ON inventaires_tech_lignes(inventaire_tech_id);

CREATE INDEX ix_cb_bouteille ON cerfa_bouteilles(bouteille_id);
CREATE INDEX ix_fluides_famille ON fluides(famille);
CREATE INDEX ix_fluides_actif ON fluides(actif);

-- Inventaire simplifié (base des 3 exports)
CREATE VIEW v_stock AS
SELECT b.id, b.numero, b.etat, f.code AS fluide, f.famille AS fluide_famille, f.prg AS fluide_prg,
       b.statut,
       COALESCE(i.initiales,'COMMUN') AS detenteur,
       ROUND(COALESCE(SUM(m.delta_kg),0),3) AS masse_kg
FROM bouteilles b JOIN fluides f ON f.id=b.fluide_id
LEFT JOIN intervenants i ON i.id=b.detenteur_id
LEFT JOIN mouvements m ON m.bouteille_id=b.id
GROUP BY b.id;

-- Signalement des originaux CERFA papier non pointés (informatif, non bloquant)
CREATE VIEW v_cerfa_a_pointer AS
SELECT b.numero AS bouteille, c.numero AS cerfa, cl.nom AS client, cb.masse_kg
FROM cerfa_bouteilles cb JOIN cerfa c ON c.id=cb.cerfa_id
JOIN clients cl ON cl.id=c.client_id JOIN bouteilles b ON b.id=cb.bouteille_id
WHERE cb.original_present=0;

-- Bouteilles usagées exportables vers Trackdéchets (saisie manuelle).
-- Un original CERFA manquant NE BLOQUE PAS l'export : il est seulement signalé (originaux_manquants, alerte).
CREATE VIEW v_export_trackdechets AS
SELECT b.id, b.numero, f.code AS fluide, f.famille AS fluide_famille, f.prg AS fluide_prg,
       b.statut, b.bsff_trackdechets,
       COUNT(cb.cerfa_id) AS nb_cerfa,
       COALESCE(SUM(cb.original_present=0),0) AS originaux_manquants,
       CASE WHEN COALESCE(SUM(cb.original_present=0),0)>0
            THEN 'Original(aux) CERFA non pointé(s) - signalement, non bloquant' END AS alerte
FROM bouteilles b JOIN fluides f ON f.id=b.fluide_id
LEFT JOIN cerfa_bouteilles cb ON cb.bouteille_id=b.id
WHERE b.etat='usage' GROUP BY b.id;
