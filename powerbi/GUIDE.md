# Rapport Power BI

`uemoa_hub_synthese.pbix` s'ouvre dans Power BI Desktop (Windows, version récente). Les données sont importées dans le fichier : aucune base n'est nécessaire pour le consulter.

## Pages

| Page | Contenu |
|---|---|
| Synthèse | Dépôts, crédits, retard, clients actifs, commissions, évolution sur 24 mois, dépôts par pays |
| Risque de crédit | Évolution du taux de retard, tableau pays x segment, classement des agences |
| Activité | Commissions par mois et année précédente, par type d'opération, opérations par canal |
| Clients | Clients perdus par mois, liste des clients à contacter avec les raisons |

Lecture :
- Une case vide dans le tableau pays x segment signifie qu'aucun crédit n'est en retard de plus de 90 jours.
- En 2024, l'évolution des commissions est vide : il n'y a pas de données 2023.
- La liste des clients à contacter est calculée au 31/12/2025, quel que soit le filtre année.
- Les courbes de la Synthèse et du risque montrent toujours les 24 mois.

## Actualiser les données

Démarrer la base (`docker compose up -d`), lancer `run_pipeline.py`, puis cliquer sur Actualiser. Connexion PostgreSQL : serveur `127.0.0.1`, base `uemoa_hub`, identifiants de démonstration `hub` / `hub`.

## Modèle

Les tables portent le même nom que dans PostgreSQL, sans le préfixe `hub`. `score_anomalie` est filtrée sur `alerte = true`.

| De (1) | Vers (*) | Colonne |
|---|---|---|
| `dim_agence` | `dim_client` | `agence_id` |
| `dim_client` | `fait_transaction` | `client_id` |
| `dim_client` | `fait_situation_mensuelle` | `client_id` |
| `dim_client` | `fait_reclamation` | `client_id` |
| `dim_operation` | `fait_transaction` | `operation_id` |
| `dim_date` | `fait_transaction` | `date_jour` |
| `dim_date` | `fait_situation_mensuelle` | `date_jour` vers `date_situation` |
| `dim_date` | `fait_reclamation` | `date_jour` vers `date_reclamation` |

Deux relations un à un complètent le modèle : `dim_client` et `score_churn`, `fait_transaction` et `score_anomalie`. `dim_date` est la table de dates, et `nom_mois` est trié par `mois`.

## Vérifier les mesures

Coller `mesures.dax` dans la vue de requête DAX et exécuter. La ligne obtenue doit être égale à `valeurs_de_controle_2025.csv`, calculé en SQL.
