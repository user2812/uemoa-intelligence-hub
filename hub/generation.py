"""Module A1 - Génération d'un jeu de données bancaires entièrement synthétique.

Aucune donnée réelle n'est utilisée. Des défauts de qualité et des anomalies sont
injectés volontairement pour que le nettoyage et la détection aient un sens.
"""
import numpy as np
import pandas as pd

from .config import BRUT, GRAINE

DEBUT, FIN = pd.Timestamp("2024-01-01"), pd.Timestamp("2025-12-31")
MOIS = pd.date_range(DEBUT, FIN, freq="MS")

PAYS = pd.DataFrame(
    [("BJ", "Bénin", .10), ("BF", "Burkina Faso", .12), ("CI", "Côte d'Ivoire", .27),
     ("GW", "Guinée-Bissau", .03), ("ML", "Mali", .12), ("NE", "Niger", .08),
     ("SN", "Sénégal", .20), ("TG", "Togo", .08)], columns=["code_pays", "pays", "poids"])
VILLES = {"BJ": ["Cotonou", "Porto-Novo", "Parakou"], "BF": ["Ouagadougou", "Bobo-Dioulasso", "Koudougou"],
          "CI": ["Abidjan", "Bouaké", "San-Pédro"], "GW": ["Bissau", "Bafatá", "Gabú"],
          "ML": ["Bamako", "Sikasso", "Ségou"], "NE": ["Niamey", "Zinder", "Maradi"],
          "SN": ["Dakar", "Thiès", "Saint-Louis"], "TG": ["Lomé", "Sokodé", "Kara"]}
# id, libellé, sens (+1 crédite le compte, -1 le débite), taux de commission, fréquence, montant relatif
OPERATIONS = pd.DataFrame(
    [(1, "Virement reçu", 1, .000, .00, 1.00), (2, "Dépôt espèces", 1, .000, .14, .30),
     (3, "Retrait espèces", -1, .002, .28, .42), (4, "Virement émis", -1, .003, .10, 1.60),
     (5, "Paiement marchand", -1, .004, .22, .15), (6, "Paiement facture", -1, .005, .12, .18),
     (7, "Transfert mobile", -1, .010, .14, .12)],
    columns=["operation_id", "operation", "sens", "taux_commission", "poids", "montant_relatif"])
CANAUX = np.array(["Agence", "GAB", "Mobile", "Web"])


def generer(n_clients=5000, graine=GRAINE):
    rng = np.random.default_rng(graine)
    agences = pd.DataFrame([(i + 1, f"Agence {v}", v, c) for i, (c, v) in enumerate(
        (c, v) for c in VILLES for v in VILLES[c])], columns=["agence_id", "agence", "ville", "code_pays"])

    # --- Clients ---------------------------------------------------------
    n = n_clients
    pays = rng.choice(PAYS.code_pays, n, p=PAYS.poids)
    rang = rng.choice(3, n, p=[.6, .25, .15])
    agence = np.array([agences.index[agences.code_pays == p][r] + 1 for p, r in zip(pays, rang)])
    segment = rng.choice(["Particulier", "Professionnel", "PME"], n, p=[.72, .18, .10])
    base = pd.Series(segment).map({"Particulier": 220e3, "Professionnel": 650e3, "PME": 3.2e6}).to_numpy()
    revenu = (base * rng.lognormal(0, .5, n)).round(-3)
    ouverture = pd.Timestamp("2012-01-01") + pd.to_timedelta(rng.integers(0, 4930, n), unit="D")
    produits = 1 + rng.binomial(4, .32, n)
    mobile = rng.random(n) < .55
    insatisfaction = rng.normal(0, 1, n)  # variable cachée, jamais exportée

    # --- Départs : risque mensuel dépendant de facteurs observables ou non ---
    anciennete = np.maximum((DEBUT - ouverture).days.to_numpy() / 365, 0)
    logit = (-4.75 + .75 * insatisfaction + .65 * (produits == 1) - .35 * mobile - .05 * anciennete)
    risque = 1 / (1 + np.exp(-logit))
    premier = np.searchsorted(MOIS, ouverture.values, side="right") - 1  # -1 si ouvert avant 2024
    premier = np.maximum(premier, 0)
    tirage = rng.random((n, len(MOIS))) < risque[:, None]
    tirage[np.arange(len(MOIS))[None, :] < premier[:, None] + 4] = False
    depart = np.where(tirage.any(1), tirage.argmax(1), 99)
    jour_depart = rng.integers(1, 28, n)
    cloture = pd.Series([MOIS[d] + pd.Timedelta(days=int(j)) if d < 99 else pd.NaT
                         for d, j in zip(depart, jour_depart)])

    # --- Activité mensuelle ----------------------------------------------
    m = np.arange(len(MOIS))[None, :]
    rythme_client = rng.gamma(4, .65, n)
    # Les dépenses sont calées sur le revenu : environ 3 % épargnés, quel que soit le nombre d'opérations
    attendu = OPERATIONS.poids * OPERATIONS.montant_relatif * np.exp(.55 ** 2 / 2)
    entrees, sorties = attendu[OPERATIONS.sens == 1].sum(), attendu[OPERATIONS.sens == -1].sum()
    ajustement = np.clip((.90 + entrees * rythme_client) / (sorties * rythme_client), .3, 6)
    rythme = rythme_client[:, None] * np.ones((1, len(MOIS)))
    rythme = rythme * np.where(np.isin(MOIS.month, [8, 12]), 1.25, 1.0)
    avant = depart[:, None] - m
    duree = rng.integers(2, 6, n)[:, None]
    baisse = rng.uniform(.25, 1.0, n)[:, None]  # certains départs sont brusques (peu de baisse)
    rythme = np.where((avant >= 0) & (avant <= duree), rythme * baisse, rythme)
    creux = rng.random((n, len(MOIS))) < .06    # creux temporaires de clients fidèles
    rythme = np.where(creux, rythme * .4, rythme)
    ouvert = (m >= premier[:, None]) & (m <= depart[:, None])
    nb = rng.poisson(rythme) * ouvert

    c_idx, m_idx = np.repeat(np.indices(nb.shape).reshape(2, -1), nb.ravel(), axis=1)
    op = rng.choice(OPERATIONS.operation_id, len(c_idx), p=OPERATIONS.poids)
    # un revenu par mois ouvert
    rc, rm = np.nonzero(ouvert)
    garde = rng.random(len(rc)) < .93
    c_idx = np.r_[c_idx, rc[garde]]; m_idx = np.r_[m_idx, rm[garde]]
    op = np.r_[op, np.ones(garde.sum(), int)]
    taille = len(c_idx)
    relatif = OPERATIONS.montant_relatif.to_numpy()[op - 1]
    montant = revenu[c_idx] * relatif * rng.lognormal(0, np.where(op == 1, .12, .55))
    montant = np.where(op >= 3, montant * ajustement[c_idx], montant)
    jours_mois = MOIS.days_in_month.to_numpy()[m_idx]
    jour = np.minimum((rng.random(taille) * jours_mois).astype(int), jours_mois - 1)
    heure = np.clip(rng.normal(13.5, 3.6, taille), 0, 23.99)
    quand = MOIS.values[m_idx] + pd.to_timedelta(jour, unit="D") + pd.to_timedelta((heure * 3600).astype(int), unit="s")
    p_canal = np.where(mobile[c_idx], .55, .10)
    canal = np.where(rng.random(taille) < p_canal, "Mobile", rng.choice(CANAUX, taille, p=[.45, .38, .05, .12]))
    etranger = rng.random(taille) < .02
    pays_op = np.where(etranger, rng.choice(PAYS.code_pays, taille), pays[c_idx])
    tx = pd.DataFrame({"client_id": c_idx + 1, "date_operation": quand, "operation_id": op,
                       "canal": canal, "code_pays_operation": pays_op, "montant": montant, "type_anomalie": ""})

    # --- Anomalies injectées (vérité terrain conservée à part) -------------
    def injecter(k, genre):
        a = tx[tx.operation_id != 1].sample(k, random_state=int(rng.integers(1e6))).copy()
        a["type_anomalie"] = genre
        return a.reset_index(drop=True)

    a1 = injecter(350, "montant inhabituel")
    a1["montant"] = revenu[a1.client_id - 1] * rng.uniform(1.5, 6.0, len(a1))
    a1["operation_id"] = rng.choice([3, 4, 7], len(a1))
    a2 = injecter(110, "rafale")
    a2 = a2.loc[a2.index.repeat(rng.integers(4, 8, len(a2)))].reset_index(drop=True)
    a2["date_operation"] += pd.to_timedelta(a2.groupby(["client_id", "date_operation"]).cumcount() * rng.integers(3, 9), unit="min")
    a2["operation_id"], a2["canal"] = 7, "Mobile"
    a2["montant"] = revenu[a2.client_id - 1] * rng.uniform(.04, .15, len(a2))
    a3 = injecter(300, "pays et heure atypiques")
    a3["code_pays_operation"] = [rng.choice(PAYS.code_pays[PAYS.code_pays != pays[c - 1]]) for c in a3.client_id]
    a3["date_operation"] = a3.date_operation.dt.normalize() + pd.to_timedelta(rng.integers(3600, 5 * 3600, len(a3)), unit="s")
    a3["operation_id"], a3["canal"] = 3, "GAB"
    a3["montant"] = revenu[a3.client_id - 1] * rng.uniform(.15, .6, len(a3))
    tx = pd.concat([tx, a1, a2, a3], ignore_index=True)

    borne = cloture.reindex(tx.client_id - 1).to_numpy()
    tx = tx[(tx.date_operation >= ouverture.values[tx.client_id - 1])
            & (pd.isna(borne) | (tx.date_operation.to_numpy() < borne)) & (tx.date_operation < FIN + pd.Timedelta(days=1))]
    tx["montant"] = tx.montant.clip(lower=500).round(0).astype("int64")

    # --- Soldes : quand un mois finirait à découvert, le client réalimente son compte.
    # Le calcul avance mois par mois et n'utilise jamais les flux futurs, sinon le solde
    # initial révélerait l'avenir et fausserait le modèle de churn.
    sens = OPERATIONS.sens.to_numpy()[tx.operation_id - 1]
    flux = np.zeros((n, len(MOIS)))
    mois_tx = (tx.date_operation.dt.year - 2024) * 12 + tx.date_operation.dt.month - 1
    np.add.at(flux, (tx.client_id - 1, mois_tx), sens * tx.montant)
    initial = (revenu * rng.lognormal(.6, .6, n)).round(0)
    solde, courant, apports = np.zeros_like(flux), initial.copy(), []
    for k, mois in enumerate(MOIS):
        courant = courant + flux[:, k]
        i = np.flatnonzero((courant < 0) & ouvert[:, k] & (depart > k))
        apport = (-courant[i] + revenu[i] * rng.uniform(.1, .5, len(i))).round(0)
        courant[i] += apport
        apports.append(pd.DataFrame({"client_id": i + 1, "date_operation": mois + pd.offsets.MonthEnd(0) + pd.Timedelta(hours=15),
                                     "operation_id": 2, "canal": "Agence", "code_pays_operation": pays[i],
                                     "montant": apport.astype("int64"), "type_anomalie": ""}))
        solde[:, k] = courant
    tx = pd.concat([tx, *apports], ignore_index=True)
    tx = tx.sort_values(["date_operation", "client_id"], kind="stable").reset_index(drop=True)
    tx.insert(0, "transaction_id", np.arange(1, len(tx) + 1))

    # --- Situations de fin de mois -----------------------------------------

    a_credit = rng.random(n) < .38
    montant_credit = revenu * rng.uniform(10, 36, n)
    duree_credit = rng.integers(24, 85, n)
    cycle = duree_credit + rng.integers(3, 18, n)  # un crédit soldé est renouvelé après une pause
    debut_credit = np.where(ouverture < DEBUT, -rng.integers(0, 85, n), premier + rng.integers(1, 12, n))
    fragile = rng.random(n) < pd.Series(segment).map({"Particulier": .06, "Professionnel": .08, "PME": .10}).to_numpy()
    situations, retard = [], np.zeros(n, int)
    for k in range(-12, len(MOIS)):  # 12 mois de mise en régime pour les retards
        position = (k - debut_credit) % cycle
        en_credit = a_credit & (k >= debut_credit) & (position < duree_credit)
        reste = np.where(en_credit, montant_credit * (1 - position / duree_credit), 0)
        impaye = rng.random(n) < np.where(fragile, .72, .03)
        retard = np.where(en_credit, np.where(impaye, np.minimum(retard + 30, 360), np.maximum(retard - 60, 0)), 0)
        if k < 0:
            continue
        actif, mois = ouvert[:, k] & (depart > k), MOIS[k]
        situations.append(pd.DataFrame({
            "client_id": np.arange(1, n + 1), "date_situation": mois + pd.offsets.MonthEnd(0),
            "solde_depots": solde[:, k], "encours_credit": reste.round(0), "jours_retard": retard})[actif])
    situations = pd.concat(situations, ignore_index=True)

    # --- Réclamations : signal bruité de l'insatisfaction ------------------
    taux = np.exp(-3.1 + .75 * insatisfaction)[:, None] * ouvert
    nbr = rng.poisson(taux)
    rc, rm = np.repeat(np.indices(nbr.shape).reshape(2, -1), nbr.ravel(), axis=1)
    rec = pd.DataFrame({"client_id": rc + 1, "date_reclamation": MOIS.values[rm] + pd.to_timedelta(rng.integers(0, 28, len(rc)), unit="D"),
                        "motif": rng.choice(["Frais", "Délai de traitement", "Carte", "Application mobile", "Accueil"], len(rc))})
    borne = cloture.reindex(rec.client_id - 1).to_numpy()
    rec = rec[(rec.date_reclamation >= ouverture.values[rec.client_id - 1]) & (pd.isna(borne) | (rec.date_reclamation.to_numpy() < borne))]
    rec = rec.sort_values("date_reclamation").reset_index(drop=True)
    rec.insert(0, "reclamation_id", np.arange(1, len(rec) + 1))

    clients = pd.DataFrame({"client_id": np.arange(1, n + 1), "segment": segment, "age": rng.integers(20, 72, n),
                            "revenu_mensuel": revenu, "agence_id": agence, "date_ouverture": ouverture,
                            "date_cloture": cloture, "nb_produits": produits, "banque_mobile": mobile, "solde_initial": initial})
    verite = tx.loc[tx.type_anomalie != "", ["transaction_id", "type_anomalie"]]
    tx = tx.drop(columns="type_anomalie")
    return {"pays": PAYS[["code_pays", "pays"]], "agences": agences,
            "operations": OPERATIONS[["operation_id", "operation", "sens", "taux_commission"]],
            "clients": clients, "transactions": tx, "situations": situations, "reclamations": rec,
            "anomalies_verite": verite}


def salir(tables, graine=GRAINE):
    """Injecte des défauts réalistes. Le nettoyage doit tous les traiter."""
    rng = np.random.default_rng(graine + 1)
    t = {k: v.copy() for k, v in tables.items()}
    tx, cl = t["transactions"], t["clients"]
    n = len(tx)
    tx["date_operation"] = tx.date_operation.dt.strftime("%Y-%m-%d %H:%M:%S")
    i = rng.choice(n, int(n * .01), replace=False)
    tx.loc[i, "date_operation"] = pd.to_datetime(tx.loc[i, "date_operation"]).dt.strftime("%d/%m/%Y %H:%M:%S")
    tx.loc[rng.choice(n, int(n * .008), replace=False), "canal"] = None
    i = rng.choice(n, int(n * .01), replace=False)
    tx.loc[i, "code_pays_operation"] = " " + tx.loc[i, "code_pays_operation"].str.lower()
    i = rng.choice(n, int(n * .003), replace=False)
    tx.loc[i, "montant"] = -tx.loc[i, "montant"]
    orphelines = tx.sample(60, random_state=graine).copy()
    orphelines["client_id"] = 900000 + np.arange(60)
    orphelines["transaction_id"] = n + 1 + np.arange(60)
    t["transactions"] = pd.concat([tx, tx.sample(frac=.005, random_state=graine), orphelines]).sample(frac=1, random_state=graine)
    cl.loc[rng.choice(len(cl), int(len(cl) * .03), replace=False), "revenu_mensuel"] = np.nan
    i = rng.choice(len(cl), int(len(cl) * .05), replace=False)
    cl.loc[i, "segment"] = cl.loc[i, "segment"].str.upper() + " "
    return t


def executer(n_clients=5000):
    tables = salir(generer(n_clients))
    for nom, df in tables.items():
        df.to_csv(BRUT / f"{nom}.csv", index=False)
    return {nom: len(df) for nom, df in tables.items()}
