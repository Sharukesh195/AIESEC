from app.services.compatibility import MatchableParticipant, compute_pair_compatibility


def _make_p(
    pid: str,
    *,
    interests=None,
    has_pers=True,
    e=3.0,
    a=3.0,
    o=3.0,
    depth="mix",
    init="depends",
    pace="either",
    partner_pref="open",
    goal="new_friendships",
    energy="no_preference",
    share_interests=True,
):
    ints = interests or ["Music", "Travel", "Books and literature"]
    return MatchableParticipant(
        id=pid,
        participant_code=pid.upper(),
        preferred_name=pid,
        languages={"English"},
        interests=ints,
        interest_slugs={i.lower() for i in ints},
        consent_share_interests=share_interests,
        has_personality=has_pers,
        extraversion_raw=e if has_pers else None,
        agreeableness_raw=a if has_pers else None,
        intellect_raw=o if has_pers else None,
        conversation_depth=depth,
        initiation_style=init,
        conversation_pace=pace,
        partner_preference=partner_pref,
        event_goal=goal,
        different_energy_openness=energy,
        talk_for_hours_topic=None,
        checked_in=True,
        status="checked_in",
    )


DEFAULT_WEIGHTS = {"interests": 35, "conversation": 30, "personality": 20, "goals": 15}


def test_compatibility_bounds_and_symmetry():
    p1 = _make_p("p1", e=4.5, a=3.5, o=2.0, depth="deep", init="initiate", pace="slow", energy="yes")
    p2 = _make_p(
        "p2",
        interests=["Music", "Fashion", "Travel"],
        e=1.5,
        a=4.0,
        o=4.5,
        depth="lighthearted",
        init="prefer_other",
        pace="fast",
        energy="prefer_similar",
        goal="having_fun",
    )
    c12 = compute_pair_compatibility(p1, p2, DEFAULT_WEIGHTS, round_type="comfort")
    c21 = compute_pair_compatibility(p2, p1, DEFAULT_WEIGHTS, round_type="comfort")

    assert 0.0 <= c12["total_score"] <= 100.0
    assert c12["total_score"] == c21["total_score"]
    assert c12["breakdown"] == c21["breakdown"]


def test_opt_out_weight_rescaling():
    p_pers = _make_p("p1", has_pers=True, depth="deep", init="initiate", pace="slow", goal="new_friendships")
    p_opt_out = _make_p("p2", has_pers=False, depth="deep", init="prefer_other", pace="slow", goal="new_friendships")

    res = compute_pair_compatibility(p_pers, p_opt_out, DEFAULT_WEIGHTS, round_type="comfort")
    assert res["breakdown"]["weights_rescaled_for_opt_out"] is True
    assert res["breakdown"]["personality_component"] is None
    eff = res["breakdown"]["effective_weights"]
    assert round(sum(eff.values()), 2) == 100.0
    assert eff["personality"] == 0.0
    assert 0.0 <= res["total_score"] <= 100.0


def test_round2_unexpected_match_rewards_difference_only_when_both_open():
    p_high = _make_p("p1", e=5.0, a=5.0, o=5.0, partner_pref="different", energy="yes")
    p_low_open = _make_p("p2", e=1.0, a=1.0, o=1.0, partner_pref="different", energy="yes")
    p_low_closed = _make_p("p3", e=1.0, a=1.0, o=1.0, partner_pref="similar", energy="prefer_similar")

    open_pair = compute_pair_compatibility(p_high, p_low_open, DEFAULT_WEIGHTS, round_type="unexpected")
    closed_pair = compute_pair_compatibility(p_high, p_low_closed, DEFAULT_WEIGHTS, round_type="unexpected")

    assert open_pair["breakdown"]["personality_mode"] == "complementary_unexpected"
    assert open_pair["breakdown"]["personality_component"] == 1.0
    assert closed_pair["breakdown"]["personality_mode"] == "similarity"
    assert closed_pair["breakdown"]["personality_component"] == 0.0


def test_interest_disclosure_respects_consent():
    p1 = _make_p("p1", interests=["Music", "Travel", "Fashion"], share_interests=True)
    p2 = _make_p("p2", interests=["Music", "Travel", "Books and literature"], share_interests=False)

    res = compute_pair_compatibility(p1, p2, DEFAULT_WEIGHTS)
    assert res["disclosable_shared_interests"] == []
    assert "Music" not in res["explanation"]
