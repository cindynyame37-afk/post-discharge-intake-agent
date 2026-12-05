"""Data asset loader: condition checklists in data/ (they sit on the edges of the diagram, not inside a node).

Input: "HF" or "COPD". Output: dict with a "slots" mapping (slot name -> required, question)."""

import json
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"

def load_checklist(condition):
    name = {"HF": "checklist_hf.json", "COPD": "checklist_copd.json"}[condition]
    return json.loads((DATA / name).read_text())
