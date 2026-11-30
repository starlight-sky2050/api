BEGIN;

ALTER TABLE public.teams
    DROP CONSTRAINT IF EXISTS teams_team_name_key;

COMMIT;
