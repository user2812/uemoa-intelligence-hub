-- Entrepôt en étoile. Script rejouable : il recrée tout le schéma.
CREATE EXTENSION IF NOT EXISTS vector;
DROP SCHEMA IF EXISTS hub CASCADE;
CREATE SCHEMA hub;
SET search_path TO hub, public;

CREATE TABLE dim_date (
    date_jour    date PRIMARY KEY,
    annee        smallint NOT NULL,
    trimestre    smallint NOT NULL,
    mois         smallint NOT NULL,
    nom_mois     text NOT NULL,
    annee_mois   text NOT NULL,
    fin_de_mois  boolean NOT NULL
);
INSERT INTO dim_date
SELECT d::date, extract(year FROM d), extract(quarter FROM d), extract(month FROM d),
       (ARRAY['Janvier','Février','Mars','Avril','Mai','Juin','Juillet','Août',
              'Septembre','Octobre','Novembre','Décembre'])[extract(month FROM d)::int],
       to_char(d, 'YYYY-MM'),
       d = date_trunc('month', d) + interval '1 month - 1 day'
FROM generate_series('2024-01-01'::date, '2025-12-31'::date, interval '1 day') AS d;

CREATE TABLE dim_agence (
    agence_id  integer PRIMARY KEY,
    agence     text NOT NULL,
    ville      text NOT NULL,
    code_pays  char(2) NOT NULL,
    pays       text NOT NULL
);
CREATE TABLE dim_operation (
    operation_id     integer PRIMARY KEY,
    operation        text NOT NULL,
    sens             smallint NOT NULL CHECK (sens IN (-1, 1)),
    taux_commission  numeric(6,4) NOT NULL
);
CREATE TABLE dim_client (
    client_id       integer PRIMARY KEY,
    segment         text NOT NULL CHECK (segment IN ('Particulier', 'Professionnel', 'PME')),
    age             smallint NOT NULL,
    tranche_age     text NOT NULL,
    revenu_mensuel  numeric(16,0) NOT NULL CHECK (revenu_mensuel > 0),
    revenu_impute   boolean NOT NULL,
    agence_id       integer NOT NULL REFERENCES dim_agence,
    date_ouverture  date NOT NULL,
    date_cloture    date,
    nb_produits     smallint NOT NULL,
    banque_mobile   boolean NOT NULL,
    solde_initial   numeric(16,0) NOT NULL,
    CHECK (date_cloture IS NULL OR date_cloture > date_ouverture)
);
-- Grain : une ligne par opération
CREATE TABLE fait_transaction (
    transaction_id       bigint PRIMARY KEY,
    client_id            integer NOT NULL REFERENCES dim_client,
    operation_id         integer NOT NULL REFERENCES dim_operation,
    date_jour            date NOT NULL REFERENCES dim_date,
    date_operation       timestamp NOT NULL,
    canal                text NOT NULL,
    code_pays_operation  char(2) NOT NULL,
    montant              numeric(16,0) NOT NULL CHECK (montant > 0),
    commission           numeric(16,0) NOT NULL CHECK (commission >= 0)
);
-- Grain : un client et une fin de mois (mesures semi-additives)
CREATE TABLE fait_situation_mensuelle (
    client_id       integer NOT NULL REFERENCES dim_client,
    date_situation  date NOT NULL REFERENCES dim_date,
    solde_depots    numeric(18,0) NOT NULL,
    encours_credit  numeric(18,0) NOT NULL CHECK (encours_credit >= 0),
    jours_retard    smallint NOT NULL CHECK (jours_retard >= 0),
    PRIMARY KEY (client_id, date_situation)
);
CREATE TABLE fait_reclamation (
    reclamation_id    integer PRIMARY KEY,
    client_id         integer NOT NULL REFERENCES dim_client,
    date_reclamation  date NOT NULL REFERENCES dim_date,
    motif             text NOT NULL
);
CREATE INDEX ON fait_transaction (client_id, date_operation);
CREATE INDEX ON fait_transaction (date_jour);
CREATE INDEX ON fait_situation_mensuelle (date_situation);
CREATE INDEX ON fait_reclamation (client_id, date_reclamation);

-- Sorties des modèles, consommées par l'application et Power BI
CREATE TABLE score_churn (
    client_id        integer PRIMARY KEY REFERENCES dim_client,
    date_reference   date NOT NULL,
    probabilite      double precision NOT NULL,
    rang             integer NOT NULL,
    cible_campagne   boolean NOT NULL,
    raison_1         text,
    raison_2         text,
    raison_3         text
);
CREATE TABLE score_anomalie (
    transaction_id  bigint PRIMARY KEY REFERENCES fait_transaction,
    score           double precision NOT NULL,
    alerte          boolean NOT NULL,
    motif           text
);
-- Base documentaire du RAG. Dimension libre : elle dépend du modèle d'embeddings.
CREATE TABLE rag_chunk (
    chunk_id   integer PRIMARY KEY,
    document   text NOT NULL,
    titre      text NOT NULL,
    section    text NOT NULL,
    contenu    text NOT NULL,
    embedding  vector NOT NULL,
    recherche  tsvector GENERATED ALWAYS AS (to_tsvector('french', section || ' ' || contenu)) STORED
);
CREATE INDEX ON rag_chunk USING gin (recherche);
