"""Run every synthetic case twice, offline rules vs Gemini, and compare.

    python compare_slot_fill.py            # needs GEMINI_API_KEY in the environment

Prints one row per case and saves outputs/slot_fill_comparison.json (git-ignored).
Synthetic data only. Writes nothing to the audit log.
"""

import json
import os
from pathlib import Path

import run_intake as w

HERE = Path(__file__).parent


def run(case, use_llm):
    if use_llm:
        os.environ["USE_LLM"] = "1"
    else:
        os.environ.pop("USE_LLM", None)
    try:
        r = w.run_case(case)
        return {"route": r["route"], "flags": r["flags"], "slots": r["slots"], "turns_used": r["turns_used"]}
    except Exception as e:  # record a failed call instead of stopping the whole run
        return {"route": "ERROR", "flags": [], "slots": {}, "turns_used": None, "error": f"{type(e).__name__}: {e}"}


def main():
    rows = []
    for p in sorted((HERE / "synthetic").glob("*.json")):
        case = json.loads(p.read_text())
        off, llm = run(case, False), run(case, True)
        slot_diffs = sorted(k for k in set(off["slots"]) | set(llm["slots"])
                            if off["slots"].get(k) != llm["slots"].get(k))
        rows.append({"case_id": case["case_id"], "offline": off, "gemini": llm,
                     "same_route": "error" not in llm and off["route"] == llm["route"],
                     "same_flags": "error" not in llm and sorted(off["flags"]) == sorted(llm["flags"]),
                     "slots_that_differ": slot_diffs})
    os.environ.pop("USE_LLM", None)

    print(f"{'case':18} {'offline route':22} {'gemini route':22} same flags  slots that differ")
    for r in rows:
        print(f"{r['case_id']:18} {r['offline']['route']:22} {r['gemini']['route']:22} "
              f"{str(r['same_flags']):10}  {', '.join(r['slots_that_differ']) or '-'}")
        if "error" in r["gemini"]:
            print("    gemini error:", r["gemini"]["error"][:200])
    n = len(rows)
    print(f"\nSame route: {sum(r['same_route'] for r in rows)}/{n}   Same flags: {sum(r['same_flags'] for r in rows)}/{n}")
    print("Model:", os.environ.get("GEMINI_MODEL", "gemini-flash-latest"))

    out = HERE / "outputs" / "slot_fill_comparison.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(rows, indent=2))
    print("Saved", out)


if __name__ == "__main__":
    main()
