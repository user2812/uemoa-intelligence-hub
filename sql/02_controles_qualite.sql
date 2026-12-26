-- Chaque contrôle renvoie le nombre d'anomalies : 0 attendu partout.
-- name: Transactions avant ouverture ou après clôture du compte
SELECT count(*) FROM hub.fait_transaction t JOIN hub.dim_client c USING (client_id)
WHERE t.date_jour < c.date_ouverture OR t.date_jour > c.date_cloture;
-- name: Codes pays d'opération inconnus
SELECT count(*) FROM hub.fait_transaction t
WHERE NOT EXISTS (SELECT 1 FROM hub.dim_agence a WHERE a.code_pays = t.code_pays_operation);
-- name: Commissions différentes du barème
SELECT count(*) FROM hub.fait_transaction t JOIN hub.dim_operation o USING (operation_id)
WHERE abs(t.commission - t.montant * o.taux_commission) > 1;
-- name: Soldes mensuels non réconciliés avec les flux
WITH flux AS (
    SELECT client_id, date_trunc('month', date_jour) AS mois, sum(montant * sens) AS net
    FROM hub.fait_transaction JOIN hub.dim_operation USING (operation_id) GROUP BY 1, 2
), attendu AS (
    SELECT s.client_id, s.solde_depots,
           c.solde_initial + sum(coalesce(f.net, 0)) OVER (PARTITION BY s.client_id ORDER BY s.date_situation) AS solde_calcule
    FROM hub.fait_situation_mensuelle s JOIN hub.dim_client c USING (client_id)
    LEFT JOIN flux f ON f.client_id = s.client_id AND f.mois = date_trunc('month', s.date_situation)
)
SELECT count(*) FROM attendu WHERE abs(solde_depots - solde_calcule) > 1;
-- name: Mois manquants dans l'historique d'un client
SELECT count(*) FROM (
    SELECT date_situation, lag(date_situation) OVER (PARTITION BY client_id ORDER BY date_situation) AS precedente
    FROM hub.fait_situation_mensuelle) x
WHERE precedente IS NOT NULL AND date_trunc('month', date_situation) <> date_trunc('month', precedente) + interval '1 month';
-- name: Situations hors fin de mois
SELECT count(*) FROM hub.fait_situation_mensuelle s JOIN hub.dim_date d ON d.date_jour = s.date_situation WHERE NOT d.fin_de_mois;
-- name: Retard de paiement sans crédit
SELECT count(*) FROM hub.fait_situation_mensuelle WHERE jours_retard > 0 AND encours_credit = 0;
