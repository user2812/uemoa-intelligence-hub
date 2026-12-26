# Résultats des analyses SQL

Données synthétiques. Fichier généré par `run_pipeline.py`.

## 1. Indicateurs clés par pays au 31/12/2025

| pays | clients | depots_mds | credits_mds | ratio_credits_depots_pct | taux_retard_90j_pct |
|---|---|---|---|---|---|
| Côte d'Ivoire | 1154 | 3.91 | 2.87 | 73.3 | 1.5 |
| Sénégal | 844 | 3.24 | 2.1 | 64.9 | 2.0 |
| Burkina Faso | 540 | 1.87 | 1.46 | 78.4 | 10.8 |
| Mali | 499 | 1.64 | 1.74 | 106.3 | 0.5 |
| Togo | 347 | 1.41 | 0.83 | 59.0 | 14.4 |
| Bénin | 403 | 1.32 | 1.3 | 98.3 | 3.4 |
| Niger | 317 | 0.96 | 0.69 | 71.7 | 4.5 |
| Guinée-Bissau | 134 | 0.54 | 0.27 | 50.1 | 20.9 |

## 2. Commissions trimestrielles et variation sur un an

| annee | trimestre | commissions_millions | variation_un_an_pct |
|---|---|---|---|
| 2024 | 1 | 29.6 |  |
| 2024 | 2 | 30.0 |  |
| 2024 | 3 | 32.0 |  |
| 2024 | 4 | 30.4 |  |
| 2025 | 1 | 29.2 | -1.5 |
| 2025 | 2 | 30.0 | 0.0 |
| 2025 | 3 | 29.8 | -6.9 |
| 2025 | 4 | 29.5 | -3.1 |

## 3. Trois premières agences de chaque pays par commissions 2025

| pays | rang | agence | commissions_millions | part_pays_pct |
|---|---|---|---|---|
| Bénin | 1 | Agence Cotonou | 6.9 | 65.9 |
| Bénin | 2 | Agence Porto-Novo | 2.3 | 22.1 |
| Bénin | 3 | Agence Parakou | 1.3 | 12.1 |
| Burkina Faso | 1 | Agence Ouagadougou | 8.2 | 49.1 |
| Burkina Faso | 2 | Agence Bobo-Dioulasso | 5.5 | 33.2 |
| Burkina Faso | 3 | Agence Koudougou | 3.0 | 17.7 |
| Côte d'Ivoire | 1 | Agence Abidjan | 19.6 | 60.3 |
| Côte d'Ivoire | 2 | Agence Bouaké | 8.3 | 25.6 |
| Côte d'Ivoire | 3 | Agence San-Pédro | 4.6 | 14.1 |
| Guinée-Bissau | 1 | Agence Bissau | 2.0 | 48.8 |
| Guinée-Bissau | 2 | Agence Bafatá | 1.9 | 46.5 |
| Guinée-Bissau | 3 | Agence Gabú | 0.2 | 4.7 |
| Mali | 1 | Agence Bamako | 9.1 | 64.8 |
| Mali | 2 | Agence Sikasso | 3.2 | 22.9 |
| Mali | 3 | Agence Ségou | 1.7 | 12.4 |
| Niger | 1 | Agence Niamey | 5.6 | 69.2 |
| Niger | 2 | Agence Zinder | 1.5 | 18.1 |
| Niger | 3 | Agence Maradi | 1.0 | 12.7 |
| Sénégal | 1 | Agence Dakar | 11.8 | 50.7 |
| Sénégal | 2 | Agence Thiès | 7.0 | 29.9 |
| Sénégal | 3 | Agence Saint-Louis | 4.5 | 19.4 |
| Togo | 1 | Agence Lomé | 5.8 | 63.1 |
| Togo | 2 | Agence Sokodé | 2.3 | 24.7 |
| Togo | 3 | Agence Kara | 1.1 | 12.3 |

## 4. Rétention à 6 et 12 mois par trimestre d'ouverture

| cohorte | clients | retention_6_mois_pct | retention_12_mois_pct |
|---|---|---|---|
| 2024-T1 | 88 | 95.5 | 86.4 |
| 2024-T2 | 92 | 97.8 | 91.3 |
| 2024-T3 | 98 | 99.0 | 84.7 |
| 2024-T4 | 94 | 96.8 | 92.6 |

## 5. Passage en retard de plus de 90 jours, flux mensuel 2025

| date_situation | entrees | sorties | taux_retard_90j_pct |
|---|---|---|---|
| 2025-01-31 | 15 | 9 | 6.7 |
| 2025-02-28 | 9 | 10 | 5.3 |
| 2025-03-31 | 7 | 5 | 5.2 |
| 2025-04-30 | 10 | 5 | 6.5 |
| 2025-05-31 | 4 | 10 | 4.7 |
| 2025-06-30 | 4 | 6 | 4.6 |
| 2025-07-31 | 10 | 2 | 6.1 |
| 2025-08-31 | 6 | 9 | 6.9 |
| 2025-09-30 | 3 | 8 | 5.1 |
| 2025-10-31 | 5 | 6 | 4.7 |
| 2025-11-30 | 5 | 8 | 3.9 |
| 2025-12-31 | 7 | 6 | 4.5 |

## 6. Concentration des dépôts par décile de clients au 31/12/2025

| decile | depots_mds | part_cumulee_pct |
|---|---|---|
| 1 | 8.7 | 58.4 |
| 2 | 2.18 | 73.1 |
| 3 | 1.27 | 81.6 |
| 4 | 0.88 | 87.6 |
| 5 | 0.64 | 91.9 |
| 6 | 0.47 | 95.1 |
| 7 | 0.34 | 97.3 |
| 8 | 0.23 | 98.9 |
| 9 | 0.13 | 99.7 |
| 10 | 0.04 | 100.0 |
