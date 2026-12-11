# Proposed Phase II extensions & Phase I close

> **Scope note:** All items below are **planned for Phase II only** and are **not implemented or claimed in Phase I**. Phase I delivers the core task-oriented workflow, deterministic dialogue state/validation, mock services, safety guardrails, and reproducible evaluation baseline.

## Planned Phase II roadmap

| Area | Planned Phase II extension | Builds on (Phase I) | Target outcome / rationale |
|---|---|---|---|
| **NLU quality & benchmarking** | Make `ClaudeNLU` the primary parser with `RuleBasedNLU` as a fast validator/fallback; expand `scenarios/nlu_eval.json` to 100+ unseen cases (covering doctor negation, plural relative dates, and implicit complaints) and compare both backends | `nlu/llm_nlu.py`, `nlu/dates.py`, `scripts/eval_nlu.py` | Raise held-out NLU field accuracy from `80.0%` (`rule`) to `>= 95%` while keeping deterministic fallback |
| **Semantic retrieval / RAG** | Chunk an expanded hospital SOP and grievance handbook into a vector index with metadata filtering and cross-encoder re-ranking, retaining verbatim section citations | `services/policy.py` | Scale beyond 6 static FAQ sections without introducing policy paraphrasing hallucinations |
| **Multi-step agentic workflows** | Support conditional multi-tool resolution plans (e.g., billing complaint -> retrieve itemised bill -> propose adjustment) gated by explicit human approval checkpoints | `dialogue/manager.py` | Handle downstream resolution steps safely while preserving Phase I confirmation invariants |
| **Security & PII hardening** | Add mock OTP verification before releasing ticket status or visit history; run prompt-injection tests on free-text complaint inputs; redact PII in `runtime/logs/*.jsonl`; unify `session_id` path sanitisation in `TurnLogger`; add rate limiting | `guardrails.py`, `session.py` | Prevent unauthorised record lookup and protect sensitive patient fields in operational logs |
| **Automated evaluation** | Add LLM-as-a-judge rubric scoring (clarity, empathy, policy adherence), simulated multi-turn user regression tests, and per-backend latency/cost tracking | `scenario_runner.py`, `tests/test_edge_and_regression.py` | Catch conversational regressions that deterministic string checks miss |
| **AgentOps & observability** | Emit OpenTelemetry traces per turn (guardrail outcome, NLU source, tool latency, fallback rate) and version prompt templates alongside model identifiers | `session.TurnLogger`, `nlu/llm_nlu.py` | Provide production-style monitoring, alert thresholds on fallback/refusal spikes, and reproducible prompt audits |
| **Governance & auditability** | Record an immutable audit log for ticket state transitions and priority overrides, enforce log-retention policies, and run category/priority bias audits across synthetic cohorts | `services/tickets.py`, `nlu/classifier.py` | Ensure accountable routing and fair SLA assignment across departments and patient groups |
| **Multilingual & UX** | Add post-submission ticket amendment flows, Hindi/English code-mixed NLU support, and optional voice-to-text input in the Streamlit interface | `responses.py`, `app.py`, `nlu/` | Improve accessibility for patients who prefer regional or spoken input |

---

## Phase I close and readiness summary

Phase I delivers a complete, self-contained **Patient Complaint Assistant** for **Group 149** that satisfies all core Phase I deliverables:

- **Working offline implementation**: Runs deterministically from `README.md` setup commands with synthetic hospital records (`data/hospital.json`), sample complaint policy (`data/complaint_policy.json`), and JSON-backed mock ticketing (`services/tickets.py`).
- **Verified behaviour**: All **97 automated tests** pass (`pytest`), all **5 use cases (`UC1`–`UC5`)** and **7 negative/edge scenarios (`N1`–`N7`)** pass (**12/12 scenarios, 153/153 checks**), with **0 hallucinated tickets** and **2.69 ms** mean turn latency (`9.10 ms` p95).
- **Clear transition to Phase II**: Modular boundaries (`nlu/`, `dialogue/`, `services/`, `guardrails.py`, `session.py`) allow Phase II RAG, security hardening, LLM-as-judge evaluation, and AgentOps tracing to be layered cleanly onto the existing repository without rewriting the core dialogue policy.
