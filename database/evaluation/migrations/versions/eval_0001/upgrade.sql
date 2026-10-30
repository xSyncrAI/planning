-- Immutable 005 baseline snapshot. See database/baseline-manifest.json.
CREATE TABLE evaluation.sealed_datasets(id uuid PRIMARY KEY,version text NOT NULL UNIQUE,manifest jsonb NOT NULL,seed_digest bytea NOT NULL,frozen_at timestamptz NOT NULL);

CREATE TABLE evaluation.labels(id uuid PRIMARY KEY,dataset_id uuid NOT NULL REFERENCES evaluation.sealed_datasets(id),case_ref uuid NOT NULL,expected jsonb NOT NULL);

GRANT USAGE ON SCHEMA evaluation TO xs_evaluator;

GRANT SELECT,INSERT ON ALL TABLES IN SCHEMA evaluation TO xs_evaluator;
