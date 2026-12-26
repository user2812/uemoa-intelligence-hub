"""Tests sans base de données."""
import numpy as np
import pandas as pd

from hub import generation, nettoyage, rag
from hub.churn import mesurer


def test_generation_reproductible():
    a, b = generation.generer(200), generation.generer(200)
    assert all(a[k].equals(b[k]) for k in a)
    assert (a["situations"].solde_depots >= 0).all()


def test_nettoyage_retrouve_les_donnees_d_origine():
    vrai = generation.generer(200)
    sale = generation.salir(vrai)
    tx, rejets, journal = nettoyage.nettoyer_transactions(sale["transactions"], vrai["clients"].client_id)
    assert len(tx) == len(vrai["transactions"]) and len(rejets) == 60
    assert journal["doublons_supprimes"] > 0
    assert (tx.montant.to_numpy() == vrai["transactions"].montant.to_numpy()).all()
    assert (tx.date_operation.to_numpy() == vrai["transactions"].date_operation.to_numpy()).all()
    assert (tx.code_pays_operation.to_numpy() == vrai["transactions"].code_pays_operation.to_numpy()).all()
    clients, _ = nettoyage.nettoyer_clients(sale["clients"])
    assert (clients.segment == vrai["clients"].segment).all() and clients.revenu_mensuel.notna().all()


def test_metriques_de_ciblage():
    y = np.r_[np.ones(10), np.zeros(90)]
    assert mesurer(y, y)["rappel_top10"] == 1 and mesurer(y, y)["lift_top10"] == 10


def test_decoupage_conserve_tout_le_texte():
    corps = " ".join(f"Phrase numéro {i} du document." for i in range(80))
    chunks = rag.decouper(f"# Titre\n\n## 1. Section\n\n{corps}\n", taille=300)
    assert len(chunks) > 1 and all(len(c[2]) <= 300 for c in chunks)
    assert all(f"numéro {i} " in " ".join(c[2] for c in chunks) for i in range(80))


def test_couverture():
    poids = rag.poids_termes(["crédit habitat durée", "carte premium prix"])
    assert rag.couverture("prix de la carte premium", "carte premium prix", poids) == 1
    assert rag.couverture("cours du bitcoin", "carte premium prix", poids) == 0
