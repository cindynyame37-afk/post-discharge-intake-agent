"""ATOMIC PROTOCOL: medspaCy ConText symptom flags.

Input: one patient message (str). Output: list[dict], one per symptom mention, with
text, label, sentence, is_negated, is_uncertain, is_historical, is_hypothetical, is_family."""

import sys

SYMPTOM_TERMS = {
    "chest pain": "chest_pain", "chest tightness": "chest_pain",
    "shortness of breath": "breathless", "short of breath": "breathless",
    "breathless": "breathless", "winded": "breathless",
    "swelling": "leg_swelling", "swollen": "leg_swelling",
    "fever": "fever", "chills": "fever",
    "phlegm": "sputum_change", "sputum": "sputum_change", "mucus": "sputum_change",
}

_nlp = None  # built once, on first use


def get_nlp():
    """Build the medspaCy pipeline once and reuse it."""
    global _nlp
    if _nlp is None:
        from loguru import logger  # PyRuSH (inside medspaCy) logs every token at DEBUG
        logger.remove()
        logger.add(sys.stderr, level="WARNING")
        import medspacy
        from medspacy.ner import TargetRule
        _nlp = medspacy.load()
        matcher = _nlp.get_pipe("medspacy_target_matcher")
        matcher.add([TargetRule(term, label) for term, label in SYMPTOM_TERMS.items()])
    return _nlp


def flag_symptoms(message):
    if not isinstance(message, str):
        raise TypeError("message must be a string")
    doc = get_nlp()(message)
    out = []
    for ent in doc.ents:
        out.append({
            "text": ent.text.lower(),
            "label": ent.label_,
            "sentence": ent.sent.text.lower(),
            "is_negated": ent._.is_negated,
            "is_uncertain": ent._.is_uncertain,
            "is_historical": ent._.is_historical,
            "is_hypothetical": ent._.is_hypothetical,
            "is_family": ent._.is_family,
        })
    return out
