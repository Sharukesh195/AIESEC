-- 004_fixed_dinner_tables.sql
-- Adapts the event to a 36-guest dinner with fixed tables of 4 (no rotating pair rounds).

-- 1. Guests can list who they are coming with, so companions are seated at different tables.
ALTER TABLE public.participants
    ADD COLUMN IF NOT EXISTS companion_emails TEXT[] NOT NULL DEFAULT '{}';

-- 2. Event size and copy.
UPDATE public.events
SET capacity = 36,
    supporting_text = '36 people. 9 tables. Conversations beyond the ordinary.'
WHERE slug = 'beyond-the-bio';

-- 3. Replace the three default rounds with one fixed "Dinner Tables" round.
--    Only rounds that have no matches yet are touched, so nothing generated is lost.
DELETE FROM public.event_rounds er
USING public.events e
WHERE er.event_id = e.id
  AND e.slug = 'beyond-the-bio'
  AND er.round_type IN ('comfort', 'unexpected')
  AND NOT EXISTS (SELECT 1 FROM public.match_assignments ma WHERE ma.round_id = er.id);

-- Renaming and resizing the circle round is safe even if it already has matches.
UPDATE public.event_rounds er
SET name = 'Dinner Tables',
    table_capacity = 4
FROM public.events e
WHERE er.event_id = e.id
  AND e.slug = 'beyond-the-bio'
  AND er.round_type = 'circle';

-- It becomes round 1 only once no other round holds that number.
UPDATE public.event_rounds er
SET round_number = 1
FROM public.events e
WHERE er.event_id = e.id
  AND e.slug = 'beyond-the-bio'
  AND er.round_type = 'circle'
  AND NOT EXISTS (
      SELECT 1 FROM public.event_rounds other
      WHERE other.event_id = er.event_id AND other.round_number = 1 AND other.id <> er.id
  );

-- Say so if an old pair round was kept because it has matches (e.g. from a dry run).
DO $$
DECLARE kept INTEGER;
BEGIN
    SELECT count(*) INTO kept
    FROM public.event_rounds er
    JOIN public.events e ON e.id = er.event_id
    WHERE e.slug = 'beyond-the-bio' AND er.round_type IN ('comfort', 'unexpected');
    IF kept > 0 THEN
        RAISE WARNING '% old pair round(s) were kept because they already have matches. If those matches are only test data, delete them from public.match_assignments and run this migration again, so only "Dinner Tables" is left.', kept;
    END IF;
END $$;

-- 4. Guests no longer write their participant row directly with the public key.
--    The backend (service role, which bypasses RLS) does every write and validates it,
--    and the frontend only uses Supabase for sign-in. Without this, a signed-in guest could
--    set their own checked_in, status or companion_emails through PostgREST.
--    Guests can still read their own row (participants_select_own is unchanged).
--    Rollback: re-run the participants_insert_own / participants_update_own blocks of 002.
DROP POLICY IF EXISTS participants_insert_own ON public.participants;
DROP POLICY IF EXISTS participants_update_own ON public.participants;

-- 5. Same limit as the registration form: at most 5 companion emails of normal length.
ALTER TABLE public.participants DROP CONSTRAINT IF EXISTS participants_companion_emails_limit;
ALTER TABLE public.participants
    ADD CONSTRAINT participants_companion_emails_limit CHECK (
        cardinality(companion_emails) <= 5
        AND char_length(array_to_string(companion_emails, '')) <= 5 * 254
    );
