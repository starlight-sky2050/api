BEGIN;

ALTER TABLE public.users
    ADD COLUMN IF NOT EXISTS avatar_url text;

ALTER TABLE public.users
    ADD COLUMN IF NOT EXISTS bio text;

COMMIT;
