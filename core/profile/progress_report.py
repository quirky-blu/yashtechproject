import csv
from pathlib import Path


USER_DATA_DIR = Path(__file__).resolve().parents[2] / "user_data"


def get_progress_report(username: str):
    mastery_path = USER_DATA_DIR / username / "mastery.csv"
    if not mastery_path.exists():
        return []

    with open(mastery_path, newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        rows = []
        for row in reader:
            topic = (row.get("topic") or "").strip()
            if not topic:
                continue
            try:
                mastery_value = float(row.get("mastery", 0) or 0)
            except (TypeError, ValueError):
                mastery_value = 0.0
            comments = (row.get("comments") or "No comment").strip() or "No comment"
            rows.append([topic, round(mastery_value, 3), comments])

    return rows
