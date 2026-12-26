"""Module A3 - PostgreSQL : schéma, chargement, contrôles qualité, exports."""
import json
import re

import pandas as pd
import psycopg

from .config import DATABASE_URL, POWERBI, PROPRE, RACINE, RAPPORTS

COLONNES = {
    "dim_agence": "agence_id, agence, ville, code_pays, pays",
    "dim_operation": "operation_id, operation, sens, taux_commission",
    "dim_client": "client_id, segment, age, tranche_age, revenu_mensuel, revenu_impute, agence_id, date_ouverture, "
                  "date_cloture, nb_produits, banque_mobile, solde_initial",
    "fait_transaction": "transaction_id, client_id, operation_id, date_jour, date_operation, canal, code_pays_operation, montant, commission",
    "fait_situation_mensuelle": "client_id, date_situation, solde_depots, encours_credit, jours_retard",
    "fait_reclamation": "reclamation_id, client_id, date_reclamation, motif",
}


def connexion():
    return psycopg.connect(DATABASE_URL)


def lire(sql, params=None):
    with connexion() as cx, cx.cursor() as cur:
        cur.execute(sql, params)
        df = pd.DataFrame(cur.fetchall(), columns=[c.name for c in cur.description])
    for i, c in enumerate(df.columns):  # Decimal vers float
        if df[c].dtype == object and df[c].map(lambda v: type(v).__name__ == "Decimal").any():
            df[c] = df[c].astype(float)
    return df


def copier(table, df, colonnes=None):
    """Chargement en masse par COPY."""
    colonnes = colonnes or ", ".join(df.columns)
    noms = [c.strip() for c in colonnes.split(",")]
    with connexion() as cx, cx.cursor() as cur:
        with cur.copy(f"COPY hub.{table} ({colonnes}) FROM STDIN (FORMAT csv, NULL '')") as flux:
            flux.write(df[noms].to_csv(index=False, header=False, lineterminator="\n"))


def requetes_nommees(fichier):
    texte = (RACINE / "sql" / fichier).read_text(encoding="utf-8")
    morceaux = re.split(r"^-- name: (.+)$", texte, flags=re.M)[1:]
    return dict(zip(morceaux[::2], (m.strip().rstrip(";") for m in morceaux[1::2])))


def charger():
    with connexion() as cx:
        cx.execute((RACINE / "sql" / "01_schema.sql").read_text(encoding="utf-8"))
    t = {n: pd.read_csv(PROPRE / f"{n}.csv", keep_default_na=False)
         for n in ("agences", "pays", "operations", "clients", "transactions", "situations", "reclamations")}
    t["transactions"]["date_jour"] = t["transactions"].date_operation.str[:10]
    sources = {"dim_agence": t["agences"].merge(t["pays"], on="code_pays"), "dim_operation": t["operations"],
               "dim_client": t["clients"], "fait_transaction": t["transactions"],
               "fait_situation_mensuelle": t["situations"], "fait_reclamation": t["reclamations"]}
    for table, df in sources.items():
        copier(table, df, COLONNES[table])
    with psycopg.connect(DATABASE_URL, autocommit=True) as cx:
        cx.execute("ANALYZE")
    return {table: len(df) for table, df in sources.items()}


def controler():
    """Exécute les contrôles SQL. Toute anomalie arrête le pipeline."""
    resultats = {nom: int(lire(sql).iloc[0, 0]) for nom, sql in requetes_nommees("02_controles_qualite.sql").items()}
    (RAPPORTS / "controles_qualite.json").write_text(json.dumps(resultats, indent=2, ensure_ascii=False), encoding="utf-8")
    echecs = {k: v for k, v in resultats.items() if v}
    if echecs:
        raise ValueError(f"Contrôles qualité en échec : {echecs}")
    return resultats


def analyser():
    """Exécute les requêtes d'analyse et écrit leurs résultats en Markdown."""
    lignes = ["# Résultats des analyses SQL", "", "Données synthétiques. Fichier généré par `run_pipeline.py`.", ""]
    for nom, sql in requetes_nommees("03_analyses.sql").items():
        df = lire(sql)
        lignes += [f"## {nom}", "", "| " + " | ".join(df.columns) + " |", "|" + "---|" * df.shape[1]]
        lignes += ["| " + " | ".join("" if pd.isna(v) else str(v) for v in r) + " |" for r in df.astype(object).values]
        lignes.append("")
    (RAPPORTS / "analyses_sql.md").write_text("\n".join(lignes), encoding="utf-8")


def exporter_powerbi():
    """Exporte le modèle en étoile en CSV (UTF-8 avec BOM, lisible par Power BI et Excel)."""
    tables = ["dim_date", *COLONNES, "score_churn", "score_anomalie"]
    for table in tables:
        sql = f"SELECT * FROM hub.{table}" + (" WHERE alerte" if table == "score_anomalie" else "")
        df = lire(sql)
        for c in df.select_dtypes("float"):  # montants entiers écrits sans ".0"
            if (df[c].dropna() % 1 == 0).all():
                df[c] = df[c].astype("Int64")
        df.to_csv(POWERBI / f"{table}.csv", index=False, encoding="utf-8-sig")
    controle = lire("""
        WITH s AS (SELECT * FROM hub.fait_situation_mensuelle WHERE date_situation = '2025-12-31'),
             t AS (SELECT * FROM hub.fait_transaction WHERE date_jour >= '2025-01-01')
        SELECT 'Clients actifs' AS mesure, (SELECT count(*) FROM s)::numeric AS valeur
        UNION ALL SELECT 'Total dépôts', (SELECT sum(solde_depots) FROM s)
        UNION ALL SELECT 'Total crédits', (SELECT sum(encours_credit) FROM s)
        UNION ALL SELECT 'Ratio crédits / dépôts', (SELECT round(sum(encours_credit) / sum(solde_depots), 4) FROM s)
        UNION ALL SELECT 'Taux de retard 90 j', (SELECT round(sum(encours_credit) FILTER (WHERE jours_retard > 90) / sum(encours_credit), 4) FROM s)
        UNION ALL SELECT 'Nombre d''opérations', (SELECT count(*) FROM t)
        UNION ALL SELECT 'Volume des opérations', (SELECT sum(montant) FROM t)
        UNION ALL SELECT 'Commissions', (SELECT sum(commission) FROM t)
        UNION ALL SELECT 'Commissions N-1', (SELECT sum(commission) FROM hub.fait_transaction WHERE date_jour < '2025-01-01')
        UNION ALL SELECT 'Clients perdus', (SELECT count(*) FROM hub.dim_client WHERE date_cloture BETWEEN '2025-01-01' AND '2025-12-31')
        UNION ALL SELECT 'Alertes anomalies', (SELECT count(*) FROM hub.score_anomalie a JOIN t USING (transaction_id) WHERE a.alerte)""")
    controle["valeur"] = [str(int(v)) if v % 1 == 0 else str(v) for v in controle.valeur]
    controle.to_csv(POWERBI.parent / "valeurs_de_controle_2025.csv", index=False, encoding="utf-8-sig")
    return tables
