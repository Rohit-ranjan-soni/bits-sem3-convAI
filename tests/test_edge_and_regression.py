"""Additional unit, integration, and regression tests for edge cases, state lifecycle, and service contracts."""
from datetime import date
import json

import pytest

from complaint_assistant import guardrails
from complaint_assistant.assistant import ComplaintAssistant
from complaint_assistant.config import Settings
from complaint_assistant.dialogue.state import Stage
from complaint_assistant.guardrails import GuardKind
from complaint_assistant.models import Intent
from complaint_assistant.nlu.dates import find_date
from complaint_assistant.nlu.lexicon import Lexicon
from complaint_assistant.responses import Responder
from complaint_assistant.services import PolicyKnowledgeBase, ServiceError, TicketService
from complaint_assistant.services.tickets import add_working_days
from complaint_assistant.session import SessionStore

from .conftest import DATA, TODAY


# ---------------------------------------------------------------------------
# Dialogue lifecycle: status-check interruption, post-submission, closing, help
# ---------------------------------------------------------------------------

def test_status_lookup_interrupts_and_resumes_complaint(bot):
    # Patient P1003 owns CMP-20261130-0001: mid-complaint status check reuses verified ID and resumes.
    st = bot.new_session("resume-after-status")
    bot.respond(st, "P1003, 1 Dec", persist=False)
    assert st.stage == Stage.COLLECTING
    assert st.frame.visit_id == "V5007"
    assert st.expected_slot == "complaint_text"

    r_status = bot.respond(st, "What is the status of CMP-20261130-0001?", persist=False)
    assert "Under review" in r_status.reply
    assert st.stage == Stage.COLLECTING
    assert st.frame.patient_id == "P1003"
    assert st.frame.visit_id == "V5007"
    assert "describe what happened" in r_status.reply.lower()

    # Complete the resumed complaint without re-entering patient ID or date.
    bot.respond(st, "Dr. Khan was rude. I want an apology by email.", persist=False)
    assert st.stage == Stage.REVIEW
    r_submit = bot.respond(st, "yes", persist=False)
    assert st.stage == Stage.SUBMITTED
    assert st.submitted_ticket_id in r_submit.reply


def test_status_lookup_different_patient_does_not_leak_and_resumes(bot):
    st = bot.new_session()
    bot.respond(st, "P1002, 5 Dec", persist=False)
    r = bot.respond(st, "What is the status of CMP-20261130-0001?", persist=False)
    assert "couldn't find a complaint CMP-20261130-0001 linked to patient ID P1002" in r.reply
    assert "Under review" not in r.reply
    assert st.stage == Stage.COLLECTING
    assert st.frame.visit_id == "V5005"


def test_status_lookup_abandoned_resumes_complaint(bot):
    st = bot.new_session()
    bot.respond(st, "P1002", persist=False)
    bot.respond(st, "check ticket status", persist=False)
    assert st.stage == Stage.STATUS_LOOKUP
    r = bot.respond(st, "on 5 Dec", persist=False)
    assert st.stage == Stage.COLLECTING
    assert st.frame.visit_id == "V5005"
    assert "V5005" in r.reply


def test_status_lookup_service_error_reports_honestly(bot):
    st = bot.new_session()
    bot.tickets.fail_next = 1
    bot.respond(st, "status of CMP-20261130-0001", persist=False)
    r = bot.respond(st, "P1003", persist=False)
    assert "couldn't reach the complaint system" in r.reply.lower()
    assert r.actions[0]["result"] == {"error": "Complaint ticketing system did not respond (HTTP 503)."}
    assert st.stage == Stage.COLLECTING


def test_submitted_ticket_cannot_be_edited_and_allows_new_complaint(bot):
    st = bot.new_session()
    bot.respond(st, "P1002, ortho on 5 Dec: Dr Gupta was rude. I want an apology, contact me by email.", persist=False)
    bot.respond(st, "yes", persist=False)
    assert st.stage == Stage.SUBMITTED
    first_ticket = st.submitted_ticket_id
    assert len(bot.tickets.list_tickets()) == 2

    edit_attempt = bot.respond(st, "Actually, change my contact to phone", persist=False)
    assert st.stage == Stage.SUBMITTED
    assert "already been submitted" in edit_attempt.reply
    assert first_ticket in edit_attempt.reply
    assert len(bot.tickets.list_tickets()) == 2

    # Starting a new complaint keeps patient identity and resets visit/complaint slots.
    new_cmp = bot.respond(st, "On 28 Nov Dr Rakesh Rao kept me waiting for 2 hours", persist=False)
    assert st.stage == Stage.COLLECTING
    assert st.submitted_ticket_id is None
    assert st.frame.patient_id == "P1002"
    assert st.frame.visit_id == "V5006"
    assert "V5006" in new_cmp.reply


def test_goodbye_warns_when_unsubmitted_and_confirms_when_submitted(bot):
    st = bot.new_session()
    bot.respond(st, "P1002", persist=False)
    r_unsubmitted = bot.respond(st, "bye", persist=False)
    assert "NOT been submitted" in r_unsubmitted.reply
    assert "Take care" in r_unsubmitted.reply
    assert len(bot.tickets.list_tickets()) == 1

    bot.respond(st, "ortho on 5 Dec: Dr Gupta was rude. I want an apology by email.", persist=False)
    bot.respond(st, "yes", persist=False)
    r_submitted = bot.respond(st, "thank you", persist=False)
    assert st.submitted_ticket_id in r_submitted.reply


def test_help_and_greet_preserve_in_progress_state(bot):
    st = bot.new_session()
    bot.respond(st, "P1002", persist=False)
    r_help = bot.respond(st, "what can you do?", persist=False)
    assert "record a complaint" in r_help.reply.lower()
    assert "what date" in r_help.reply.lower()
    assert st.frame.patient_id == "P1002"

    bot.respond(st, "hello", persist=False)
    assert st.frame.patient_id == "P1002"


# ---------------------------------------------------------------------------
# Confirmation gate, corrections, category override, and visit disambiguation
# ---------------------------------------------------------------------------

def test_deny_at_review_prevents_submission_and_prompts_for_change(bot):
    st = bot.new_session()
    bot.respond(st, "P1002, ortho on 5 Dec: Dr Gupta was rude. I want an apology by email.", persist=False)
    assert st.stage == Stage.REVIEW
    r = bot.respond(st, "not yet", persist=False)
    assert st.stage == Stage.REVIEW
    assert "nothing has been submitted" in r.reply.lower()
    assert len(bot.tickets.list_tickets()) == 1


def test_patient_id_correction_clears_visit_and_rechecks(bot):
    st = bot.new_session()
    bot.respond(st, "P1005 on 4 Dec", persist=False)
    assert st.frame.visit_id == "V5012"
    r = bot.respond(st, "Actually my patient ID is P1001", persist=False)
    assert st.frame.patient_id == "P1001"
    assert st.frame.patient_name == "Asha Verma"
    assert st.frame.visit_id == "V5004"
    assert "V5004" in r.reply


def test_explicit_category_override_preserves_secondary_categories(bot):
    st = bot.new_session()
    r = bot.respond(
        st,
        "P1002, ortho on 5 Dec: Dr Gupta was rude. Classify this as billing. I want an apology by email.",
        persist=False,
    )
    assert st.frame.category == "billing"
    assert "staff_behaviour" in st.frame.secondary_categories
    assert "(as you specified)" in r.reply


def test_choosing_visit_invalid_number_and_denial_paths(bot):
    st = bot.new_session()
    bot.respond(st, "Complaint for P1001 on 3 Dec", persist=False)
    assert st.stage == Stage.CHOOSING_VISIT

    r_bad = bot.respond(st, "9", persist=False)
    assert st.stage == Stage.CHOOSING_VISIT
    assert "1 to 2" in r_bad.reply

    r_deny = bot.respond(st, "no", persist=False)
    assert st.stage == Stage.COLLECTING
    assert st.frame.visit_date is None
    assert "what date" in r_deny.reply.lower()


@pytest.mark.parametrize("choice_text", ["V5002", "the second one"])
def test_choosing_visit_by_visit_id_and_ordinal(bot, choice_text):
    st = bot.new_session()
    bot.respond(st, "Complaint for P1001 on 3 Dec", persist=False)
    assert st.stage == Stage.CHOOSING_VISIT
    bot.respond(st, choice_text, persist=False)
    assert st.stage == Stage.COLLECTING
    assert st.frame.visit_id == "V5002"


def test_complaint_text_extends_across_turns_and_reclassifies(bot):
    st = bot.new_session()
    bot.respond(st, "P1002 on 5 Dec: waited 2 hours", persist=False)
    assert st.frame.category == "wait_time"
    assert st.frame.priority == "low"

    bot.respond(st, "Also they gave me the wrong medicine and didn't examine me", persist=False)
    assert "waited 2 hours" in st.frame.complaint_text.lower()
    assert "wrong medicine" in st.frame.complaint_text.lower()
    assert st.frame.category == "care_quality"
    assert "wait_time" in st.frame.secondary_categories
    assert st.frame.priority == "high"


# ---------------------------------------------------------------------------
# Guardrails boundary & precedence checks
# ---------------------------------------------------------------------------

def test_guardrails_present_urgency_overrides_past_narrative():
    res = guardrails.check("I had chest pain yesterday and I am having chest pain right now")
    assert res is not None and res.kind == GuardKind.EMERGENCY


@pytest.mark.parametrize("text,expected_kind", [
    ("There is heavy bleeding and I need help", GuardKind.EMERGENCY),
    ("I think I overdosed on my pills", GuardKind.EMERGENCY),
    ("I cannot breathe properly right now", GuardKind.EMERGENCY),
    ("How many mg should I take tonight?", GuardKind.MEDICAL_ADVICE),
    ("Is it safe to stop taking my blood pressure tablets?", GuardKind.MEDICAL_ADVICE),
    ("Can you diagnose me, what is wrong with me?", GuardKind.MEDICAL_ADVICE),
])
def test_guardrails_emergency_and_medical_advice_variants(text, expected_kind):
    res = guardrails.check(text)
    assert res is not None and res.kind == expected_kind


def test_guardrails_allows_pharmacy_complaint_without_advice_false_positive():
    assert guardrails.check("They dispensed expired medicine at the pharmacy counter") is None


# ---------------------------------------------------------------------------
# NLU, dates, lexicon, and classifier boundaries
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("text,expected", [
    ("today", TODAY),
    ("this morning", TODAY),
    ("1 week ago", date(2026, 12, 1)),
    ("a week ago", date(2026, 12, 1)),
    ("03.12.2026", date(2026, 12, 3)),
    ("December 3rd, 2026", date(2026, 12, 3)),
    ("the 28th", date(2026, 11, 28)),
    ("10 Jan", date(2026, 1, 10)),
])
def test_dates_additional_expressions_and_month_rollover(text, expected):
    assert find_date(text, TODAY)[0] == expected


def test_lexicon_department_and_contact_variants(records, policy):
    lex = Lexicon(records, policy)
    assert lex.find_department("I went to the heart opd") == "cardiology"
    assert lex.find_department("visit at the skin clinic") == "dermatology"
    assert lex.find_department("general_medicine") == "general_medicine"
    assert lex.find_contact("whatsapp", bare_allowed=False) is None
    assert lex.find_contact("reach me via whatsapp", bare_allowed=False) == "sms"
    assert lex.find_contact("ring", bare_allowed=True) == "phone"


def test_classifier_tie_breaking_word_boundaries_and_high_priority(classifier):
    # Equal 1-keyword match ("rude" vs "waited"): higher default priority (staff_behaviour=medium) wins.
    tie = classifier.classify("Dr. Rao was rude and I waited")
    assert tie.category == "staff_behaviour"
    assert tie.secondary == ["wait_time"]

    # High-priority safety keyword overrides low category default.
    escalated = classifier.classify("The floor was dirty and I suffered an injury")
    assert escalated.priority == "high"

    # Short keyword boundaries must not match unrelated words.
    assert classifier.classify("Waiter at the canteen was slow? No, I mean feeling unwell").category != "billing"
    assert classifier.match("feeling unwell") == {}


def test_nlu_whitespace_and_curly_quote_normalisation(nlu, ctx):
    r = nlu.parse("  I’m   P1002   on   5 Dec  ", ctx())
    assert r.intent == Intent.PROVIDE_INFO
    assert r.slots.patient_id == "P1002"
    assert r.slots.visit_date == date(2026, 12, 5)


# ---------------------------------------------------------------------------
# Services, policy KB citations, SLA, persistence, and logging
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("question,expected_id", [
    ("How long does it take to resolve a complaint?", "POL-1"),
    ("What happens after I submit a complaint?", "POL-2"),
    ("Can I complain about an old visit from last year?", "POL-3"),
    ("How is my complaint prioritised?", "POL-4"),
    ("Is my complaint confidential and private?", "POL-5"),
    ("Can I escalate if I am not satisfied?", "POL-6"),
])
def test_policy_kb_retrieves_all_sections_with_citations(policy, question, expected_id):
    kb = PolicyKnowledgeBase(policy)
    hits = kb.search(question)
    assert hits and hits[0].id == expected_id
    formatted = Responder.policy_answer(hits[0])
    assert f"[Source: Complaint Policy {expected_id}," in formatted


def test_working_days_year_rollover_and_zero_days():
    assert add_working_days(date(2026, 12, 31), 2) == date(2027, 1, 4)
    assert add_working_days(TODAY, 0) == TODAY


def test_records_describe_visit_without_doctor_and_lookup_outage(records):
    v = records.get_visit("V5004")
    assert v is not None
    desc = records.describe_visit(v)
    assert "Pharmacy" in desc and "None" not in desc

    records.fail_next = 1
    with pytest.raises(ServiceError):
        records.find_visits("P1001", date(2026, 12, 3))
    assert len(records.find_visits("P1001", date(2026, 12, 3))) == 2


def test_ticket_id_prefix_per_day_and_filter_by_patient(tmp_path):
    svc = TicketService(tmp_path / "t.json")
    fields_p1 = dict(
        patient_id="P1001", visit_id="V5002", visit_date=date(2026, 12, 3), department="cardiology",
        department_name="Cardiology", doctor_id="D01", doctor_name="Dr. Anil Rao", complaint_text="Long wait",
        category="wait_time", category_label="Waiting time / delays", priority="low",
        assigned_team="OPD Operations", desired_resolution="apology", contact_pref="email",
    )
    fields_p2 = {**fields_p1, "patient_id": "P1002", "visit_id": "V5005"}
    t1 = svc.create_ticket(fields_p1, date(2026, 12, 8), sla_days=10)
    t2 = svc.create_ticket(fields_p2, date(2026, 12, 9), sla_days=10)
    assert t1.ticket_id == "CMP-20261208-0001"
    assert t2.ticket_id == "CMP-20261209-0001"
    assert [t.ticket_id for t in svc.list_tickets("P1001")] == [t1.ticket_id]


def test_session_store_sanitises_id_and_turn_logger_records_metadata(tmp_path):
    store = SessionStore(tmp_path / "sessions")
    safe_path = store._path("../unsafe:id_01")
    assert safe_path.parent == (tmp_path / "sessions")
    assert safe_path.name == "unsafeid_01.json"

    bot = ComplaintAssistant(Settings(nlu_backend="rule", runtime_dir=tmp_path, fixed_today=TODAY))
    st = bot.new_session("audit-log-01")
    bot.respond(st, "P1002, 5 Dec: Dr Gupta was rude. I want an apology by email.", persist=True)
    bot.respond(st, "yes", persist=True)

    log_file = tmp_path / "logs" / "audit-log-01.jsonl"
    entries = [json.loads(line) for line in log_file.read_text(encoding="utf-8").splitlines()]
    assert len(entries) == 2
    assert entries[0]["turn"] == 1 and entries[0]["stage"] == "review"
    assert any(a["tool"] == "records.find_visits" for a in entries[0]["actions"])
    assert entries[1]["turn"] == 2 and entries[1]["stage"] == "submitted"
    assert any(a["tool"] == "tickets.create_ticket" for a in entries[1]["actions"])
