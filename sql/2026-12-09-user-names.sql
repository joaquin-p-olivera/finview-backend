-- First and last name of each user, shown in the greeting and editable in
-- "Mi perfil". Google sign-in fills them (given_name / family_name) while they
-- are NULL. Run once by hand on Postgres (Render) BEFORE deploying the backend
-- that uses it. Additive: the previous backend keeps working with it.

BEGIN;

ALTER TABLE users ADD COLUMN IF NOT EXISTS first_name VARCHAR(100);
ALTER TABLE users ADD COLUMN IF NOT EXISTS last_name VARCHAR(100);

COMMIT;
