-- 002_rls_policies.sql
-- Row Level Security policies for Beyond the Bio

CREATE OR REPLACE FUNCTION public.is_organiser(check_uid UUID)
RETURNS BOOLEAN AS $$
    SELECT EXISTS (
        SELECT 1
        FROM public.user_roles
        WHERE user_id = check_uid
          AND role IN ('organiser', 'admin')
    );
$$ LANGUAGE sql STABLE SECURITY DEFINER;

CREATE OR REPLACE FUNCTION public.owns_participant(check_participant_id UUID)
RETURNS BOOLEAN AS $$
    SELECT EXISTS (
        SELECT 1
        FROM public.participants
        WHERE id = check_participant_id
          AND user_id = auth.uid()
    );
$$ LANGUAGE sql STABLE SECURITY DEFINER;

-- Enable RLS on all tables
ALTER TABLE public.user_roles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.events ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.event_participant_counters ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.participants ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.consent_records ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.personality_responses ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.personality_profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.participant_preferences ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.interests ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.participant_interests ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.pairing_exclusions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.event_rounds ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.table_assignments ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.match_assignments ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.match_group_members ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.assistance_requests ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.feedback ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.contact_share_consents ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.admin_audit_logs ENABLE ROW LEVEL SECURITY;

-- user_roles: read-only for self; no client writes allowed
DROP POLICY IF EXISTS user_roles_select_self ON public.user_roles;
CREATE POLICY user_roles_select_self ON public.user_roles
    FOR SELECT USING (auth.uid() = user_id);

-- events & interests: public read for active event & reference catalog
DROP POLICY IF EXISTS events_public_read ON public.events;
CREATE POLICY events_public_read ON public.events
    FOR SELECT USING (is_active = TRUE OR public.is_organiser(auth.uid()));

DROP POLICY IF EXISTS interests_public_read ON public.interests;
CREATE POLICY interests_public_read ON public.interests
    FOR SELECT USING (TRUE);

-- participants: own record only (organisers via service role or organiser policy)
DROP POLICY IF EXISTS participants_select_own ON public.participants;
CREATE POLICY participants_select_own ON public.participants
    FOR SELECT USING (auth.uid() = user_id OR public.is_organiser(auth.uid()));

DROP POLICY IF EXISTS participants_insert_own ON public.participants;
CREATE POLICY participants_insert_own ON public.participants
    FOR INSERT WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS participants_update_own ON public.participants;
CREATE POLICY participants_update_own ON public.participants
    FOR UPDATE USING (auth.uid() = user_id)
    WITH CHECK (auth.uid() = user_id);

-- consent_records
DROP POLICY IF EXISTS consent_own_all ON public.consent_records;
CREATE POLICY consent_own_all ON public.consent_records
    FOR ALL USING (public.owns_participant(participant_id) OR public.is_organiser(auth.uid()))
    WITH CHECK (public.owns_participant(participant_id));

-- personality_responses
DROP POLICY IF EXISTS responses_own_all ON public.personality_responses;
CREATE POLICY responses_own_all ON public.personality_responses
    FOR ALL USING (public.owns_participant(participant_id) OR public.is_organiser(auth.uid()))
    WITH CHECK (public.owns_participant(participant_id));

-- personality_profiles
DROP POLICY IF EXISTS profiles_own_all ON public.personality_profiles;
CREATE POLICY profiles_own_all ON public.personality_profiles
    FOR ALL USING (public.owns_participant(participant_id) OR public.is_organiser(auth.uid()))
    WITH CHECK (public.owns_participant(participant_id));

-- participant_preferences
DROP POLICY IF EXISTS preferences_own_all ON public.participant_preferences;
CREATE POLICY preferences_own_all ON public.participant_preferences
    FOR ALL USING (public.owns_participant(participant_id) OR public.is_organiser(auth.uid()))
    WITH CHECK (public.owns_participant(participant_id));

-- participant_interests
DROP POLICY IF EXISTS part_interests_own_all ON public.participant_interests;
CREATE POLICY part_interests_own_all ON public.participant_interests
    FOR ALL USING (public.owns_participant(participant_id) OR public.is_organiser(auth.uid()))
    WITH CHECK (public.owns_participant(participant_id));

-- pairing_exclusions: organiser only (participants communicate requests through backend)
DROP POLICY IF EXISTS exclusions_organiser_only ON public.pairing_exclusions;
CREATE POLICY exclusions_organiser_only ON public.pairing_exclusions
    FOR ALL USING (public.is_organiser(auth.uid()))
    WITH CHECK (public.is_organiser(auth.uid()));

-- event_rounds: published rounds visible to authenticated users; all visible to organisers
DROP POLICY IF EXISTS rounds_select_published ON public.event_rounds;
CREATE POLICY rounds_select_published ON public.event_rounds
    FOR SELECT USING (status = 'published' OR public.is_organiser(auth.uid()));

-- table_assignments, match_assignments, match_group_members:
-- Restrict direct table access to organisers so internal compatibility_score & score_breakdown
-- are NEVER exposed to participants via PostgREST. Participants access published match details
-- exclusively via the FastAPI backend (which filters out scores and private fields).
DROP POLICY IF EXISTS tables_organiser_only ON public.table_assignments;
CREATE POLICY tables_organiser_only ON public.table_assignments
    FOR ALL USING (public.is_organiser(auth.uid()))
    WITH CHECK (public.is_organiser(auth.uid()));

DROP POLICY IF EXISTS matches_organiser_only ON public.match_assignments;
CREATE POLICY matches_organiser_only ON public.match_assignments
    FOR ALL USING (public.is_organiser(auth.uid()))
    WITH CHECK (public.is_organiser(auth.uid()));

DROP POLICY IF EXISTS match_members_organiser_only ON public.match_group_members;
CREATE POLICY match_members_organiser_only ON public.match_group_members
    FOR ALL USING (public.is_organiser(auth.uid()))
    WITH CHECK (public.is_organiser(auth.uid()));

-- assistance_requests, feedback, contact_share_consents: own participant or organiser
DROP POLICY IF EXISTS assistance_own_all ON public.assistance_requests;
CREATE POLICY assistance_own_all ON public.assistance_requests
    FOR ALL USING (public.owns_participant(participant_id) OR public.is_organiser(auth.uid()))
    WITH CHECK (public.owns_participant(participant_id));

DROP POLICY IF EXISTS feedback_own_all ON public.feedback;
CREATE POLICY feedback_own_all ON public.feedback
    FOR ALL USING (public.owns_participant(participant_id) OR public.is_organiser(auth.uid()))
    WITH CHECK (public.owns_participant(participant_id));

DROP POLICY IF EXISTS contact_consent_own_all ON public.contact_share_consents;
CREATE POLICY contact_consent_own_all ON public.contact_share_consents
    FOR ALL USING (public.owns_participant(participant_id) OR public.is_organiser(auth.uid()))
    WITH CHECK (public.owns_participant(participant_id));

-- admin_audit_logs: organiser read only
DROP POLICY IF EXISTS audit_logs_organiser_read ON public.admin_audit_logs;
CREATE POLICY audit_logs_organiser_read ON public.admin_audit_logs
    FOR SELECT USING (public.is_organiser(auth.uid()));
