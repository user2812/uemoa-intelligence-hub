# UEMOA Intelligence Hub

Plateforme d'analyse décisionnelle et assistant documentaire pour une institution financière **fictive** de la zone UEMOA : data engineering, BI, machine learning et RAG dans un seul pipeline reproductible.

**Fatoumata Gassama** - En fin de cycle de Master 2 Intelligence Artificielle, Dakar Institute of Technology

> Projet personnel, sans lien avec l'UEMOA, la BCEAO ou une banque. Toutes les données et tous les documents sont inventés.

![Page Pilotage](reports/captures/1_pilotage.png)

## Problème et réponse

Une institution financière a besoin d'indicateurs fiables et d'un accès rapide à ses procédures internes. Le projet répond à quatre questions :

| Question métier | Réponse du projet |
|---|---|
| Où en sont les dépôts, les crédits et le risque ? | Entrepôt en étoile, application web, rapport Power BI |
| Quels clients risquent de partir ? | Score à 3 mois avec les raisons, liste des 10 % à contacter |
| Quelles opérations faut-il vérifier ? | Détection non supervisée, avec un motif lisible par alerte |
| Que dit la procédure ? | Assistant qui cite ses sources ou refuse de répondre |

## Architecture

```mermaid
flowchart LR
    A[Données synthétiques] --> B[Nettoyage Pandas]
    B --> C[(PostgreSQL<br/>schéma en étoile)]
    C --> D[Contrôles qualité SQL]
    C --> E[Power BI]
    C --> F[Churn et anomalies]
    F --> C
    G[Documents fictifs] --> H[Chunks et embeddings]
    H --> I[(pgvector)]
    I --> J[Recherche hybride]
    J --> K[Réponse avec citations]
    C --> L[Application Streamlit]
    K --> L
```

## Résultats

Chiffres produits par `run_pipeline.py`, détaillés dans `reports/`.

**Données.** 5 000 clients, 385 140 opérations sur 24 mois, 8 pays. 1 926 doublons supprimés, 60 lignes rejetées, 7 contrôles SQL sans écart, dont la réconciliation de chaque solde mensuel avec les opérations.

**Churn**, testé sur septembre 2025, période jamais vue à l'entraînement (4 316 clients, 107 départs) :

| Modèle | ROC AUC | PR AUC | Départs captés en ciblant 10 % |
|---|---|---|---|
| Référence (taux moyen) | 0,50 | 0,025 | 7 % |
| **Régression logistique** (retenue sur juin 2025) | **0,73** | **0,11** | **34 %** |
| Gradient boosting | 0,71 | 0,12 | 33 % |

Intervalles à 95 % du modèle retenu : ROC AUC 0,68 à 0,77, départs captés 24 à 43 %. Les deux modèles se valent ; le choix a été fait sur la période de validation, pas sur le test.

**Opérations atypiques**, juillet à décembre 2025 (60 391 opérations, 280 anomalies injectées) :

| Méthode | Alertes | Précision | Anomalies retrouvées |
|---|---|---|---|
| Règle sur le montant seul | 157 | 31 % | 18 % |
| **Isolation Forest** | 264 | **68 %** | **64 %** |

Les deux seuils sont calés sur 0,5 % d'alertes dans le passé.

**Assistant documentaire**, 38 questions de test, dont 8 sans réponse dans le corpus :

| Mesure | Résultat |
|---|---|
| Bon passage en première position (plein texte / vecteur / hybride) | 90 % / 83 % / 83 % |
| Réponse correcte et bien citée | 26 sur 30 |
| Refus corrects hors corpus | 5 sur 8 |

## Rapport Power BI

Quatre pages, 15 mesures DAX, filtres année, pays et segment communs à toutes les pages. Fichier : `powerbi/uemoa_hub_synthese.pbix`. Onze mesures ont été comparées à des valeurs calculées en SQL.

| Synthèse | Risque de crédit |
|---|---|
| ![Synthèse](reports/captures/6_powerbi_synthese.png) | ![Risque de crédit](reports/captures/7_powerbi_risque.png) |
| **Activité** | **Clients** |
| ![Activité](reports/captures/8_powerbi_activite.png) | ![Clients](reports/captures/9_powerbi_clients.png) |

## Installation

Il faut Python 3.12 ou plus récent, et Docker Desktop. Testé sous Linux (Python 3.13) et Windows (Python 3.14).

```bash
docker compose up -d
python -m venv .venv            # si plusieurs versions sous Windows : py -3.14 -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS, Linux
pip install -r requirements.txt
python run_pipeline.py
streamlit run app.py
```

Sans Docker : PostgreSQL 16 avec l'extension `pgvector`, puis l'adresse de la base dans `.env` (modèle : `.env.example`).

Tests : `python -m pytest`

**Facultatif.** Un LLM se branche dans `.env` avec toute API compatible OpenAI, y compris Ollama en local. Pour des embeddings neuronaux : `pip install sentence-transformers`, `EMBEDDINGS=sentence-transformers` dans `.env`, puis relancer le pipeline.

## Contenu

```
run_pipeline.py     exécute les 9 étapes
app.py              application Streamlit, 5 pages
hub/                generation, nettoyage, base, churn, anomalies, rag
sql/                schéma, contrôles qualité, analyses, variables du churn
documents/          8 procédures fictives
evaluation/         50 questions pour régler et tester le RAG
powerbi/            rapport .pbix, mesures DAX, thème, guide, valeurs de contrôle
reports/            résultats et captures
tests/              11 tests
```

## Choix techniques

- **Validation temporelle.** Entraînement jusqu'à mars 2025, choix du modèle sur juin, test sur septembre. Un mélange aléatoire surestimerait la performance. Un test vérifie que supprimer les données futures ne change aucune variable.
- **Métriques de ciblage.** Avec 2,5 % de départs, l'exactitude ne veut rien dire. On mesure ce que capte une campagne limitée à 10 % des clients.
- **pgvector plutôt qu'une base vectorielle séparée.** Une seule base à exploiter, et la recherche plein texte française est disponible au même endroit.
- **Citations vérifiées par le code.** Une réponse de LLM sans citation valide est écartée au profit de l'extrait du document.
- **Mesures semi-additives.** Les soldes se lisent à la dernière date, ils ne s'additionnent pas d'un mois à l'autre.

## Limites

- Les données sont simulées : les scores montrent que la méthode fonctionne, pas ce qu'elle donnerait dans une vraie banque. La simulation reste simplifiée, par exemple la croissance des dépôts (+22 % en 2025) est élevée.
- Les anomalies ont été injectées par le même projet qui les détecte. Dans une rafale, les premières opérations ne sont pas détectables en temps réel : 35 % des opérations sont signalées, mais 79 % des rafales reçoivent au moins une alerte.
- Les embeddings par défaut (TF-IDF et SVD) comparent surtout les mots. « Fermer » n'est pas rapproché de « clôture » et la recherche hybride ne fait pas mieux que le plein texte. Un modèle neuronal est l'amélioration prioritaire.
- Le refus de répondre est imparfait : 3 questions hors corpus sur 8 reçoivent un passage hors sujet. Les questions et les documents ont le même auteur et l'échantillon est petit.
- Le mode LLM est testé avec un serveur simulé. Sa qualité de réponse n'a pas été mesurée.
- Mot de passe de démonstration et absence d'authentification : ne pas exposer l'application telle quelle.
