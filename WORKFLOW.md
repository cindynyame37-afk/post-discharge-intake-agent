# WORKFLOW.md: how the glue calls the nodes

This file describes `run_intake.py` in enough detail for a coding agent to regenerate it. Each node lives in its own module in `nodes/`. The glue does not contain any clinical logic; it only calls the nodes in order, keeps the conversation, and decides the final route.

## Input and output of the whole workflow

- **Input:** one case file, JSON: `{"case_id": str, "turns": [first message, reply 1, reply 2]}`. The replies are the synthetic patient's answers to the follow-up questions, used in order. A missing reply is treated as an empty string.
- **Output:** one route record (dict), printed to the screen and appended to `outputs/audit_log.json`:
  `case_id`, `condition`, `slots`, `flags`, `hedge_flag`, `turns_used`, `route`, `reason` (only when slots are missing or the condition is unclear), and `transcript` (a list of `(speaker, text)` pairs, speaker `"patient"` or `"agent"`).

## Node order

| Step | Module | Function | Input | Output |
|---|---|---|---|---|
| 1 | `n2_condition_tag` | `tag_condition(text)` | first message | `"HF"`, `"COPD"` or `"unclear"` |
| 2 | `checklists` | `load_checklist(condition)` | `"HF"` or `"COPD"` | checklist dict: `slots` → `{required, question}` |
| 3 | `context_flags` (atomic: medspaCy ConText) | `flag_symptoms(message)` | one message | list of symptom mentions with negation and other flags |
| 4 | `n3_slot_fill` | `fill_slots(message, mentions, condition, checklist)` | message + mentions | dict of slots (None = not filled) |
| 4a | `slot_schema` (atomic: Pydantic) | `validate_slots(raw_json, condition)` | JSON string | checked dict; called inside step 4 on both the offline and Gemini paths |
| 5 | `n4_completeness_gate` | `missing_slots(record, checklist)`, `next_question(missing, checklist)` | slot record | list of empty required slots; the question for the first one |
| 6 | `n5_red_flags` | `hf_red_flags(record)` or `copd_red_flags(record)` | final slot record | list of fired flags |
| 7 | `n6_understatement` | `understatement_flag(all_text, flags, mentions)` | all patient text + flags + all mentions | True or False |
| 8 | `n7_route` | `route(flags)` | flags | `"nurse_now"` or `"coordinator_same_day"` |
| 9 | `deidentify` (atomic: Presidio) | `deidentify(text)` | each transcript line | text with identifiers replaced by tags |

## The three-turn loop

1. Run step 1 on the first message. If the result is `"unclear"`, stop at once and return route `"coordinator_queue"`, reason `"condition unclear"`, empty slots and flags, `turns_used` 1.
2. Otherwise load the checklist (step 2) and start with an empty slot record.
3. Repeat for turn `i` = 0, 1, 2 (`MAX_TURNS = 3`):
   - take message `i` (empty string if there is none); add it to the transcript as `"patient"` for `i > 0` (turn 0 is added at the start);
   - run steps 3 and 4 on **this message only**, and copy into the record only the slots that are not None (a later turn never erases an earlier answer);
   - run step 5. If nothing is missing, leave the loop;
   - if this is not the last turn, add `next_question(...)` to the transcript as `"agent"`.
4. After the loop, run step 6 with the HF or COPD rules, then step 7 on all patient text joined together with all mentions from every turn.

## Routing rules

- Condition unclear → `coordinator_queue` (from step 1).
- Required slots still missing after three turns **and** no red flag → `coordinator_queue`, reason `"3 turns, still missing [...]"`.
- Otherwise → `route(flags)`: any red flag → `nurse_now`, no red flag → `coordinator_same_day`. If slots are still missing but a flag fired, keep `nurse_now` and set reason `"red flag fired; still missing [...]"`.
- The hedge flag never changes the route. Every route ends with a person; the agent never closes a case.

## Audit log

Copy the route record without the transcript, then add the transcript with each line passed through step 9. Append the entry to the list in `outputs/audit_log.json` (create the folder and file if needed). `outputs/` is git-ignored. Raw patient text is never written to the log.

## Switches

- `USE_LLM=1` (environment variable): step 4 calls Gemini at temperature 0 with the checklist schema instead of the offline rules. Needs `GEMINI_API_KEY`; optional `GEMINI_MODEL` (default `gemini-3.8-flash`, pinned on December 4, 2026 because the alias `gemini-flash-latest` returned 404 NOT_FOUND). Never put a key in the code.
- Default (no `USE_LLM`): offline rules, no network, no key. GitHub Actions uses this mode.
