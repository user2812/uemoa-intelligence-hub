-- Requêtes d'analyse (CTE, fenêtres, agrégats filtrés).
-- name: 1. Indicateurs clés par pays au 31/12/2025
SELECT a.pays, count(*) AS clients,
       round(sum(s.solde_depots) / 1e9, 2) AS depots_mds,
       round(sum(s.encours_credit) / 1e9, 2) AS credits_mds,
       round(100 * sum(s.encours_credit) / sum(s.solde_depots), 1) AS ratio_credits_depots_pct,
       round(100 * coalesce(sum(s.encours_credit) FILTER (WHERE s.jours_retard > 90), 0) / nullif(sum(s.encours_credit), 0), 1) AS taux_retard_90j_pct
FROM hub.fait_situation_mensuelle s
JOIN hub.dim_client c USING (client_id) JOIN hub.dim_agence a USING (agence_id)
WHERE s.date_situation = DATE '2025-12-31'
GROUP BY a.pays ORDER BY depots_mds DESC;

-- name: 2. Commissions trimestrielles et variation sur un an
WITH t AS (
    SELECT d.annee, d.trimestre, sum(f.commission) AS commissions
    FROM hub.fait_transaction f JOIN hub.dim_date d USING (date_jour) GROUP BY 1, 2
)
SELECT annee, trimestre, round(commissions / 1e6, 1) AS commissions_millions,
       round(100 * (commissions / lag(commissions, 4) OVER (ORDER BY annee, trimestre) - 1), 1) AS variation_un_an_pct
FROM t ORDER BY annee, trimestre;

-- name: 3. Trois premières agences de chaque pays par commissions 2025
WITH r AS (
    SELECT a.pays, a.agence, sum(f.commission) AS commissions,
           rank() OVER (PARTITION BY a.pays ORDER BY sum(f.commission) DESC) AS rang,
           sum(f.commission) / sum(sum(f.commission)) OVER (PARTITION BY a.pays) AS part
    FROM hub.fait_transaction f JOIN hub.dim_client c USING (client_id)
    JOIN hub.dim_agence a USING (agence_id) JOIN hub.dim_date d USING (date_jour)
    WHERE d.annee = 2025 GROUP BY a.pays, a.agence
)
SELECT pays, rang, agence, round(commissions / 1e6, 1) AS commissions_millions, round(100 * part, 1) AS part_pays_pct
FROM r WHERE rang <= 3 ORDER BY pays, rang;

-- name: 4. Rétention à 6 et 12 mois par trimestre d'ouverture
SELECT to_char(date_trunc('quarter', date_ouverture), 'YYYY-"T"Q') AS cohorte, count(*) AS clients,
       round(100.0 * count(*) FILTER (WHERE date_cloture IS NULL OR date_cloture > date_ouverture + interval '6 months') / count(*), 1) AS retention_6_mois_pct,
       round(100.0 * count(*) FILTER (WHERE date_cloture IS NULL OR date_cloture > date_ouverture + interval '12 months') / count(*), 1) AS retention_12_mois_pct
FROM hub.dim_client
WHERE date_ouverture >= DATE '2024-01-01' AND date_ouverture < DATE '2025-01-01'
GROUP BY 1 ORDER BY 1;

-- name: 5. Passage en retard de plus de 90 jours, flux mensuel 2025
WITH h AS (
    SELECT date_situation, encours_credit, jours_retard,
           lag(jours_retard) OVER (PARTITION BY client_id ORDER BY date_situation) AS retard_precedent
    FROM hub.fait_situation_mensuelle
)
SELECT date_situation, count(*) FILTER (WHERE jours_retard > 90 AND retard_precedent <= 90) AS entrees,
       count(*) FILTER (WHERE jours_retard <= 90 AND retard_precedent > 90) AS sorties,
       round(100 * coalesce(sum(encours_credit) FILTER (WHERE jours_retard > 90), 0) / sum(encours_credit), 1) AS taux_retard_90j_pct
FROM h WHERE date_situation >= DATE '2025-01-01' GROUP BY 1 ORDER BY 1;

-- name: 6. Concentration des dépôts par décile de clients au 31/12/2025
WITH d AS (
    SELECT solde_depots, ntile(10) OVER (ORDER BY solde_depots DESC) AS decile
    FROM hub.fait_situation_mensuelle WHERE date_situation = DATE '2025-12-31'
)
SELECT decile, round(sum(solde_depots) / 1e9, 2) AS depots_mds,
       round(100 * sum(sum(solde_depots)) OVER (ORDER BY decile) / sum(sum(solde_depots)) OVER (), 1) AS part_cumulee_pct
FROM d GROUP BY decile ORDER BY decile;
