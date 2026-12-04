"""N5a HF red-flag rules and N5b COPD red-flag rules (disposable).

Input: slot record (dict). Output: list[str] of fired flags (empty list = no flag).
HF rules follow the AHA heart failure warning signs.
COPD rules are PROVISIONAL: my own thresholds, not yet cited to GOLD or any guideline."""



def hf_red_flags(r):
    flags = []
    gain, days = r.get("weight_gain_lb"), r.get("weight_gain_days")
    if gain is not None and days is not None:
        if (days <= 1 and gain >= 3) or (days <= 7 and gain >= 5):
            flags.append("rapid_weight_gain")
    if r.get("breathless_at_rest"):
        flags.append("breathless_at_rest")
    if r.get("leg_swelling"):
        flags.append("new_or_worse_swelling")
    if r.get("chest_pain"):
        flags.append("chest_pain")
    if r.get("taking_water_pill") is False:
        flags.append("not_taking_water_pill")
    return flags


def copd_red_flags(r):
    # PROVISIONAL: these COPD thresholds are my own working rules, not taken from GOLD or
    # any other guideline. They must be checked against a cited source before any real use.
    flags = []
    if r.get("breathless_at_rest"):
        flags.append("breathless_at_rest")
    if (r.get("mmrc_grade") or 0) >= 4:
        flags.append("mmrc_grade_4")
    if r.get("sputum_change") and r.get("fever"):
        flags.append("sputum_change_with_fever")
    if (r.get("rescue_inhaler_per_day") or 0) >= 4:
        flags.append("rescue_inhaler_4_plus_per_day")
    if r.get("chest_pain"):
        flags.append("chest_pain")
    return flags
