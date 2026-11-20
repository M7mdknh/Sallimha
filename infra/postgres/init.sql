-- Local development databases. Staging and production use separate owner, app and read-only roles
-- (infra/postgres/roles.sql, ADR-0003); locally the single development role is used.
CREATE DATABASE sallimha_e2e OWNER sallimha;
