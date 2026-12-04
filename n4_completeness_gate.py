"""N4 Completeness gate (disposable).

missing_slots: slot record + checklist -> list of required slots still empty (checklist order).
next_question: that list + checklist -> the question for the first missing slot, or None."""



def missing_slots(record, checklist):
    return [k for k, v in checklist["slots"].items() if v["required"] and record.get(k) is None]


def next_question(missing, checklist):
    return checklist["slots"][missing[0]]["question"] if missing else None
