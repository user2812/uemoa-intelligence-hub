-- Variables du modèle de churn à une date de référence T.
-- Seules les informations connues à T sont utilisées ; la date de clôture ne sert qu'à la cible.
WITH p AS (SELECT %(t)s::date AS t),
tx AS (
    SELECT f.client_id,
           count(*) FILTER (WHERE f.date_jour > p.t - 60)                             AS nb_ops_60j,
           count(*) FILTER (WHERE f.date_jour <= p.t - 60 AND f.date_jour > p.t - 240) AS nb_ops_avant,
           p.t - max(f.date_jour)                                                     AS jours_depuis_derniere_op,
           avg((f.canal = 'Mobile')::int)                                             AS part_mobile
    FROM hub.fait_transaction f, p
    WHERE f.date_jour <= p.t AND f.date_jour > p.t - 240
    GROUP BY f.client_id, p.t
), rec AS (
    SELECT r.client_id, count(*) AS nb_reclamations_12m
    FROM hub.fait_reclamation r, p WHERE r.date_reclamation <= p.t AND r.date_reclamation > p.t - 365
    GROUP BY r.client_id
), sit AS (
    SELECT s.client_id, s.solde_depots, s.encours_credit, s.jours_retard, a.solde_depots AS solde_3m
    FROM hub.fait_situation_mensuelle s JOIN p ON s.date_situation = p.t
    LEFT JOIN hub.fait_situation_mensuelle a
           ON a.client_id = s.client_id AND a.date_situation = (date_trunc('month', p.t) - interval '2 months' - interval '1 day')::date
)
SELECT c.client_id,
       (p.t - c.date_ouverture) / 365.25                    AS anciennete_annees,
       c.age, c.nb_produits, c.banque_mobile::int           AS banque_mobile,
       (c.segment = 'Professionnel')::int                   AS segment_professionnel,
       (c.segment = 'PME')::int                             AS segment_pme,
       ln(c.revenu_mensuel)                                 AS log_revenu,
       coalesce(tx.nb_ops_60j, 0)                           AS nb_ops_60j,
       -- rythme récent rapporté au rythme passé (lissé) : moins de 1 = ralentissement
       (coalesce(tx.nb_ops_60j, 0) + 1.0) / (coalesce(tx.nb_ops_avant, 0) / 3.0 + 1.0) AS tendance_activite,
       coalesce(tx.jours_depuis_derniere_op, 240)           AS jours_depuis_derniere_op,
       coalesce(tx.part_mobile, 0)                          AS part_mobile,
       coalesce(rec.nb_reclamations_12m, 0)                 AS nb_reclamations_12m,
       sit.solde_depots / c.revenu_mensuel                  AS solde_en_mois_de_revenu,
       (sit.solde_depots - coalesce(sit.solde_3m, sit.solde_depots)) / c.revenu_mensuel AS variation_solde_3m,
       (sit.encours_credit > 0)::int                        AS a_un_credit,
       sit.jours_retard,
       (c.date_cloture IS NOT NULL AND c.date_cloture <= p.t + 92)::int AS cible
FROM p CROSS JOIN hub.dim_client c
JOIN sit USING (client_id) LEFT JOIN tx USING (client_id) LEFT JOIN rec USING (client_id)
WHERE c.date_ouverture <= p.t - 120 AND (c.date_cloture IS NULL OR c.date_cloture > p.t)
ORDER BY c.client_id
