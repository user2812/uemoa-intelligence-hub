"""Module C1 - Prédiction du départ client à 3 mois, avec validation temporelle.

Le modèle est choisi sur juin 2025, puis évalué une seule fois sur septembre 2025,
une période qu'il n'a jamais vue. Aucun mélange aléatoire entre passé et futur.
"""
import json

import numpy as np
import pandas as pd
import shap
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .base import copier, lire
from .config import GRAINE, RACINE, RAPPORTS

ENTRAINEMENT = ["2024-09-30", "2024-12-31", "2025-03-31"]
VALIDATION, TEST, ACTUEL = "2025-06-30", "2025-09-30", "2025-12-31"
CAPACITE = .10  # part des clients que l'équipe commerciale peut contacter
LIBELLES = {
    "anciennete_annees": "Ancienneté", "age": "Âge", "nb_produits": "Nombre de produits", "banque_mobile": "Banque mobile",
    "segment_professionnel": "Segment professionnel", "segment_pme": "Segment PME", "log_revenu": "Niveau de revenu",
    "nb_ops_60j": "Opérations sur 60 jours", "tendance_activite": "Tendance d'activité",
    "jours_depuis_derniere_op": "Jours depuis la dernière opération", "part_mobile": "Part du canal mobile",
    "nb_reclamations_12m": "Réclamations sur 12 mois", "solde_en_mois_de_revenu": "Solde en mois de revenu",
    "variation_solde_3m": "Variation du solde sur 3 mois", "a_un_credit": "Crédit en cours", "jours_retard": "Jours de retard"}
VARIABLES = list(LIBELLES)


def variables(dates):
    sql = (RACINE / "sql" / "04_variables_churn.sql").read_text(encoding="utf-8")
    df = pd.concat([lire(sql, {"t": d}).assign(date_reference=d) for d in dates], ignore_index=True)
    df[VARIABLES] = df[VARIABLES].astype(float)
    return df


def modeles():
    return {
        "Référence (taux moyen)": DummyClassifier(strategy="prior"),
        "Régression logistique": make_pipeline(StandardScaler(), LogisticRegression(C=.1, max_iter=1000)),
        "Gradient boosting": HistGradientBoostingClassifier(max_iter=120, learning_rate=.05, max_leaf_nodes=8,
                                                            min_samples_leaf=60, l2_regularization=5, random_state=GRAINE)}


def mesurer(y, p):
    """Métriques adaptées à une cible rare. Le ciblage prend les CAPACITE % les plus à risque."""
    y, p = np.asarray(y), np.asarray(p)
    k = max(1, int(len(y) * CAPACITE))
    cible = np.argsort(-p, kind="stable")[:k]
    return {"roc_auc": roc_auc_score(y, p), "pr_auc": average_precision_score(y, p), "brier": brier_score_loss(y, p),
            "precision_top10": y[cible].mean(), "rappel_top10": y[cible].sum() / y.sum(), "lift_top10": y[cible].mean() / y.mean()}


def intervalle(y, p, metrique, tirages=1000):
    """Intervalle de confiance à 95 % par bootstrap."""
    rng, y, p = np.random.default_rng(GRAINE), np.asarray(y), np.asarray(p)
    valeurs = [metrique(y[i], p[i]) for i in (rng.integers(0, len(y), len(y)) for _ in range(tirages)) if y[i].any()]
    return [float(v) for v in np.percentile(valeurs, [2.5, 97.5])]


def expliquer(modele, fond, x):
    """Valeurs SHAP exactes pour les deux familles de modèles."""
    if hasattr(modele, "steps"):
        ech = modele[0]
        return shap.LinearExplainer(modele[-1], shap.maskers.Independent(ech.transform(fond), max_samples=len(fond))).shap_values(ech.transform(x))
    return shap.TreeExplainer(modele).shap_values(x)


def executer():
    tout = variables([*ENTRAINEMENT, VALIDATION, TEST, ACTUEL])
    jeu = lambda dates: tout[tout.date_reference.isin(dates)]
    app, val, test, actuel = jeu(ENTRAINEMENT), jeu([VALIDATION]), jeu([TEST]), jeu([ACTUEL])

    validation = {}
    for nom, m in modeles().items():
        m.fit(app[VARIABLES], app.cible)
        validation[nom] = mesurer(val.cible, m.predict_proba(val[VARIABLES])[:, 1])
    choisi = max((n for n in validation if "Référence" not in n), key=lambda n: validation[n]["pr_auc"])

    # Réentraînement avec la validation, puis test unique hors période
    connu = jeu([*ENTRAINEMENT, VALIDATION])
    resultats_test, proba = {}, {}
    for nom, m in modeles().items():
        proba[nom] = m.fit(connu[VARIABLES], connu.cible).predict_proba(test[VARIABLES])[:, 1]
        resultats_test[nom] = mesurer(test.cible, proba[nom])
    ic = {"roc_auc": intervalle(test.cible, proba[choisi], roc_auc_score),
          "pr_auc": intervalle(test.cible, proba[choisi], average_precision_score),
          "rappel_top10": intervalle(test.cible, proba[choisi], lambda y, p: mesurer(y, p)["rappel_top10"])}

    # Modèle de production : toutes les périodes dont la cible est connue
    final = jeu([*ENTRAINEMENT, VALIDATION, TEST])
    m = modeles()[choisi].fit(final[VARIABLES], final.cible)
    p = m.predict_proba(actuel[VARIABLES])[:, 1]
    contributions = expliquer(m, final[VARIABLES], actuel[VARIABLES])
    importance = pd.Series(np.abs(contributions).mean(0), VARIABLES).sort_values(ascending=False)

    def raison(ligne, i, rang):
        j = np.argsort(-contributions[i])[rang]
        return f"{LIBELLES[VARIABLES[j]]} ({ligne[VARIABLES[j]]:.1f})" if contributions[i, j] > 0 else ""

    actuel = actuel.reset_index(drop=True)
    scores = pd.DataFrame({"client_id": actuel.client_id, "date_reference": ACTUEL, "probabilite": p})
    scores["rang"] = scores.probabilite.rank(ascending=False, method="first").astype(int)
    scores["cible_campagne"] = scores.rang <= int(len(scores) * CAPACITE)
    for r in range(3):
        scores[f"raison_{r + 1}"] = [raison(l, i, r) for i, l in actuel.iterrows()]
    copier("score_churn", scores)

    # Calibration sur le test, par quintile de risque
    q = pd.qcut(proba[choisi], 5, labels=False, duplicates="drop")
    calibration = pd.DataFrame({"q": q, "p": proba[choisi], "y": test.cible.values}).groupby("q").agg(predit=("p", "mean"), observe=("y", "mean"))
    rapport = {"definition": "Clôture du compte dans les 92 jours suivant la date de référence",
               "effectifs": {n: {"lignes": len(d), "departs": int(d.cible.sum()), "taux": float(d.cible.mean())}
                             for n, d in (("entrainement", app), ("validation", val), ("test", test))},
               "modele_retenu": choisi, "validation_juin_2025": validation, "test_septembre_2025": resultats_test,
               "intervalles_95_test": ic, "calibration_test": calibration.to_dict("records"),
               "importance_shap": {LIBELLES[k]: float(v) for k, v in importance.items()}}
    (RAPPORTS / "churn.json").write_text(json.dumps(rapport, indent=2, ensure_ascii=False, default=float), encoding="utf-8")
    return rapport
