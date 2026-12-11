-- Masking enforced INSIDE the database (the hard guarantee), for the synthetic Riverbend clinic.
-- Also the template to give a client's DBA: Hephaestus's login sees only views that already hold masked values,
-- so no query trick (row_to_json, whole-row references, escaped names, LIKE guessing) can reach the raw values.
--
-- Run as the database owner AFTER loading tests/clinic_db.sql:
--   psql -U clinic_owner -d clinic -v ON_ERROR_STOP=1 -f tests/clinic_masked_views.sql
-- Then, as an admin:  ALTER ROLE clinic_reader SET default_transaction_read_only = on;
-- Formats match Hephaestus's own masking (initials, ••••last4, [hidden]); dob becomes 1 January of the birth year,
-- so ages stay usable (within one year) without the exact date of birth.

BEGIN;
CREATE SCHEMA IF NOT EXISTS raw;
REVOKE ALL ON SCHEMA raw FROM PUBLIC;

DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['providers','pt_demographics','sched_appt','visits','lab_ord','lab_res','prob_list',
                           'med_list','referrals','practice_settings'] LOOP
    IF to_regclass('public.' || t) IS NOT NULL
       AND (SELECT relkind FROM pg_class WHERE oid = ('public.' || t)::regclass) = 'r' THEN
      EXECUTE format('ALTER TABLE public.%I SET SCHEMA raw', t);
    END IF;
  END LOOP;
END $$;

-- the one table with personal identifiers: masked here, in the database
CREATE OR REPLACE VIEW public.pt_demographics AS
SELECT pt_id,
       mrn,
       CASE WHEN first_nm IS NULL THEN NULL ELSE upper(left(first_nm, 1)) || '.' END            AS first_nm,
       CASE WHEN last_nm  IS NULL THEN NULL ELSE upper(left(last_nm, 1))  || '.' END            AS last_nm,
       date_trunc('year', dob)::date                                                             AS dob,
       sex,
       CASE WHEN phone IS NULL THEN NULL ELSE '••••' || right(regexp_replace(phone, '\D', '', 'g'), 4) END AS phone,
       CASE WHEN email IS NULL THEN NULL ELSE '[hidden]' END                                     AS email,
       pcp_id
FROM raw.pt_demographics;

-- the other tables hold no direct identifiers: plain pass-through views
CREATE OR REPLACE VIEW public.providers         AS SELECT * FROM raw.providers;
CREATE OR REPLACE VIEW public.sched_appt        AS SELECT * FROM raw.sched_appt;
CREATE OR REPLACE VIEW public.visits            AS SELECT * FROM raw.visits;
CREATE OR REPLACE VIEW public.lab_ord           AS SELECT * FROM raw.lab_ord;
CREATE OR REPLACE VIEW public.lab_res           AS SELECT * FROM raw.lab_res;
CREATE OR REPLACE VIEW public.prob_list         AS SELECT * FROM raw.prob_list;
CREATE OR REPLACE VIEW public.med_list          AS SELECT * FROM raw.med_list;
CREATE OR REPLACE VIEW public.referrals         AS SELECT * FROM raw.referrals;
CREATE OR REPLACE VIEW public.practice_settings AS SELECT * FROM raw.practice_settings;

-- Hephaestus's login: the views only. No access to schema raw at all.
GRANT USAGE ON SCHEMA public TO clinic_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO clinic_reader;
REVOKE ALL ON ALL TABLES IN SCHEMA raw FROM clinic_reader;
COMMIT;
