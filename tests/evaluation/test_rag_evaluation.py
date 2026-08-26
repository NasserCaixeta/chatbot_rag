import json
from pathlib import Path


def test_evaluation_corpus_covers_languages_levels_followups_and_refusals() -> None:
    cases = json.loads((Path(__file__).with_name("cases.json")).read_text(encoding="utf-8"))

    assert len(cases) == 8
    assert len({case["id"] for case in cases}) == len(cases)
    assert {case["level"] for case in cases} == {"elementary", "high_school", "university"}
    assert {case["language"] for case in cases} == {"pt", "en"}
    assert any("previous_question" in case for case in cases)
    assert sum(case["expected_source"] is None for case in cases) == 3
    assert all(case["expected_terms"] for case in cases if case["expected_source"] is not None)
