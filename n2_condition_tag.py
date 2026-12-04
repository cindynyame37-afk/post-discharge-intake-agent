"""N2 Condition tag (disposable).

Input: first patient message (str). Output: "HF", "COPD" or "unclear".
A tie or no keywords gives "unclear", which the glue routes to a person."""



HF_WORDS = ["heart failure", "water pill", "lasix", "furosemide", "weight", "ankles", "swelling", "swollen"]
COPD_WORDS = ["copd", "inhaler", "puffer", "phlegm", "sputum", "mucus", "oxygen", "nebulizer"]


def tag_condition(text):
    t = text.lower()
    hf = sum(w in t for w in HF_WORDS)
    copd = sum(w in t for w in COPD_WORDS)
    if hf > copd:
        return "HF"
    if copd > hf:
        return "COPD"
    return "unclear"  # tie or no keywords: a person decides
