-- 001_initial_schema.sql
-- Beyond the Bio — An AIESEC Experience
-- Relational PostgreSQL schema for Supabase

CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- 1. User roles (never client-writable)
CREATE TABLE IF NOT EXISTS public.user_roles (
    user_id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    role TEXT NOT NULL DEFAULT 'participant' CHECK (role IN ('participant', 'organiser', 'admin')),
    assigned_by UUID REFERENCES auth.users(id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 2. Configurable Events
CREATE TABLE IF NOT EXISTS public.events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    slug TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL DEFAULT 'Beyond the Bio',
    subtitle TEXT NOT NULL DEFAULT 'An AIESEC Experience',
    headline TEXT NOT NULL DEFAULT 'Strangers today. Stories tomorrow.',
    supporting_text TEXT NOT NULL DEFAULT '60 people. Meaningful conversations. Connections beyond the ordinary.',
    venue_name TEXT NOT NULL DEFAULT 'To Be Announced (Configurable by Organiser)',
    venue_address TEXT NOT NULL DEFAULT 'Configured in Admin Dashboard',
    event_date TEXT NOT NULL DEFAULT 'Date To Be Announced',
    capacity INTEGER NOT NULL DEFAULT 60 CHECK (capacity > 0),
    round_duration_minutes INTEGER NOT NULL DEFAULT 20 CHECK (round_duration_minutes > 0),
    raw_response_retention_days INTEGER NOT NULL DEFAULT 30 CHECK (raw_response_retention_days >= 1),
    privacy_notice_version TEXT NOT NULL DEFAULT '1.0',
    code_of_conduct_version TEXT NOT NULL DEFAULT '1.0',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    branding_config JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Atomic counter per event for participant codes (AIE001, AIE002, ...)
CREATE TABLE IF NOT EXISTS public.event_participant_counters (
    event_id UUID PRIMARY KEY REFERENCES public.events(id) ON DELETE CASCADE,
    last_number INTEGER NOT NULL DEFAULT 0
);

-- 3. Participants
CREATE TABLE IF NOT EXISTS public.participants (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    event_id UUID NOT NULL REFERENCES public.events(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    participant_code TEXT NOT NULL,
    full_name TEXT NOT NULL CHECK (char_length(trim(full_name)) >= 2),
    preferred_name TEXT NOT NULL CHECK (char_length(trim(preferred_name)) >= 1),
    email TEXT NOT NULL,
    is_18_plus BOOLEAN NOT NULL CHECK (is_18_plus = TRUE),
    organisation TEXT,
    preferred_languages TEXT[] NOT NULL CHECK (cardinality(preferred_languages) >= 1),
    status TEXT NOT NULL DEFAULT 'registered' CHECK (status IN ('registered', 'assessed', 'checked_in', 'withdrawn', 'deleted')),
    checked_in BOOLEAN NOT NULL DEFAULT FALSE,
    checked_in_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_participants_event_code UNIQUE (event_id, participant_code),
    CONSTRAINT uq_participants_event_user UNIQUE (event_id, user_id)
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_participants_event_email_lower
    ON public.participants (event_id, lower(email))
    WHERE status <> 'deleted';

CREATE INDEX IF NOT EXISTS idx_participants_event_status
    ON public.participants (event_id, status, checked_in);

CREATE OR REPLACE FUNCTION public.assign_participant_code()
RETURNS TRIGGER AS $$
DECLARE
    next_num INTEGER;
BEGIN
    IF NEW.participant_code IS NULL OR NEW.participant_code = '' THEN
        INSERT INTO public.event_participant_counters (event_id, last_number)
        VALUES (NEW.event_id, 1)
        ON CONFLICT (event_id)
        DO UPDATE SET last_number = public.event_participant_counters.last_number + 1
        RETURNING last_number INTO next_num;

        NEW.participant_code := 'AIE' || lpad(next_num::TEXT, 3, '0');
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

DROP TRIGGER IF EXISTS trg_assign_participant_code ON public.participants;
CREATE TRIGGER trg_assign_participant_code
BEFORE INSERT ON public.participants
FOR EACH ROW
EXECUTE FUNCTION public.assign_participant_code();

-- 4. Consent Records
CREATE TABLE IF NOT EXISTS public.consent_records (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    participant_id UUID NOT NULL UNIQUE REFERENCES public.participants(id) ON DELETE CASCADE,
    code_of_conduct_accepted BOOLEAN NOT NULL CHECK (code_of_conduct_accepted = TRUE),
    code_of_conduct_accepted_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    consent_personality_profiling BOOLEAN NOT NULL DEFAULT FALSE,
    consent_share_interests BOOLEAN NOT NULL DEFAULT FALSE,
    consent_contact_sharing BOOLEAN NOT NULL DEFAULT FALSE,
    privacy_notice_version TEXT NOT NULL DEFAULT '1.0',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 5. Personality Responses (Mini-IPIP 12 items, integer 1..5, no nulls)
CREATE TABLE IF NOT EXISTS public.personality_responses (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    participant_id UUID NOT NULL UNIQUE REFERENCES public.participants(id) ON DELETE CASCADE,
    q1 SMALLINT CHECK (q1 BETWEEN 1 AND 5),
    q2 SMALLINT CHECK (q2 BETWEEN 1 AND 5),
    q3 SMALLINT CHECK (q3 BETWEEN 1 AND 5),
    q4 SMALLINT CHECK (q4 BETWEEN 1 AND 5),
    q5 SMALLINT CHECK (q5 BETWEEN 1 AND 5),
    q6 SMALLINT CHECK (q6 BETWEEN 1 AND 5),
    q7 SMALLINT CHECK (q7 BETWEEN 1 AND 5),
    q8 SMALLINT CHECK (q8 BETWEEN 1 AND 5),
    q9 SMALLINT CHECK (q9 BETWEEN 1 AND 5),
    q10 SMALLINT CHECK (q10 BETWEEN 1 AND 5),
    q11 SMALLINT CHECK (q11 BETWEEN 1 AND 5),
    q12 SMALLINT CHECK (q12 BETWEEN 1 AND 5),
    submitted_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    purge_after TIMESTAMPTZ NOT NULL DEFAULT (NOW() + INTERVAL '30 days'),
    purged_at TIMESTAMPTZ
);

-- 6. Personality Profiles
CREATE TABLE IF NOT EXISTS public.personality_profiles (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    participant_id UUID NOT NULL UNIQUE REFERENCES public.participants(id) ON DELETE CASCADE,
    profile_mode TEXT NOT NULL CHECK (profile_mode IN ('personality', 'interests_only')),
    extraversion_raw NUMERIC(4,2) CHECK (extraversion_raw BETWEEN 1 AND 5),
    agreeableness_raw NUMERIC(4,2) CHECK (agreeableness_raw BETWEEN 1 AND 5),
    intellect_raw NUMERIC(4,2) CHECK (intellect_raw BETWEEN 1 AND 5),
    extraversion_norm NUMERIC(5,2) CHECK (extraversion_norm BETWEEN 0 AND 100),
    agreeableness_norm NUMERIC(5,2) CHECK (agreeableness_norm BETWEEN 0 AND 100),
    intellect_norm NUMERIC(5,2) CHECK (intellect_norm BETWEEN 0 AND 100),
    computed_archetype TEXT NOT NULL,
    displayed_archetype TEXT,
    archetype_hidden BOOLEAN NOT NULL DEFAULT FALSE,
    calculated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 7. Participant Preferences (8 social questions + optional fun items)
CREATE TABLE IF NOT EXISTS public.participant_preferences (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    participant_id UUID NOT NULL UNIQUE REFERENCES public.participants(id) ON DELETE CASCADE,
    conversation_depth TEXT NOT NULL CHECK (conversation_depth IN ('lighthearted', 'deep', 'mix')),
    initiation_style TEXT NOT NULL CHECK (initiation_style IN ('initiate', 'prefer_other', 'depends')),
    conversation_pace TEXT NOT NULL CHECK (conversation_pace IN ('slow', 'fast', 'either')),
    partner_preference TEXT NOT NULL CHECK (partner_preference IN ('similar', 'different', 'open')),
    event_goal TEXT NOT NULL CHECK (event_goal IN ('new_friendships', 'professional_networking', 'new_perspectives', 'comfort_zone', 'having_fun')),
    different_energy_openness TEXT NOT NULL CHECK (different_energy_openness IN ('yes', 'no_preference', 'prefer_similar')),
    talk_for_hours_topic TEXT,
    avoid_known_people TEXT NOT NULL CHECK (avoid_known_people IN ('yes', 'no_preference')),
    private_organiser_note TEXT,
    bucket_list TEXT,
    unpopular_opinion TEXT,
    surprising_fact TEXT,
    three_words TEXT,
    submitted_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 8. Interests & Participant Interests (exactly 3)
CREATE TABLE IF NOT EXISTS public.interests (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    slug TEXT NOT NULL UNIQUE,
    label TEXT NOT NULL UNIQUE,
    icon_name TEXT NOT NULL,
    sort_order INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS public.participant_interests (
    participant_id UUID NOT NULL REFERENCES public.participants(id) ON DELETE CASCADE,
    interest_id UUID NOT NULL REFERENCES public.interests(id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (participant_id, interest_id)
);

CREATE INDEX IF NOT EXISTS idx_participant_interests_interest
    ON public.participant_interests (interest_id);

-- 9. Pairing Exclusions (symmetric canonical ordering)
CREATE TABLE IF NOT EXISTS public.pairing_exclusions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    event_id UUID NOT NULL REFERENCES public.events(id) ON DELETE CASCADE,
    participant_a_id UUID NOT NULL REFERENCES public.participants(id) ON DELETE CASCADE,
    participant_b_id UUID NOT NULL REFERENCES public.participants(id) ON DELETE CASCADE,
    reason TEXT,
    source TEXT NOT NULL DEFAULT 'organiser' CHECK (source IN ('organiser', 'participant_request')),
    created_by UUID REFERENCES auth.users(id),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_exclusion_order CHECK (participant_a_id < participant_b_id),
    CONSTRAINT uq_exclusion_pair UNIQUE (event_id, participant_a_id, participant_b_id)
);

-- 10. Event Rounds
CREATE TABLE IF NOT EXISTS public.event_rounds (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    event_id UUID NOT NULL REFERENCES public.events(id) ON DELETE CASCADE,
    round_number INTEGER NOT NULL CHECK (round_number >= 1),
    name TEXT NOT NULL,
    round_type TEXT NOT NULL DEFAULT 'comfort' CHECK (round_type IN ('comfort', 'unexpected', 'circle', 'custom')),
    table_capacity INTEGER NOT NULL DEFAULT 2 CHECK (table_capacity BETWEEN 2 AND 8),
    duration_minutes INTEGER NOT NULL DEFAULT 20 CHECK (duration_minutes > 0),
    allow_repeat_matches BOOLEAN NOT NULL DEFAULT FALSE,
    weights JSONB NOT NULL DEFAULT '{"interests": 35, "conversation": 30, "personality": 20, "goals": 15}'::jsonb,
    status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'locked', 'published')),
    published_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_event_round_number UNIQUE (event_id, round_number)
);

-- 11. Table Assignments
CREATE TABLE IF NOT EXISTS public.table_assignments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    round_id UUID NOT NULL REFERENCES public.event_rounds(id) ON DELETE CASCADE,
    table_number INTEGER NOT NULL CHECK (table_number >= 1),
    table_label TEXT NOT NULL,
    capacity INTEGER NOT NULL DEFAULT 2 CHECK (capacity BETWEEN 2 AND 8),
    is_locked BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_round_table_number UNIQUE (round_id, table_number)
);

-- 12. Match Assignments & Group Members
CREATE TABLE IF NOT EXISTS public.match_assignments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    round_id UUID NOT NULL REFERENCES public.event_rounds(id) ON DELETE CASCADE,
    table_assignment_id UUID REFERENCES public.table_assignments(id) ON DELETE SET NULL,
    compatibility_score NUMERIC(5,2) CHECK (compatibility_score BETWEEN 0 AND 100),
    score_breakdown JSONB NOT NULL DEFAULT '{}'::jsonb,
    explanation_template TEXT NOT NULL DEFAULT '',
    conversation_starters TEXT[] NOT NULL DEFAULT '{}'::TEXT[],
    status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'locked', 'published')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS public.match_group_members (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    round_id UUID NOT NULL REFERENCES public.event_rounds(id) ON DELETE CASCADE,
    match_assignment_id UUID NOT NULL REFERENCES public.match_assignments(id) ON DELETE CASCADE,
    participant_id UUID NOT NULL REFERENCES public.participants(id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    -- Hard DB guarantee: no participant can appear in two pairs/groups in the same round
    CONSTRAINT uq_round_participant_once UNIQUE (round_id, participant_id)
);

CREATE INDEX IF NOT EXISTS idx_match_members_assignment
    ON public.match_group_members (match_assignment_id);

-- 13. Assistance / Reassignment Requests
CREATE TABLE IF NOT EXISTS public.assistance_requests (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    participant_id UUID NOT NULL REFERENCES public.participants(id) ON DELETE CASCADE,
    round_id UUID REFERENCES public.event_rounds(id) ON DELETE SET NULL,
    request_type TEXT NOT NULL CHECK (request_type IN ('assistance', 'reassignment')),
    message TEXT,
    status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'resolved')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    resolved_at TIMESTAMPTZ
);

-- 14. Post-Event Feedback
CREATE TABLE IF NOT EXISTS public.feedback (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    event_id UUID NOT NULL REFERENCES public.events(id) ON DELETE CASCADE,
    participant_id UUID NOT NULL REFERENCES public.participants(id) ON DELETE CASCADE,
    comfort_rating SMALLINT NOT NULL CHECK (comfort_rating BETWEEN 1 AND 5),
    conversation_quality_rating SMALLINT NOT NULL CHECK (conversation_quality_rating BETWEEN 1 AND 5),
    shared_interests_relevance SMALLINT NOT NULL CHECK (shared_interests_relevance BETWEEN 1 AND 5),
    favourite_round_id UUID REFERENCES public.event_rounds(id) ON DELETE SET NULL,
    made_meaningful_connection BOOLEAN NOT NULL,
    would_attend_again BOOLEAN NOT NULL,
    suggestions TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_feedback_event_participant UNIQUE (event_id, participant_id)
);

-- 15. Mutual Contact Sharing Consents
CREATE TABLE IF NOT EXISTS public.contact_share_consents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    match_assignment_id UUID NOT NULL REFERENCES public.match_assignments(id) ON DELETE CASCADE,
    participant_id UUID NOT NULL REFERENCES public.participants(id) ON DELETE CASCADE,
    consented BOOLEAN NOT NULL DEFAULT FALSE,
    shared_contact TEXT,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_contact_share_match_participant UNIQUE (match_assignment_id, participant_id)
);

-- 16. Administrative Audit Logs
CREATE TABLE IF NOT EXISTS public.admin_audit_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    event_id UUID REFERENCES public.events(id) ON DELETE SET NULL,
    actor_user_id UUID REFERENCES auth.users(id) ON DELETE SET NULL,
    action TEXT NOT NULL,
    target_type TEXT NOT NULL,
    target_id TEXT,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_audit_logs_event_created
    ON public.admin_audit_logs (event_id, created_at DESC);
