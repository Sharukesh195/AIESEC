import pytest

from app.services.personality import classify_archetype, reverse_score, score_mini_ipip


def test_reverse_scoring():
    assert [reverse_score(i) for i in range(1, 6)] == [5, 4, 3, 2, 1]


def test_minimum_personality_scores():
    # Positives=1, Negatives=5 -> raw=1.0, norm=0.0
    answers = {
        "q1": 1, "q2": 1, "q3": 1,
        "q4": 5, "q5": 5, "q6": 5,
        "q7": 1, "q8": 1, "q9": 5,
        "q10": 5, "q11": 5, "q12": 5,
    }
    res = score_mini_ipip(answers)
    assert res["extraversion_raw"] == 1.0
    assert res["agreeableness_raw"] == 1.0
    assert res["intellect_raw"] == 1.0
    assert res["extraversion_norm"] == 0.0
    assert res["agreeableness_norm"] == 0.0
    assert res["intellect_norm"] == 0.0


def test_maximum_personality_scores():
    # Positives=5, Negatives=1 -> raw=5.0, norm=100.0
    answers = {
        "q1": 5, "q2": 5, "q3": 5,
        "q4": 1, "q5": 1, "q6": 1,
        "q7": 5, "q8": 5, "q9": 1,
        "q10": 1, "q11": 1, "q12": 1,
    }
    res = score_mini_ipip(answers)
    assert res["extraversion_raw"] == 5.0
    assert res["agreeableness_raw"] == 5.0
    assert res["intellect_raw"] == 5.0
    assert res["extraversion_norm"] == 100.0
    assert res["agreeableness_norm"] == 100.0
    assert res["intellect_norm"] == 100.0


def test_neutral_personality_scores():
    answers = {f"q{i}": 3 for i in range(1, 13)}
    res = score_mini_ipip(answers)
    assert res["extraversion_raw"] == 3.0
    assert res["agreeableness_raw"] == 3.0
    assert res["intellect_raw"] == 3.0
    assert res["extraversion_norm"] == 50.0
    assert res["agreeableness_norm"] == 50.0
    assert res["intellect_norm"] == 50.0


def test_invalid_and_missing_responses_rejected():
    base = {f"q{i}": 3 for i in range(1, 13)}

    missing = dict(base)
    del missing["q6"]
    with pytest.raises(ValueError):
        score_mini_ipip(missing)

    none_val = dict(base, q2=None)
    with pytest.raises(ValueError):
        score_mini_ipip(none_val)  # type: ignore[arg-type]

    out_of_range_low = dict(base, q1=0)
    with pytest.raises(ValueError):
        score_mini_ipip(out_of_range_low)

    out_of_range_high = dict(base, q12=6)
    with pytest.raises(ValueError):
        score_mini_ipip(out_of_range_high)

    bool_val = dict(base, q3=True)
    with pytest.raises(ValueError):
        score_mini_ipip(bool_val)


def test_deterministic_archetype_classification():
    arch1, _ = classify_archetype(80.0, 60.0, 50.0, {"conversation_depth": "lighthearted", "initiation_style": "initiate"})
    assert arch1 == "The Social Butterfly"

    arch2, _ = classify_archetype(40.0, 60.0, 85.0, {"conversation_depth": "deep"})
    assert arch2 == "The Deep Thinker"

    arch3, _ = classify_archetype(50.0, 50.0, 50.0, {"conversation_depth": "mix", "initiation_style": "depends"})
    assert arch3 == "The Chameleon"
