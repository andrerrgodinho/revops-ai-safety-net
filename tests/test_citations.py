from safety_net.citations import validate_note

SOURCES = ["8812", "8813"]


def test_fully_cited_note_passes():
    note = """## Meeting prep
Situation:
Budget for the rollout is approved for Q3 [call:8812]
Main objection is migration effort [call:8813]
"""
    result = validate_note(note, SOURCES)
    assert result.ok
    assert result.reasons() == []


def test_uncited_claim_is_rejected():
    note = "Budget approved [call:8812]\nThe champion is about to leave the company"
    result = validate_note(note, SOURCES)
    assert not result.ok
    assert result.uncited == ("The champion is about to leave the company",)


def test_citation_to_unknown_call_is_rejected():
    # The model may invent a plausible id. Only calls we actually provided count.
    note = "Pricing was accepted [call:9999]"
    result = validate_note(note, SOURCES)
    assert not result.ok
    assert result.unknown_sources == ("9999",)


def test_headings_labels_and_blank_lines_need_no_citation():
    note = "# Summary\n\nNext step:\nSend proposal on Friday [call:8813]\n"
    assert validate_note(note, SOURCES).ok


def test_label_with_content_still_needs_a_citation():
    note = "Next step: send the proposal on Friday"
    assert not validate_note(note, SOURCES).ok
