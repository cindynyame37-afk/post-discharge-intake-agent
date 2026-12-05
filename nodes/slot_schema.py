"""ATOMIC PROTOCOL: Pydantic schema check on the slot record.

Input: JSON string + condition. Output: dict with every slot (None if not filled).
Raises pydantic.ValidationError if the JSON does not fit the schema."""

from typing import Optional

from pydantic import BaseModel

class HFSlots(BaseModel):
    weight_gain_lb: Optional[float] = None
    weight_gain_days: Optional[int] = None
    breathless_at_rest: Optional[bool] = None
    leg_swelling: Optional[bool] = None
    chest_pain: Optional[bool] = None
    taking_water_pill: Optional[bool] = None


class COPDSlots(BaseModel):
    mmrc_grade: Optional[int] = None
    breathless_at_rest: Optional[bool] = None
    sputum_change: Optional[bool] = None
    fever: Optional[bool] = None
    rescue_inhaler_per_day: Optional[int] = None
    chest_pain: Optional[bool] = None


SCHEMAS = {"HF": HFSlots, "COPD": COPDSlots}


def validate_slots(raw_json, condition):
    """str (JSON) -> dict of slots. Raises ValidationError if the JSON does not fit."""
    return SCHEMAS[condition].model_validate_json(raw_json).model_dump()
