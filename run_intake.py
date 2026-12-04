"""Glue for the post-discharge intake agent (HF and COPD). Synthetic data only.

    python run_intake.py synthetic/hf_direct.json        # one case
    python run_intake.py synthetic/*.json                # all cases

Each node lives in its own module in nodes/. This file only calls them in order;
WORKFLOW.md describes the order, the inputs and outputs, the three-turn loop and
the routing rules in enough detail to regenerate this file.
"""

import json
import sys
from pathlib import Path

from nodes.checklists import load_checklist
from nodes.context_flags import flag_symptoms
from nodes.n2_condition_tag import tag_condition
from nodes.slot_schema import SCHEMAS, validate_slots  # noqa: F401 (re-exported for the tests)
from nodes.n3_slot_fill import fill_slots
from nodes.n4_completeness_gate import missing_slots, next_question
from nodes.n5_red_flags import hf_red_flags, copd_red_flags
from nodes.n6_understatement import understatement_flag
from nodes.n7_route import route
from nodes.deidentify import deidentify

HERE = Path(__file__).parent
MAX_TURNS = 3  # first message + up to two follow-up replies


def run_case(case):
    """case = {"case_id": str, "turns": [first message, reply 1, reply 2]}.
    Replies are the synthetic patient's answers, used in order."""
    turns = case["turns"]
    transcript = [("patient", turns[0])]
    condition = tag_condition(turns[0])
    if condition == "unclear":
        return {"case_id": case["case_id"], "condition": "unclear", "route": "coordinator_queue",
                "reason": "condition unclear", "slots": {}, "flags": [], "hedge_flag": False,
                "turns_used": 1, "transcript": transcript}

    checklist = load_checklist(condition)
    record, all_mentions, text_so_far = {}, [], ""
    for i in range(MAX_TURNS):
        message = turns[i] if i < len(turns) else ""
        if i > 0:
            transcript.append(("patient", message))
        text_so_far += " " + message
        mentions = flag_symptoms(message)
        all_mentions += mentions
        new = fill_slots(message, mentions, condition, checklist)
        record.update({k: v for k, v in new.items() if v is not None})
        missing = missing_slots(record, checklist)
        if not missing:
            break
        if i < MAX_TURNS - 1:
            transcript.append(("agent", next_question(missing, checklist)))

    flags = hf_red_flags(record) if condition == "HF" else copd_red_flags(record)
    missing = missing_slots(record, checklist)
    out = {
        "case_id": case["case_id"], "condition": condition, "slots": record, "flags": flags,
        "hedge_flag": understatement_flag(text_so_far, flags, all_mentions),
        "turns_used": len([t for t in transcript if t[0] == "patient"]), "transcript": transcript,
    }
    if missing and not flags:
        out["route"], out["reason"] = "coordinator_queue", f"3 turns, still missing {missing}"
    else:
        out["route"] = route(flags)
        if missing:
            out["reason"] = f"red flag fired; still missing {missing}"
    return out


def write_audit_log(result, path):
    """Route record + de-identified turns. Raw text stays out of the log."""
    entry = {k: v for k, v in result.items() if k != "transcript"}
    entry["transcript"] = [(who, deidentify(text)) for who, text in result["transcript"]]
    path.parent.mkdir(exist_ok=True)
    log = json.loads(path.read_text()) if path.exists() else []
    log.append(entry)
    path.write_text(json.dumps(log, indent=2))


def main(argv):
    if len(argv) < 2:
        print("usage: python run_intake.py synthetic/<case>.json [more cases]")
        return 1
    for p in argv[1:]:
        result = run_case(json.loads(Path(p).read_text()))
        write_audit_log(result, HERE / "outputs" / "audit_log.json")
        print(json.dumps({k: v for k, v in result.items() if k != "transcript"}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
