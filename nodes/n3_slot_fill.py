"""N3 Slot fill (disposable).

Input: one message + its ConText flags + condition + checklist.
Output: dict of slots, always checked by Pydantic (slot_schema) before it is returned.
Offline rules by default; Gemini when the environment variable USE_LLM=1.
An unsure answer stays None so the completeness gate asks again."""

import json
import os
import re

from nodes.slot_schema import SCHEMAS, validate_slots

REST_WORDS = ["at rest", "sitting", "lying", "in bed", "at night", "resting", "doing nothing"]
NUMBER_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7}


def _num(s):
    return float(NUMBER_WORDS.get(s, s))


def fill_slots_offline(text, mentions, condition):
    """Rule-based stand-in for the LLM. Leaves a slot as None when unsure."""
    t = text.lower()
    slots = {}

    # Yes/no symptom slots come from ConText: present -> True, denied -> False,
    # uncertain/hypothetical/family/historical -> leave missing so the gate asks.
    for m in mentions:
        if m["is_uncertain"] or m["is_hypothetical"] or m["is_family"] or m["is_historical"]:
            continue
        value = not m["is_negated"]
        if m["label"] == "breathless":
            if any(w in m["sentence"] for w in REST_WORDS):
                slots["breathless_at_rest"] = value
            elif m["is_negated"]:
                slots["breathless_at_rest"] = False
        else:
            slots[m["label"]] = value

    # Weight change (HF): "gained 4 pounds", "up 3 lbs", "weight is the same"
    w = re.search(r"(gained|gain|up|put on)\D{0,15}?(\d+(?:\.\d+)?|one|two|three|four|five|six|seven)\s*(?:lb|lbs|pound)", t)
    if w:
        slots["weight_gain_lb"] = _num(w.group(2))
    elif re.search(r"weight (is|has been|stayed) (the same|stable|steady)|no weight gain|haven't gained", t):
        slots["weight_gain_lb"] = 0.0
        slots["weight_gain_days"] = 1
    d = re.search(r"(?:in|over|since)\s+(?:the\s+(?:last|past)\s+)?(\d+|one|two|three|four|five|six|seven)\s+days?", t)
    if d:
        slots["weight_gain_days"] = int(_num(d.group(1)))
    elif re.search(r"since yesterday|overnight|in a day|today", t) and "weight_gain_lb" in slots:
        slots.setdefault("weight_gain_days", 1)
    elif re.search(r"this week|in a week|over the week", t) and "weight_gain_lb" in slots:
        slots.setdefault("weight_gain_days", 7)

    # Water pill (HF)
    if re.search(r"water pill|lasix|furosemide|diuretic", t):
        stopped = re.search(r"ran out|stopped|missed|skipp|forgot|not taking|haven't taken", t)
        slots["taking_water_pill"] = not stopped

    # mMRC grade (COPD): a bare digit 0-4 as a reply, or "grade 3"
    g = re.search(r"(?:grade|number|it's|its|i'm a|i am a)?\s*\b([0-4])\b(?!\s*(?:times|puffs|days|lb|pounds))", t)
    if condition == "COPD" and g:
        slots["mmrc_grade"] = int(g.group(1))

    # Rescue inhaler uses per day (COPD)
    r = re.search(r"(\d+|one|two|three|four|five|six|seven)\s+(?:times|puffs)", t)
    if r and re.search(r"inhaler|puffer|albuterol|rescue", t):
        slots["rescue_inhaler_per_day"] = int(_num(r.group(1)))

    keep = SCHEMAS[condition].model_fields.keys()
    return json.dumps({k: v for k, v in slots.items() if k in keep})


def fill_slots_llm(text, condition, checklist):
    """Gemini, temperature 0, JSON output in the checklist schema.
    Needs GEMINI_API_KEY in the environment. Never put the key in the code or repo."""
    from google import genai  # library: google-genai
    client = genai.Client()
    prompt = (
        "You fill a post-discharge intake checklist from a patient's message.\n"
        "Return JSON with only these keys. Use null for anything the message does not clearly say.\n"
        "Do not guess. A hedged or unsure answer is null.\n\n"
        f"Checklist: {json.dumps({k: v['question'] for k, v in checklist['slots'].items()})}\n\n"
        f"Message: {text}"
    )
    resp = client.models.generate_content(
        model=os.environ.get("GEMINI_MODEL", "gemini-flash-latest"),
        contents=prompt,
        config={"temperature": 0, "response_mime_type": "application/json",
                "response_schema": SCHEMAS[condition]},
    )
    return resp.text


def fill_slots(text, mentions, condition, checklist):
    if os.environ.get("USE_LLM") == "1":
        raw = fill_slots_llm(text, condition, checklist)
    else:
        raw = fill_slots_offline(text, mentions, condition)
    return validate_slots(raw, condition)  # Pydantic check on either path
