BEGIN;

ALTER TABLE public.users
    ADD COLUMN IF NOT EXISTS id integer GENERATED ALWAYS AS (uid) STORED;
ALTER TABLE public.users
    ADD COLUMN IF NOT EXISTS display_name varchar(255);

UPDATE public.users
SET display_name = COALESCE(
    NULLIF(username, ''),
    NULLIF(split_part(email, '@', 1), ''),
    'User'
)
WHERE display_name IS NULL;

ALTER TABLE public.users ALTER COLUMN username DROP NOT NULL;
ALTER TABLE public.users ALTER COLUMN email DROP NOT NULL;
ALTER TABLE public.users ALTER COLUMN password DROP NOT NULL;
CREATE UNIQUE INDEX IF NOT EXISTS uq_users_id ON public.users (id);

ALTER TABLE public.member
    ADD COLUMN IF NOT EXISTS user_id integer;

DO $$
DECLARE
    member_row record;
    new_user_id integer;
BEGIN
    FOR member_row IN
        SELECT id, name, email
        FROM public.member
        WHERE user_id IS NULL
        ORDER BY id
    LOOP
        INSERT INTO public.users (display_name, created_at)
        VALUES (
            COALESCE(
                NULLIF(member_row.name, ''),
                NULLIF(split_part(member_row.email, '@', 1), ''),
                'User'
            ),
            CURRENT_TIMESTAMP
        )
        RETURNING id INTO new_user_id;

        UPDATE public.member
        SET user_id = new_user_id
        WHERE id = member_row.id;
    END LOOP;
END
$$;

ALTER TABLE public.member ALTER COLUMN user_id SET NOT NULL;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conname = 'fk_member_user_id_users_id'
          AND conrelid = 'public.member'::regclass
    ) THEN
        ALTER TABLE public.member
            ADD CONSTRAINT fk_member_user_id_users_id
            FOREIGN KEY (user_id)
            REFERENCES public.users (id)
            ON DELETE CASCADE;
    END IF;
END
$$;

CREATE UNIQUE INDEX IF NOT EXISTS uq_member_user_id
    ON public.member (user_id);

COMMIT;
