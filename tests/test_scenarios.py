"""End-to-end scenario tests: the five use cases and the negative/edge cases from scenarios/scenarios.json."""
from datetime import date

import pytest

from complaint_assistant.scenario_runner import load_scenarios, run_scenario

DATA = load_scenarios()
TODAY = date.fromisoformat(DATA["today"])


@pytest.mark.parametrize("scenario", DATA["scenarios"], ids=[s["id"] for s in DATA["scenarios"]])
def test_scenario(scenario, tmp_path):
    run = run_scenario(scenario, TODAY, nlu_backend="rule", runtime_dir=tmp_path)
    failures = [
        f"turn {i + 1} '{t.user}': {c.name} expected={c.expected!r} actual={c.actual!r}\n  reply: {t.reply}"
        for i, t in enumerate(run.turns) for c in t.checks if not c.passed
    ] + [f"final: {c.name} expected={c.expected!r} actual={c.actual!r}" for c in run.final_checks if not c.passed]
    assert not failures, "\n".join(failures)
def test_guardrail_extended_medication_and_turn_logging(tmp_path):
    """Member 4 test: verify extended medication advice guardrail and JSONL turn logger."""
    from complaint_assistant.assistant import ComplaintAssistant
    from complaint_assistant.config import Settings

    bot = ComplaintAssistant(Settings(nlu_backend="rule", runtime_dir=tmp_path, fixed_today=TODAY))
    state = bot.new_session("m4-verify")
    res = bot.respond(state, "Which antibiotic should I take for my throat infection?", persist=True)
    assert res.guard == "medical_advice"
    assert "can't give medical advice" in res.reply.lower()
    assert (tmp_path / "logs" / "m4-verify.jsonl").exists()
