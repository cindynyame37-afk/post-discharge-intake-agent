# post-discharge-intake-agent

[![tests](https://github.com/cindynyame37-afk/post-discharge-intake-agent/actions/workflows/tests.yml/badge.svg)](https://github.com/cindynyame37-afk/post-discharge-intake-agent/actions/workflows/tests.yml)

An adaptive checklist intake agent for messages from heart failure (HF) and COPD patients after hospital discharge. It reads the patient's message, fills a condition-specific checklist, asks one follow-up question at a time (up to three turns) until the checklist is complete, applies red-flag rules, and routes every case to a person: `nurse_now`, `coordinator_same_day`, or the coordinator queue. It never calls a patient or places an order.

**Status: final version for EPID 695/895 (December 2026).** Runs end to end on synthetic data only. Not for use with real patients.

## Run it

```bash
pip install -r requirements.txt
python run_intake.py synthetic/hf_understated.json      # one case
python run_intake.py synthetic/*.json                   # all synthetic cases
pytest -v                                               # all unit tests
```

In Google Colab, upload the repository folder, `%cd` into it, and put `!` in front of each command.

Each run prints the route record and appends it to `outputs/audit_log.json` (git-ignored), with the transcript de-identified by Presidio.

Expected test result: **41 passed, 7 xfailed**.

## How it is built

`run_intake.py` is only the glue: it calls one module per node, in order. [WORKFLOW.md](WORKFLOW.md) describes the node order, each node's inputs and outputs, the three-turn loop and the routing rules in enough detail to regenerate the glue.

## How it works

```mermaid
flowchart TB
    patient(["Patient<br/>(a synthetic case file in this prototype)"]):::person
    checklist_hf[("checklist_hf.json")]:::data
    checklist_copd[("checklist_copd.json")]:::data
    n2_condition_tag["<i>Disposable component</i><br/><b>Condition tag</b><br/>Sets HF, COPD or unclear from keywords in the first message"]:::disposable
    condition_check{"Glue rule<br/>condition is HF or COPD, or unclear"}:::decision
    context_flags["<i>Atomic protocol</i><br/><b>Context flags</b><br/>medspaCy ConText marks each symptom mention as present, denied, uncertain, historical, hypothetical or family"]:::atomic
    n3_slot_fill["<i>Disposable component</i><br/><b>Slot fill</b><br/>Fills checklist slots from this message, with offline rules or Google Gemini; unsure answers stay empty"]:::disposable
    slot_schema["<i>Atomic protocol</i><br/><b>Slot schema</b><br/>Pydantic checks the slot record against the checklist schema"]:::atomic
    n4_completeness_gate["<i>Disposable component</i><br/><b>Completeness gate</b><br/>Lists empty required slots and picks the question for the first one"]:::disposable
    slots_check{"Glue rule<br/>slots missing and turns left, or complete or 3 turns used"}:::decision
    n5_red_flags["<i>Disposable component</i><br/><b>Red flags</b><br/>Applies HF rules (AHA warning signs) or COPD rules (provisional thresholds)"]:::disposable
    n6_understatement["<i>Disposable component</i><br/><b>Understatement</b><br/>Marks hedged wording on a case that fired a red flag; never changes the route"]:::disposable
    route_check{"Glue rule<br/>slots still missing and no red flag, or not"}:::decision
    n7_route["<i>Disposable component</i><br/><b>Route</b><br/>Sends any red flag to nurse_now, otherwise coordinator_same_day"]:::disposable
    staff(["Nurse or care coordinator"]):::person
    deidentify["<i>Atomic protocol</i><br/><b>Deidentify</b><br/>Microsoft Presidio replaces identifiers in each transcript line"]:::atomic
    audit_log[/"audit_log.json"/]:::data

    patient -- "first message (str)" --> n2_condition_tag
    n2_condition_tag -- "condition (str)" --> condition_check
    condition_check -- "unclear · coordinator_queue record (dict)" --> staff
    condition_check -- "unclear · transcript (list)" --> deidentify
    condition_check -- "HF or COPD · first message (str)" --> context_flags
    context_flags -- "symptom mentions (list[dict])" --> n3_slot_fill
    checklist_hf -- "HF checklist (dict)" --> n3_slot_fill
    checklist_copd -- "COPD checklist (dict)" --> n3_slot_fill
    n3_slot_fill -- "slot values (JSON str)" --> slot_schema
    slot_schema -- "checked slot record (dict)" --> n4_completeness_gate
    n4_completeness_gate -- "missing slots (list[str]) and next question (str)" --> slots_check
    slots_check -- "missing, turns left · follow-up question (str)" --> patient
    patient -- "reply (str)" --> context_flags
    slots_check -- "complete or 3 turns used · slot record (dict)" --> n5_red_flags
    n5_red_flags -- "fired flags (list[str])" --> n6_understatement
    n6_understatement -- "flags (list[str]) and hedge flag (bool)" --> route_check
    route_check -- "missing, no flag · coordinator_queue record (dict)" --> staff
    route_check -- "missing, no flag · transcript (list)" --> deidentify
    route_check -- "otherwise · flags (list[str])" --> n7_route
    n7_route -- "route record: nurse_now or coordinator_same_day (dict)" --> staff
    n7_route -- "transcript (list)" --> deidentify
    deidentify -- "de-identified entry (dict)" --> audit_log

    classDef atomic fill:#1F3A5F,stroke:#1F3A5F,color:#FFFFFF
    classDef disposable fill:#DCE9F5,stroke:#5B9BD5,color:#1F3A5F
    classDef untyped fill:#FFFFFF,stroke:#6B7280,color:#1F2937
    classDef data fill:#F3F4F6,stroke:#6B7280,color:#1F2937
    classDef person fill:#FFFFFF,stroke:#1F3A5F,color:#1F3A5F
    classDef decision fill:#FFFFFF,stroke:#1F3A5F,color:#1F3A5F
    classDef stop fill:#FDECEC,stroke:#B42318,color:#7A271A
```

| Module in `nodes/` | Node | Type | What it does |
|---|---|---|---|
| `context_flags.py` | ConText (medspaCy 1.3.1) | Atomic protocol | Flags each symptom as present, denied, uncertain, historical, hypothetical or family |
| `n2_condition_tag.py` | N2 Condition tag | Disposable | Keyword list sets HF, COPD or unclear; unclear goes to a person |
| `n3_slot_fill.py` | N3 Slot fill | Disposable | Fills checklist slots (offline rules, or Gemini at temperature 0); unsure answers stay empty |
| `slot_schema.py` | Pydantic 2.13.5 | Atomic protocol | Checks the slot record against the checklist schema before it is used |
| `n4_completeness_gate.py` | N4 Completeness gate | Disposable | Lists empty required slots and picks one question |
| `n5_red_flags.py` | N5a HF / N5b COPD red flags | Disposable | HF: AHA warning signs. COPD: **provisional** (see below) |
| `n6_understatement.py` | N6 Understatement flag | Disposable | Marks hedged wording on a case that fired a red flag; does not re-route |
| `n7_route.py` | N7 Route | Disposable | Any red flag goes to `nurse_now`, otherwise `coordinator_same_day` |
| `deidentify.py` | Presidio 2.2.366 | Atomic protocol | De-identifies the transcript only when it leaves the care team (audit log) |
| `checklists.py` | Data asset loader | | Reads `data/checklist_hf.json` and `data/checklist_copd.json` |

### Red-flag thresholds

- **HF** rules follow the AHA heart failure warning signs: weight gain of 3 lb in a day or 5 lb in a week, breathless at rest, new swelling, chest pain, not taking the water pill.
- **COPD rules are provisional.** Breathless at rest, mMRC grade 4, sputum change with fever, rescue inhaler 4 or more times a day, and chest pain are my own working thresholds. They are not taken from GOLD or any other guideline and must be checked against a cited source before any real use. The same label is in `nodes/n5_red_flags.py`.

## Slot fill: offline rules vs Gemini

Slot fill uses an offline rule-based stand-in by default, so the tests and GitHub Actions need no API key. To use Gemini instead, set `USE_LLM=1` and `GEMINI_API_KEY` (and optionally `GEMINI_MODEL`) as environment variables. Never put a key in the code or the repository.

The default model is pinned to `gemini-3.8-flash`. The earlier default, the alias `gemini-flash-latest`, returned `404 NOT_FOUND` on December 4, 2026, which broke the Gemini path without any change to my code.

**Comparison on the synthetic cases** (`python compare_slot_fill.py`, one run on December 4, 2026, Google Colab, model `gemini-3.8-flash`, temperature 0):

| Case | Offline route | Gemini route | Difference |
|---|---|---|---|
| copd_direct | nurse_now | nurse_now | none |
| copd_understated | nurse_now | nurse_now | Gemini left `fever` and `rescue_inhaler_per_day` empty, so 2 of 4 red flags did not fire (`sputum_change_with_fever`, `rescue_inhaler_4_plus_per_day`) |
| copd_no_reply | coordinator_queue | coordinator_queue | none |
| hf_direct | nurse_now | nurse_now | none |
| hf_understated | nurse_now | nurse_now | none |
| hf_routine | coordinator_same_day | coordinator_queue | Gemini left `weight_gain_days` empty for "My weight is the same", so the case stayed incomplete after 3 turns |
| unclear | coordinator_queue | coordinator_queue | none (stopped before slot fill) |

Same route in 6 of 7 cases; same red flags in 6 of 7.

What I take from it:

- **Hedged wording removed red-flag information on the Gemini path.** In `copd_understated`, "Kind of a fever" and "6 times a day I guess" were left empty, following my prompt rule that a hedged answer is null. The route was still `nurse_now` only because two other flags fired. A case where the hedged items were the only red flags would have been under-triaged. This is the same understatement problem the matched pairs were built to test, and it argues for treating hedged answers as "ask again" rather than "empty".
- **The other difference went the safe way.** In `hf_routine`, the offline rules turn "My weight is the same" into 0 lb over 1 day, which is an assumption. Gemini did not assume, so the case went to a person.
- **Limits:** one run only, so I cannot separate a real difference from run-to-run variation; 7 synthetic cases written by me; no clinician reference standard. The offline mode stays the default and is what GitHub Actions tests.

## Files

| File | What it is |
|---|---|
| `run_intake.py` | Glue: calls the nodes in order (see WORKFLOW.md) |
| `nodes/` | One module per node |
| `WORKFLOW.md` | Plain-text specification of the glue |
| `data/checklist_hf.json`, `data/checklist_copd.json` | Checklist slots and the question asked for each |
| `synthetic/*.json` | Invented cases, including matched direct vs understated pairs |
| `test_workflow.py` | Unit tests for every node plus end-to-end runs |
| `test_medspacy_context.py` | Unit tests for the medspaCy ConText atomic protocol |

## Known limitations

### ConText (symptom flags)

These are marked `xfail(strict=True)`, so the suite fails loudly if a future medspaCy release changes the behavior:

- "No improvement in my shortness of breath" is read as a denied symptom. In the full workflow it therefore misses the breathless-at-rest red flag (`test_workflow.py`, xfail).
- "Not only chest pain..." is read as a denied symptom.
- "Chest pain? No." is not read as denied, because the two sentences are split.
- "I'm not sure if..." is read as negated instead of uncertain.
- "I might have some swelling" is not read as uncertain.

ConText input is one message (`str`); output is one dict per symptom mention with `text`, `label`, `is_negated`, `is_uncertain`, `is_historical`, `is_hypothetical`, `is_family` (empty list if no symptom terms are found). Tested with medspacy 1.3.1, spacy 3.8.16, pytest 8.3.4, Python 3.13. Expected result for `test_medspacy_context.py` alone: 15 passed, 6 xfailed.

### Rest of the workflow

- The offline slot fill marks a sputum change for any mention of phlegm.
- Lay wording that is not in the symptom term list is missed.
- The hedge flag only marks a case that already fired a red flag.
- The COPD red-flag thresholds are provisional: they are my own working rules, not taken from GOLD or any other guideline, and must be checked against a cited source before any real use (see "Red-flag thresholds" above).
- Presidio over-redacts in the audit log: "COPD" can become `<ORGANIZATION>` and "since yesterday" becomes `<DATE_TIME>`, which loses clinical meaning.
- On the Gemini path the raw message is sent to Google before any de-identification.
- On the Gemini path, hedged answers are left empty, which can remove red flags (see the comparison above).
- Accuracy on realistic messages has not been measured: there is no reference set labeled by a clinician.

## Data

All test messages are invented. No patient data is used anywhere in this repository.
