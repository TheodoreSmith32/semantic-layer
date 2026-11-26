-- Role read-only untuk semantic layer.
-- Jalankan sebagai superuser, di database yang sama dengan seed_gold.sql:
--   psql -U postgres -d <nama_db> -f sql/seed_gold.sql
--   psql -U postgres -d <nama_db> -f sql/create_user.sql
-- GANTI password di bawah sebelum dijalankan.

DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'semantic_ro') THEN
        CREATE ROLE semantic_ro LOGIN PASSWORD 'semantic123';
    END IF;
END
$$;

-- CONNECT pada database yang sedang dipakai
DO $$
BEGIN
    EXECUTE format('GRANT CONNECT ON DATABASE %I TO semantic_ro', current_database());
END
$$;

-- Hanya schema gold, hanya SELECT, per tabel (bukan ALL TABLES)
GRANT USAGE ON SCHEMA gold TO semantic_ro;
GRANT SELECT ON gold.customers, gold.transactions TO semantic_ro;

-- Batasi query liar & paksa read-only
ALTER ROLE semantic_ro SET statement_timeout = '30s';
ALTER ROLE semantic_ro SET default_transaction_read_only = on;
ALTER ROLE semantic_ro SET search_path = gold;
