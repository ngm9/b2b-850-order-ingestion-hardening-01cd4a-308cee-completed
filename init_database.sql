-- Deterministic bootstrap for the OIC-inspired B2B inbound tracking store.
DROP SCHEMA IF EXISTS b2b CASCADE;
CREATE SCHEMA b2b;

SET search_path TO b2b;

CREATE TABLE trading_partner (
    partner_id      TEXT PRIMARY KEY,
    partner_name    TEXT NOT NULL,
    isa_qualifier   TEXT NOT NULL,
    isa_id          TEXT NOT NULL,
    gs_id           TEXT NOT NULL,
    expected_version TEXT NOT NULL,
    active          BOOLEAN NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- An inbound interchange envelope (ISA/GS level).
CREATE TABLE document_envelope (
    envelope_id         BIGSERIAL PRIMARY KEY,
    partner_id          TEXT REFERENCES trading_partner(partner_id),
    interchange_control TEXT,
    group_control       TEXT,
    source_file         TEXT NOT NULL,
    received_at         TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- One integration instance per transaction set (ST/SE level) processed.
CREATE TABLE integration_instance (
    instance_id         BIGSERIAL PRIMARY KEY,
    envelope_id         BIGINT REFERENCES document_envelope(envelope_id),
    correlation_id      TEXT,
    partner_id          TEXT,
    interchange_control TEXT,
    group_control       TEXT,
    transaction_control TEXT,
    po_number           TEXT,
    state               TEXT NOT NULL DEFAULT 'RECEIVED',
    attempts            INT NOT NULL DEFAULT 0,
    last_error          TEXT,
    erp_order_id        TEXT,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT chk_state CHECK (state IN ('RECEIVED','PROCESSING','COMPLETED','DUPLICATE','REJECTED','FAILED'))
);

-- Record of each attempt to submit a canonical order to the ERP target.
CREATE TABLE erp_submission_attempt (
    attempt_id      BIGSERIAL PRIMARY KEY,
    instance_id     BIGINT REFERENCES integration_instance(instance_id),
    attempt_no      INT NOT NULL,
    http_status     INT,
    outcome         TEXT NOT NULL,
    erp_order_id    TEXT,
    detail          TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Functional acknowledgment emitted per transaction set.
CREATE TABLE acknowledgment (
    ack_id              BIGSERIAL PRIMARY KEY,
    instance_id         BIGINT REFERENCES integration_instance(instance_id),
    partner_id          TEXT,
    interchange_control TEXT,
    transaction_control TEXT,
    status              TEXT NOT NULL,
    body                TEXT NOT NULL,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Dead-letter entries for failed or rejected work.
CREATE TABLE dead_letter (
    dead_letter_id  BIGSERIAL PRIMARY KEY,
    instance_id     BIGINT REFERENCES integration_instance(instance_id),
    partner_id      TEXT,
    po_number       TEXT,
    category        TEXT NOT NULL,
    detail          TEXT,
    payload         TEXT NOT NULL,
    resubmitted_at  TIMESTAMPTZ,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Resubmission attempts tied to dead-letter entries.
CREATE TABLE resubmission_attempt (
    resubmission_id BIGSERIAL PRIMARY KEY,
    dead_letter_id  BIGINT REFERENCES dead_letter(dead_letter_id),
    instance_id     BIGINT REFERENCES integration_instance(instance_id),
    outcome         TEXT NOT NULL,
    detail          TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Adapter interaction log (file-drop + ERP calls) for operational visibility.
CREATE TABLE adapter_log (
    log_id      BIGSERIAL PRIMARY KEY,
    adapter     TEXT NOT NULL,
    operation   TEXT NOT NULL,
    reference   TEXT,
    detail      TEXT,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Support-facing view of instance state with business identifiers.
CREATE VIEW v_instance_support AS
SELECT i.instance_id,
       i.correlation_id,
       i.partner_id,
       i.interchange_control,
       i.transaction_control,
       i.po_number,
       i.state,
       i.attempts,
       i.erp_order_id,
       i.last_error,
       i.updated_at
FROM integration_instance i;

CREATE VIEW v_open_dead_letter AS
SELECT d.dead_letter_id,
       d.instance_id,
       d.partner_id,
       d.po_number,
       d.category,
       d.detail,
       d.created_at
FROM dead_letter d
WHERE d.resubmitted_at IS NULL;

INSERT INTO trading_partner (partner_id, partner_name, isa_qualifier, isa_id, gs_id, expected_version, active) VALUES
  ('ACME-HOSP',  'Acme Hospital Group',      'ZZ', 'ACMEHOSP',  'ACMEHOSP',  '004010', TRUE),
  ('NORTHWIND',  'Northwind Health Systems', 'ZZ', 'NORTHWIND',  'NORTHWIND', '004010', TRUE),
  ('MERIDIAN',   'Meridian Care Partners',   'ZZ', 'MERIDIAN',   'MERIDIAN',  '004010', FALSE);
