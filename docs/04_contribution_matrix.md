# D5: Member-owned implementation & contribution matrix

Fill in names, registration numbers, commit links and video timestamps. **Each member must commit their own module from their own GitHub account**: the evaluator checks that the commit history, this table and the video agree.

## Module ownership

| Member | Module | Files / functions owned | Tests owned | Suggested technical challenge to present |
|---|---|---|---|---|
| Rohit Ranjan Soni | **Problem, NLU & Dialogue management**: app startup, intent/slot extraction, date normalisation, classifier, Claude NLU, state frame, dependency graph, turn policy, confirmation gate | `complaint_assistant/nlu/*`, `complaint_assistant/dialogue/*` (`DialogueState`, `DialogueManager`) | `tests/test_dates.py`, `tests/test_nlu.py`, `tests/test_llm_nlu.py`, `tests/test_dialogue.py`, `scripts/eval_nlu.py` | Date corrections (`"the 4th, not the 6th"`), re-checking the doctor after a date change (defect #4), and ambiguity resolution (`UC4`) |
| Subir Kumar Biswas | **Guardrails & guided flow**: emergency/medical-advice checks, UI, responses, guided multi-turn collection | `complaint_assistant/guardrails.py`, `app.py`, `complaint_assistant/cli.py`, `responses.py`, `scenario_runner.py`, `scenarios/scenarios.json` | `tests/test_scenarios.py` (`UC2`, `N1`, `N2`, extended antibiotic guardrail check) | Distinguishing a present emergency from a past-visit emergency narrative (`EMERGENCY_NOTE`) and antibiotic advice guardrails |
| Shantanu Ranjan Talukdar | **Back-end services & failure handling**: records lookup, ticketing write, working-day SLA, policy KB, service outage handling | `complaint_assistant/services/*` (`HospitalRecordsService`, `TicketService`, `add_working_days`, `PolicyKnowledgeBase`), `data/*.json` | `tests/test_services.py` (`UC5`, `N5`) | Failure injection with honest error reporting and idempotency so retries create no duplicate tickets (`N5`) |
| Uma Maheshwar | **Testing, evaluation, limitations, Phase II & close**: edge/regression test suite, metric justification, limitations analysis, Phase II roadmap | `tests/test_edge_and_regression.py`, `docs/03_testing.md`, `docs/05_phase2_plan.md`, `README.md` (Section 5 & Phase II/close) | `tests/test_edge_and_regression.py` (43 tests), `pytest` suite (`97` tests), `scripts/run_scenarios.py`, `scripts/eval_nlu.py` | Uncovering held-out and edge-case gaps (`"2 weeks ago"`, post-submission edit phrasing, status interruption/resume, guardrail precedence) without altering core app logic |

Shared: `models.py` (data contracts, agreed together), `docs/`, `README.md`.

## Contribution matrix (for the report)

| Member | Registration No. | Technical contribution | Video timestamp | Demonstrated component | Repository evidence |
|---|---|---|---|---|---|
| Rohit Ranjan Soni | 2025AA05562 | Problem definition, app startup, NLU module (`UC1`), dialogue manager & state (`UC3`, `UC4`) | `00:40–04:10` | App startup, `UC1` multi-slot extraction, `UC3` correction + `UC4` ambiguity with state sidebar; runs `test_nlu.py`, `test_dates.py`, `test_dialogue.py` | https://github.com/Rohit-ranjan-soni/bits-sem3-convAI/commit/e8ff74391eeb4387400c10b591525b0e8023e740 `complaint_assistant/nlu/`, `complaint_assistant/dialogue/` |
| Subir Kumar Biswas | 2025AB05089 | Guardrails (`N1`, `N2`, antibiotic check), guided flow (`UC2`), scenario runner & UI | `04:10–07:10` | `N1`/`N2` guardrails, extended medication check, `UC2` guided multi-turn flow; runs `test_scenarios.py` | https://github.com/Rohit-ranjan-soni/bits-sem3-convAI/commit/c2470446a3b09f691285ecab950715ec40d41d2b `guardrails.py`, `app.py`, `tests/test_scenarios.py` |
| Shantanu Ranjan Talukdar | 2025AA05366 | Mock services (`UC5`), ticketing persistence, policy retrieval, service failure handling (`N5`) | `07:10–10:10` | `UC5` status lookup + `POL-1` citation, `N5` ticketing outage & retry without duplicates; runs `test_services.py` | [commit links] `complaint_assistant/services/`, `data/` |
| Uma Maheshwar | 2024AD05477 | Edge/regression test suite (`43` new tests), evaluation metrics & results, limitations analysis, Phase II roadmap & close | `10:10–13:40` | Runs full `pytest` suite (`97` passed), `scripts/run_scenarios.py` (`12/12` scenarios, `153/153` checks), `scripts/eval_nlu.py` (`80.0%` held-out); walks through limitations, Phase II plan, and close | `tests/test_edge_and_regression.py`, `docs/03_testing.md`, `docs/05_phase2_plan.md`, `README.md` |

## Video demonstration plan (13:40)

| Time | Who | Content |
|---|---|---|
| `00:00–00:40` | All four | Each member introduces themselves, in order |
| `00:40–04:10` | Rohit Ranjan Soni | Problem, app startup, NLU (`UC1`), dialogue manager (`UC3`, `UC4`) |
| `04:10–07:10` | Subir Kumar Biswas | Guardrails (`N1`, `N2`, extended antibiotic check), guided flow (`UC2`) |
| `07:10–10:10` | Shantanu Ranjan Talukdar | Mock services (`UC5`), service failure (`N5`) |
| `10:10–13:40` | Uma Maheshwar | Tests and results (`97` pytest + scenarios + held-out NLU), limitations, Phase II roadmap, close |

## Suggested commit plan (so history reflects ownership)

1. Rohit Ranjan Soni: core `nlu/`, `dialogue/`, initial implementation & matrix update
2. Subir Kumar Biswas: `guardrails.py` antibiotic check, `tests/test_scenarios.py` verification & matrix update
3. Shantanu Ranjan Talukdar: `services/` / `data/` tests or verification & matrix update
4. Uma Maheshwar (`umamaheshwar2024ado5477`): `tests/test_edge_and_regression.py`, `docs/03_testing.md`, `docs/05_phase2_plan.md`, `docs/04_contribution_matrix.md`, `README.md`
5. All: final check on `assignment-1` tag
