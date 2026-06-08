from typing import Optional

from fastapi import HTTPException, status

SPECIAL_ACTIVITY_LABELS = {
    "ADMIN_WORK": "Admin Work",
    "BENCH": "Bench",
    "HOLIDAY": "Holiday / PTO",
    "IDLE_TIME": "Idle Time",
    "MEETING_TIME": "Meeting Time",
    "TRAINING_TIME": "Training Time",
}


def normalize_activity_type(activity_type: Optional[str]) -> Optional[str]:
    if not activity_type:
        return None

    normalized = activity_type.strip().upper().replace(" ", "_")
    if normalized not in SPECIAL_ACTIVITY_LABELS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Invalid activity type. Allowed values: "
                + ", ".join(SPECIAL_ACTIVITY_LABELS.keys())
            ),
        )
    return normalized


def format_activity_label(activity_type: Optional[str]) -> Optional[str]:
    if not activity_type:
        return None

    normalized = activity_type.strip().upper().replace(" ", "_")
    return SPECIAL_ACTIVITY_LABELS.get(
        normalized, normalized.replace("_", " ").title()
    )
