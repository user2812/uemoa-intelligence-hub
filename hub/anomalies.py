"""Module C2 - Détection non supervisée d'opérations atypiques.

Isolation Forest est entraîné sans étiquette sur le passé (jusqu'à juin 2025) puis évalué
sur le second semestre 2025. Les étiquettes injectées ne servent qu'à l'évaluation.
"""
import json

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.metrics import average_precision_score

from .base import copier, lire
from .config import BRUT, GRAINE, RAPPORTS

COUPURE = pd.Timestamp("2025-07-01")
BUDGET = .005  # 0,5 % des opérations débitrices peuvent être examinées
VARIABLES = ["ecart_montant", "montant_sur_revenu", "nb_ops_1h", "hors_pays", "nuit", "hors_pays_et_nuit"]


def preparer(tx):
    """Variables causales : chaque opération n'est comparée qu'au passé du client."""
    tx = tx.sort_values(["client_id", "date_operation", "transaction_id"]).reset_index(drop=True)
    log_m = np.log(tx.montant)
    reference = np.log(tx.revenu_mensuel * tx.operation.map(tx.groupby("operation").apply(
        lambda g: (g.montant / g.revenu_mensuel)[g.date_operation < COUPURE].median(), include_groups=False)))
    ecart = log_m - reference                       # écart au montant habituel de ce type d'opération
    passe = ecart.groupby(tx.client_id).transform(lambda s: s.shift().expanding(3).median()).fillna(0)
    tx["ecart_montant"] = (ecart - passe).clip(lower=0)
    tx["montant_sur_revenu"] = np.log1p(tx.montant / tx.revenu_mensuel)
    temps = tx.client_id.to_numpy() * 10**10 + (tx.date_operation - pd.Timestamp("2020-01-01")).dt.total_seconds().to_numpy().astype("int64")
    tx["nb_ops_1h"] = np.arange(len(tx)) - np.searchsorted(temps, temps - 3600, side="left") + 1
    tx["hors_pays"] = (tx.code_pays_operation != tx.code_pays).astype(int)
    tx["nuit"] = (tx.date_operation.dt.hour < 5).astype(int)
    tx["hors_pays_et_nuit"] = tx.hors_pays * tx.nuit
    return tx


def motif(l):
    if l.nb_ops_1h >= 3:
        return f"{int(l.nb_ops_1h)} opérations en moins d'une heure"
    if l.hors_pays and l.nuit:
        return "Opération de nuit hors du pays du client"
    if l.ecart_montant > 1:
        return f"Montant {np.exp(l.ecart_montant):.0f} fois supérieur à l'habitude"
    if l.montant_sur_revenu > np.log1p(1.5):
        return f"Montant égal à {np.expm1(l.montant_sur_revenu):.1f} mois de revenu"
    return "Opération hors du pays du client" if l.hors_pays else "Combinaison inhabituelle"


def bilan(test, colonne_alerte, score):
    a, v = test[colonne_alerte], test.type_anomalie != ""
    rafales = test[test.type_anomalie == "rafale"]
    episodes = rafales.groupby(["client_id", rafales.date_operation.dt.date])[colonne_alerte].max()
    return {"alertes": int(a.sum()), "precision": float(v[a].mean()), "rappel": float(a[v].mean()),
            "pr_auc": float(average_precision_score(v, test[score])),
            "rappel_par_type": {t: float(g[colonne_alerte].mean()) for t, g in test[v].groupby("type_anomalie")},
            "rafales_reperees_au_moins_une_alerte": float(episodes.mean())}


def executer():
    tx = preparer(lire("""
        SELECT f.transaction_id, f.client_id, f.date_operation, f.montant::float8 AS montant, f.code_pays_operation, f.canal,
               o.operation, c.revenu_mensuel::float8 AS revenu_mensuel, a.code_pays
        FROM hub.fait_transaction f JOIN hub.dim_operation o USING (operation_id)
        JOIN hub.dim_client c USING (client_id) JOIN hub.dim_agence a USING (agence_id) WHERE o.sens = -1"""))
    passe = tx.date_operation < COUPURE
    foret = IsolationForest(n_estimators=200, max_samples=1024, random_state=GRAINE).fit(tx.loc[passe, VARIABLES])
    tx["score"] = -foret.score_samples(tx[VARIABLES])
    tx["alerte"] = tx.score > np.quantile(tx.score[passe], 1 - BUDGET)
    # Référence simple : règle sur le montant seul, au même budget
    tx["alerte_regle"] = tx.ecart_montant > np.quantile(tx.ecart_montant[passe], 1 - BUDGET)

    verite = pd.read_csv(BRUT / "anomalies_verite.csv").set_index("transaction_id").type_anomalie
    tx["type_anomalie"] = tx.transaction_id.map(verite).fillna("")
    test = tx[~passe]
    tx["motif"] = ""
    tx.loc[tx.alerte, "motif"] = [motif(l) for l in tx[tx.alerte].itertuples()]
    copier("score_anomalie", tx[["transaction_id", "score", "alerte", "motif"]])
    rapport = {"periode_test": "Juillet à décembre 2025", "operations_testees": len(test),
               "anomalies_injectees": int((test.type_anomalie != "").sum()), "budget_alertes": BUDGET,
               "isolation_forest": bilan(test, "alerte", "score"), "regle_montant_seul": bilan(test, "alerte_regle", "ecart_montant")}
    (RAPPORTS / "anomalies.json").write_text(json.dumps(rapport, indent=2, ensure_ascii=False), encoding="utf-8")
    return rapport
