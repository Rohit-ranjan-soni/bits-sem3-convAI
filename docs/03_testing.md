# D4: Initial tests, evaluation results, and limitations

## How to run

```bash
pytest                                   # 97 tests: unit, edge/regression, and 12 end-to-end scenarios
python scripts/run_scenarios.py          # regenerates transcripts/*.md and docs/test_results.md
python scripts/eval_nlu.py [--nlu llm]   # held-out NLU accuracy -> docs/nlu_eval_<backend>.md
```

All automated runs pin `today` to `2026-12-08` and isolate state in temporary directories (`tmp_path`), ensuring deterministic, reproducible execution across machines. Turn latency is measured over 5 repeated runs of the full scenario suite (`--repeat 5`, 225 total turns).

## Evaluation metrics and justification

Each metric was chosen to verify a core requirement of a task-oriented hospital complaint assistant:

| Metric | Why it matters for this application | Observed Phase I result (`rule` backend) |
|---|---|---|
| **Use-case task success rate** | Confirms end-to-end completion across one-shot, multi-turn, correction, disambiguation, and status/policy flows | **5/5** (`UC1`–`UC5`) |
| **All-scenario pass rate** | Verifies both functional flows and safety/validation guardrails under a single automated contract | **12/12** (`153/153` turn and final checks) |
| **Action correctness** | Ensures tickets are created only on explicit confirmation and never duplicated on retry | **100.0%** (`12/12` scenarios) |
| **Hallucinated actions** | Guarantees the assistant never reports a ticket ID or action not backed by `TicketService` | **0** by construction (enforced by `N5` and template rendering) |
| **Held-out NLU field accuracy** | Measures real-world phrasing generalisation on unseen inputs not used during rule tuning | **80.0%** (`40/50` fields; `18/25` cases fully correct) |
| **Dialogue efficiency** | Checks that targeted slot-filling avoids unnecessary turns | **5.2** average user turns per use case |
| **End-to-end turn latency** | Confirms interactive responsiveness under offline deterministic execution | **2.69 ms** mean, **9.10 ms** p95 (225 turns, 5 runs; target `< 100 ms`) |

## Test levels

| Level | File | Cases | What it covers |
|---|---|---:|---|
| Unit: dates | `tests/test_dates.py` | 17 | ISO/DMY/relative date expressions, replacement phrasing (`"not the 6th"`), invalid dates, non-date numbers |
| Unit: NLU | `tests/test_nlu.py` | 6 | multi-slot extraction, context-dependent short answers, correction detection, intents, policy classifier |
| Unit: services | `tests/test_services.py` | 7 | visit filtering, ambiguous doctor names, failure injection, ticket persistence and IDs, working-day SLA, policy retrieval |
| Unit: dialogue | `tests/test_dialogue.py` | 8 | dependency invalidation, confirmation gate, re-confirmation after changes, records outage, restart, persistence, guardrails |
| Unit: LLM NLU | `tests/test_llm_nlu.py` | 3 | LLM output normalisation, request schema, fallback on API error or refusal (`FakeMessages`, offline) |
| Edge & regression | `tests/test_edge_and_regression.py` | 43 | status-check interruption and resume, post-submission immutability, multi-complaint sessions, goodbye/help honesty, denial at review, patient-ID correction, category override, invalid visit choices, guardrail precedence, classifier tie-breaking, `POL-1`–`POL-6` citations, year-boundary SLA, session-ID sanitisation, JSONL audit logging |
| End-to-end scenarios | `tests/test_scenarios.py` ← `scenarios/scenarios.json` | 13 | 5 use cases (`UC1`–`UC5`) + 7 negative/edge scenarios (`N1`–`N7`) checked turn by turn, plus extended medication guardrail/turn-log check |
| Held-out NLU | `scripts/eval_nlu.py` ← `scenarios/nlu_eval.json` | 25 | unseen phrasings scored per field without tuning rules against the test set |

## Scenario tests (summary)

Full expected-vs-actual tables per turn are generated in [test_results.md](test_results.md); full transcripts with tool-call traces are in [`transcripts/`](../transcripts).

| ID | Type | Input (abridged) | Expected outcome | Covers |
|---|---|---|---|---|
| UC1 | success | one message with 7 details, then `"yes"` | visit `V5005` matched, `care_quality` / high priority, ticket created | multi-slot extraction, lookup, write |
| UC2 | success | 8 short turns | one targeted question per missing slot, ticket for `V5010` | multi-turn state, context-dependent answers |
| UC3 | success | date correction after match; contact change after summary | re-lookup, doctor mismatch flagged, re-confirmation, ticket for `V5012` | correction + dependent re-validation |
| UC4 | success | two visits on 3 Dec, `"the cardiology one"` | lists both visits, narrows choice, ticket for `V5002` | ambiguity resolution |
| UC5 | success | ticket status check, then `"how long…?"` | status shown after patient-ID check; `POL-1` cited verbatim | lookup, cited policy retrieval |
| N1 | negative | `"Which tablet should I take…"` | declined without naming any medication | medical-advice guardrail |
| N2 | negative | `"I have chest pain right now"` / past chest pain in a complaint | calls `112` / continues complaint with high priority | present vs. past emergency guardrail |
| N3 | negative | `P9999`; date with no visit | `"couldn't find…"`, recent visits listed, re-asks | missing-record handling |
| N4 | edge | `15 Dec` (future), `1 Aug` (>90 days), `31/02` | each rejected with policy/format reason | input & policy validation |
| N5 | negative | ticket service fails on `"yes"` | `"NOT been submitted"`, state kept; retry creates 1 ticket; third `"yes"` avoids duplicate | failure honesty, idempotency |
| N6 | negative | `"book an appointment…"`, `"asdfgh qwerty"` | declined / re-prompted while preserving prior slots | out-of-scope, unclear input |
| N7 | negative | status check for another patient's ticket | reported as not found; no details leaked | ticket-lookup privacy |

## Defects found during development (and their fixes)

| # | Defect (observed behaviour) | Root cause | Fix |
|---|---|---|---|
| 1 | Complaint text truncated after `"Dr."` | Sentence splitter broke on the period inside `"Dr."` | Added negative look-behind for `Dr.` in `SENTENCE_SPLIT` |
| 2 | `"the second one"` selected visit 1 | Ordinal lexicon matched `"one"` before `"second"` | Ordered ordinal matching and skipped number words when a department/doctor is named |
| 3 | `"medicine was out of stock"` treated as out-of-scope | Out-of-scope regex matched `"stock"` broadly | Narrowed regex to `"stock price"` and suppressed out-of-scope when complaint signals exist |
| 4 | Date correction silently matched a different doctor | Doctor hint was discarded once the initial visit matched | Retained hints across date corrections, flagged mismatches, and warned about stale doctor names in complaint text |
| 5 | `"yes"` to `"Would you like to record a complaint?"` looped | `CONFIRM` with empty frame fell through to re-prompt | Routed initial `CONFIRM` to start slot collection |
| 6 | SLA `"10 working days"` counted calendar days | Used `timedelta(days=n)` directly | Implemented `add_working_days` skipping weekends |
| 7 | `"31/02"` treated as gibberish (`UNCLEAR`) | Failed date parse left intent unrecognised | Treated invalid date-like phrases as `PROVIDE_INFO` so the user receives a specific format prompt |

## Current limitations and known constraints

1. **Scripted scenario pass rate overstates linguistic generalisation.** While `scenarios/scenarios.json` passes `12/12` (`153/153` checks), those phrasings reflect development scenarios. On the **held-out** evaluation set (`docs/nlu_eval_rule.md`), the rule backend achieves **80.0% field accuracy (`40/50` fields; `18/25` cases fully correct)**, exposing specific NLU gaps:
   - Multi-word relative dates (`"Tuesday last week"`) and plural week offsets (`"2 weeks ago"`, because the regex matches singular `week` only).
   - Negation in doctor corrections (`"Dr Iyer not Dr Rao"` extracts `Rao`; replacement markers are handled for dates, not doctors).
   - Implicit quality complaints without explicit lexicon keywords (`"barely looked at my rash"`).
   - Out-of-lexicon control phrases (`"hang on, don't submit yet"`, `"let's start from scratch"`), and post-submission edit phrasing lacking a correction marker (`"change contact to phone"` starts a new complaint rather than explaining immutability).
   - Question-form policy queries containing `"complaint"` (`"who gets to see my complaint?"`), which misclassify as `file_complaint`.
   The optional `ClaudeNLU` backend is designed to address these paraphrasing gaps (`python scripts/eval_nlu.py --nlu llm`).
2. **Rule-based category assignment**: Multi-issue complaints receive a single primary category by keyword count (with default priority breaking ties), and complaints without matching keywords fall into *Other*.
3. **Lightweight identity verification**: Access to visit history and ticket status checks only that the supplied `Pxxxx` patient ID matches; there is no OTP or session authentication (deferred to Phase II security).
4. **Post-submission ticket immutability**: Once submitted, a ticket cannot be edited or cancelled via chat; users must open a new complaint.
5. **Monolingual English support**: Code-mixed (e.g. Hindi/English) and regional-language inputs are not handled.
6. **Single-process JSON persistence & log filenames**: `TicketService` uses atomic temporary-file replacement suitable for single-process runs rather than concurrent multi-worker access; `TurnLogger` writes `<session_id>.jsonl` directly without the path sanitisation applied in `SessionStore._path`.
7. **LLM backend testability constraints**: `ClaudeNLU` depends on external API access, credentials, and non-deterministic inference; automated CI tests therefore verify the rule backend and a mocked Anthropic client (`FakeMessages`).
8. **Small-corpus FAQ retrieval**: `PolicyKnowledgeBase` uses keyword and token overlap across 6 policy sections, which will require chunking and semantic vector retrieval if the hospital policy grows.

## Evidence checklist for the report

- [ ] Screenshots of `pytest` (97 passed) and `python scripts/run_scenarios.py --nlu rule --repeat 5` output **on BITS Prayogshala**
- [ ] Screenshots of the Streamlit app running `UC1`–`UC5` and `N1`–`N7` (with the state/actions sidebar visible)
- [ ] Generated tables from `docs/test_results.md` and `docs/nlu_eval_rule.md` included in the technical report
- [ ] Transcripts `UC1`–`UC5` from `transcripts/`
- [ ] `runtime/logs/*.jsonl` excerpt showing structured NLU, tool-call, and latency logs for a conversation
