-- 003_seed_reference_data.sql
-- Seeds default configurable event, 3 initial rounds, and the exact 16 interests.

INSERT INTO public.events (
    slug,
    name,
    subtitle,
    headline,
    supporting_text,
    venue_name,
    venue_address,
    event_date,
    capacity,
    round_duration_minutes,
    raw_response_retention_days,
    branding_config
)
VALUES (
    'beyond-the-bio',
    'Beyond the Bio',
    'An AIESEC Experience',
    'Strangers today. Stories tomorrow.',
    '60 people. Meaningful conversations. Connections beyond the ordinary.',
    'Café Venue To Be Announced (Editable in Admin)',
    'Address Configurable in Admin Dashboard',
    'Date & Time To Be Announced',
    60,
    20,
    30,
    '{
        "primary_cta": "Discover Your Personality",
        "secondary_cta": "How It Works",
        "host_organisation": "AIESEC"
    }'::jsonb
)
ON CONFLICT (slug) DO NOTHING;

-- Seed the 3 default event rounds for the default event
WITH default_ev AS (
    SELECT id FROM public.events WHERE slug = 'beyond-the-bio' LIMIT 1
)
INSERT INTO public.event_rounds (event_id, round_number, name, round_type, table_capacity, duration_minutes, allow_repeat_matches, weights)
SELECT
    default_ev.id,
    r.round_number,
    r.name,
    r.round_type,
    r.table_capacity,
    20,
    FALSE,
    r.weights::jsonb
FROM default_ev
CROSS JOIN (
    VALUES
        (1, 'The Comfort Match', 'comfort', 2, '{"interests": 35, "conversation": 30, "personality": 20, "goals": 15}'),
        (2, 'The Unexpected Match', 'unexpected', 2, '{"interests": 30, "conversation": 30, "personality": 25, "goals": 15}'),
        (3, 'The Connection Circle', 'circle', 4, '{"interests": 35, "conversation": 30, "personality": 20, "goals": 15}')
) AS r(round_number, name, round_type, table_capacity, weights)
ON CONFLICT (event_id, round_number) DO NOTHING;

-- Seed exact 16 interests
INSERT INTO public.interests (slug, label, icon_name, sort_order)
VALUES
    ('music', 'Music', 'Music', 1),
    ('movies-tv', 'Movies and TV shows', 'Film', 2),
    ('travel', 'Travel', 'Plane', 3),
    ('sports-fitness', 'Sports and fitness', 'Dumbbell', 4),
    ('entrepreneurship', 'Entrepreneurship', 'Rocket', 5),
    ('technology-gaming', 'Technology and gaming', 'Gamepad2', 6),
    ('psychology-philosophy', 'Psychology and philosophy', 'Brain', 7),
    ('art-photography', 'Art and photography', 'Camera', 8),
    ('books-literature', 'Books and literature', 'BookOpen', 9),
    ('food-cafe-hopping', 'Food and café hopping', 'Coffee', 10),
    ('social-impact-volunteering', 'Social impact and volunteering', 'HeartHandshake', 11),
    ('fashion', 'Fashion', 'Sparkles', 12),
    ('science-innovation', 'Science and innovation', 'Atom', 13),
    ('personal-development', 'Personal development', 'Compass', 14),
    ('culture-languages', 'Culture and languages', 'Globe', 15),
    ('adventure-outdoor', 'Adventure and outdoor activities', 'Mountain', 16)
ON CONFLICT (slug) DO NOTHING;
