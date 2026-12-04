"""N6 Understatement flag (disposable). Marks the record; never changes the route.

Input: all patient text so far + fired flags + ConText mentions.
Output: True only if the wording is hedged AND at least one red flag fired."""



HEDGE_WORDS = ["a little", "a bit", "kind of", "kinda", "sort of", "not too bad", "probably nothing",
               "just", "slightly", "manageable", "nothing major", "don't want to bother", "i guess"]


def understatement_flag(all_text, flags, mentions):
    t = all_text.lower()
    hedged = any(h in t for h in HEDGE_WORDS) or any(m["is_uncertain"] for m in mentions)
    return bool(hedged and flags)  # hedged wording on a message that still fired a red flag
