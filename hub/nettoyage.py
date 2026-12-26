"""Module A2 - Nettoyage avec Pandas. Chaque correction est comptée et tracée."""
import json

import pandas as pd

from .config import BRUT, PROPRE, RAPPORTS

SEGMENTS = {"PARTICULIER": "Particulier", "PROFESSIONNEL": "Professionnel", "PME": "PME"}


def nettoyer_transactions(tx, clients_connus):
    """Renvoie (transactions propres, transactions rejetées, journal des corrections)."""
    journal = {"lignes_recues": len(tx)}
    avant = len(tx)
    tx = tx.drop_duplicates("transaction_id").copy()
    journal["doublons_supprimes"] = avant - len(tx)

    iso = pd.to_datetime(tx.date_operation, format="%Y-%m-%d %H:%M:%S", errors="coerce")
    fr = pd.to_datetime(tx.date_operation, format="%d/%m/%Y %H:%M:%S", errors="coerce")
    journal["dates_format_francais_converties"] = int((iso.isna() & fr.notna()).sum())
    tx["date_operation"] = iso.fillna(fr)

    code = tx.code_pays_operation.str.strip().str.upper()
    journal["codes_pays_normalises"] = int((code != tx.code_pays_operation).sum())
    tx["code_pays_operation"] = code
    journal["canaux_manquants"] = int(tx.canal.isna().sum())
    tx["canal"] = tx.canal.fillna("Non renseigné")
    journal["montants_negatifs_corriges"] = int((tx.montant < 0).sum())
    tx["montant"] = tx.montant.abs()

    invalide = ~tx.client_id.isin(clients_connus) | tx.date_operation.isna() | tx.montant.isna()
    journal["lignes_rejetees"] = int(invalide.sum())
    rejets, tx = tx[invalide], tx[~invalide].sort_values("transaction_id").reset_index(drop=True)
    journal["lignes_conservees"] = len(tx)
    return tx, rejets, journal


def nettoyer_clients(cl):
    cl = cl.copy()
    propre = cl.segment.str.strip().str.upper().map(SEGMENTS)
    journal = {"segments_normalises": int((propre != cl.segment).sum())}
    cl["segment"] = propre
    cl["revenu_impute"] = cl.revenu_mensuel.isna()
    journal["revenus_imputes_mediane_segment"] = int(cl.revenu_impute.sum())
    cl["revenu_mensuel"] = cl.revenu_mensuel.fillna(cl.groupby("segment").revenu_mensuel.transform("median"))
    cl["tranche_age"] = pd.cut(cl.age, [0, 29, 44, 59, 120], labels=["20-29", "30-44", "45-59", "60+"]).astype(str)
    return cl, journal


def executer():
    clients, j_clients = nettoyer_clients(pd.read_csv(BRUT / "clients.csv", parse_dates=["date_ouverture", "date_cloture"]))
    tx, rejets, j_tx = nettoyer_transactions(pd.read_csv(BRUT / "transactions.csv"), clients.client_id)
    # keep_default_na=False : sans lui, un code comme "NA" serait lu comme une valeur manquante
    operations = pd.read_csv(BRUT / "operations.csv")
    taux = operations.set_index("operation_id").taux_commission
    tx["commission"] = (tx.montant * tx.operation_id.map(taux)).round(0)

    clients.to_csv(PROPRE / "clients.csv", index=False)
    tx.to_csv(PROPRE / "transactions.csv", index=False)
    rejets.to_csv(PROPRE / "transactions_rejetees.csv", index=False)
    operations.to_csv(PROPRE / "operations.csv", index=False)
    for nom in ("pays", "agences", "situations", "reclamations"):
        pd.read_csv(BRUT / f"{nom}.csv", keep_default_na=False).to_csv(PROPRE / f"{nom}.csv", index=False)
    journal = {"transactions": j_tx, "clients": j_clients}
    (RAPPORTS / "nettoyage.json").write_text(json.dumps(journal, indent=2, ensure_ascii=False), encoding="utf-8")
    return journal
