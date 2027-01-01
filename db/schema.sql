-- KAN-2 v1.1. Apply once in a transaction after db/init.sql.
CREATE TABLE experts (
    expert_id text PRIMARY KEY CHECK (btrim(expert_id) <> ''),
    is_virtual boolean NOT NULL,
    type text NOT NULL CHECK (type IN ('개인','기업')),
    field text NOT NULL,
    process text NOT NULL,
    region text NOT NULL,
    travel_regions text[],
    affiliation text NOT NULL,
    career_years integer NOT NULL CHECK (career_years >= 0),
    last_active_year smallint NOT NULL,
    availability text NOT NULL CHECK (availability IN ('즉시','2주 이내','1개월 이후'))
);

CREATE TABLE cases (
    case_id text PRIMARY KEY CHECK (btrim(case_id) <> ''),
    expert_id text NOT NULL REFERENCES experts,
    process text NOT NULL,
    problem_type text NOT NULL,
    materials text[],
    symptom text NOT NULL CHECK (btrim(symptom) <> ''),
    cause text NOT NULL,
    action text NOT NULL CHECK (btrim(action) <> ''),
    result text NOT NULL,
    year smallint NOT NULL,
    verification text NOT NULL DEFAULT '본인 작성' CHECK (verification IN ('확인됨','본인 작성')),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (expert_id, case_id)
);

CREATE TABLE embedding_models (
    model_key text PRIMARY KEY CHECK (btrim(model_key) <> ''),
    dimensions integer NOT NULL CHECK (dimensions > 0),
    UNIQUE (model_key, dimensions)
);

CREATE TABLE embedding_jobs (
    job_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    case_id text NOT NULL REFERENCES cases ON DELETE CASCADE,
    model_key text NOT NULL REFERENCES embedding_models,
    status text NOT NULL DEFAULT 'queued' CHECK (status IN ('queued','running','done','failed')),
    attempts integer NOT NULL DEFAULT 0 CHECK (attempts >= 0),
    locked_at timestamptz,
    last_error text,
    UNIQUE (case_id, model_key),
    CHECK ((status = 'running') = (locked_at IS NOT NULL))
);
CREATE INDEX jobs_waiting ON embedding_jobs(job_id) WHERE status = 'queued';

CREATE TABLE case_embeddings (
    case_id text NOT NULL REFERENCES cases ON DELETE CASCADE,
    model_key text NOT NULL,
    embedding vector NOT NULL CHECK (vector_norm(embedding) > 0),
    dimensions integer GENERATED ALWAYS AS (vector_dims(embedding)) STORED,
    PRIMARY KEY (case_id, model_key),
    FOREIGN KEY (model_key, dimensions) REFERENCES embedding_models(model_key, dimensions)
);

CREATE TABLE requests (
    request_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    masked_text text NOT NULL CHECK (btrim(masked_text) <> ''),
    question text,
    masked_answer text,
    decision text NOT NULL CHECK (decision IN ('ask','search','out_of_scope')),
    analysis jsonb NOT NULL CHECK (jsonb_typeof(analysis) = 'object'),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    notified_at timestamptz,
    status text NOT NULL,
    CHECK ((decision = 'ask' AND status = 'waiting_answer')
        OR (decision = 'search' AND status IN ('processing','waiting_selection','selected','no_match','notified'))
        OR (decision = 'out_of_scope' AND status IN ('out_of_scope','notified'))),
    CHECK ((status = 'notified') = (notified_at IS NOT NULL)),
    CHECK (question IS NULL OR btrim(question) <> ''),
    CHECK (masked_answer IS NULL OR (question IS NOT NULL AND btrim(masked_answer) <> '')),
    CHECK ((decision = 'ask') = (question IS NOT NULL AND masked_answer IS NULL))
);

CREATE TABLE match_runs (
    run_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    request_id bigint NOT NULL REFERENCES requests ON DELETE CASCADE,
    method text NOT NULL,
    model_key text REFERENCES embedding_models,
    ranker text NOT NULL,
    candidate_count integer CHECK (candidate_count >= 0),
    outcome text NOT NULL CHECK (outcome IN ('matched','no_candidates','no_match','failed')),
    CHECK (outcome = 'failed' OR (candidate_count IS NOT NULL AND
        ((outcome = 'no_candidates' AND candidate_count = 0)
         OR (outcome IN ('matched','no_match') AND candidate_count > 0)))),
    latency_ms integer CHECK (latency_ms >= 0),
    cost_krw numeric(12,4) CHECK (cost_krw >= 0),
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (request_id, run_id)
);

CREATE TABLE recommendations (
    run_id bigint NOT NULL REFERENCES match_runs ON DELETE CASCADE,
    expert_id text NOT NULL REFERENCES experts,
    rank_no smallint NOT NULL CHECK (rank_no BETWEEN 1 AND 10),
    score double precision NOT NULL,
    reason text,
    PRIMARY KEY (run_id, expert_id),
    UNIQUE (run_id, rank_no),
    CHECK (reason IS NULL OR (rank_no <= 3 AND btrim(reason) <> ''))
);

CREATE TABLE recommendation_cases (
    run_id bigint NOT NULL,
    expert_id text NOT NULL,
    case_id text NOT NULL,
    PRIMARY KEY (run_id, expert_id, case_id),
    FOREIGN KEY (run_id, expert_id) REFERENCES recommendations ON DELETE CASCADE,
    FOREIGN KEY (expert_id, case_id) REFERENCES cases(expert_id, case_id)
);

CREATE TABLE selections (
    request_id bigint PRIMARY KEY,
    run_id bigint NOT NULL,
    expert_id text NOT NULL,
    selected_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (request_id, run_id) REFERENCES match_runs(request_id, run_id) ON DELETE CASCADE,
    FOREIGN KEY (run_id, expert_id) REFERENCES recommendations ON DELETE CASCADE
);

CREATE FUNCTION touch_updated_at() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    NEW.updated_at := clock_timestamp();
    RETURN NEW;
END;
$$;

CREATE TRIGGER touch_case BEFORE UPDATE ON cases
FOR EACH ROW EXECUTE FUNCTION touch_updated_at();
CREATE TRIGGER touch_request BEFORE UPDATE ON requests
FOR EACH ROW EXECUTE FUNCTION touch_updated_at();

-- Requeue both pending models and models with a stored vector but no job.
CREATE FUNCTION invalidate_case_vectors() RETURNS trigger LANGUAGE plpgsql
SET search_path FROM CURRENT AS $$
BEGIN
    WITH removed AS (
        DELETE FROM case_embeddings WHERE case_id = NEW.case_id RETURNING model_key
    )
    INSERT INTO embedding_jobs (case_id, model_key)
    SELECT NEW.case_id, model_key FROM (
        SELECT model_key FROM removed
        UNION
        SELECT model_key FROM embedding_jobs WHERE case_id = NEW.case_id
    ) targets
    ON CONFLICT (case_id, model_key) DO UPDATE
        SET status = 'queued', locked_at = NULL, last_error = NULL;
    RETURN NEW;
END;
$$;

CREATE TRIGGER refresh_case_vectors AFTER UPDATE ON cases
FOR EACH ROW WHEN (
    (OLD.process, OLD.problem_type, OLD.materials, OLD.symptom, OLD.cause, OLD.action, OLD.result, OLD.year)
    IS DISTINCT FROM
    (NEW.process, NEW.problem_type, NEW.materials, NEW.symptom, NEW.cause, NEW.action, NEW.result, NEW.year)
) EXECUTE FUNCTION invalidate_case_vectors();
