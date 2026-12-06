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

UPDATE public.event_rounds er
SET round_number = 1,
    name = 'Dinner Tables',
    table_capacity = 4
FROM public.events e
WHERE er.event_id = e.id
  AND e.slug = 'beyond-the-bio'
  AND er.round_type = 'circle'
  AND NOT EXISTS (
      SELECT 1 FROM public.event_rounds other
      WHERE other.event_id = er.event_id AND other.round_number = 1 AND other.id <> er.id
  );
