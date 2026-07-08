import csv
import json
import re
from pathlib import Path

from core.utility.utils import send_llm_prompt


USER_DATA_DIR = Path(__file__).resolve().parents[2] / "user_data"


def _profile_path(username: str) -> Path:
    return USER_DATA_DIR / username / "profile.json"


def _mastery_path(username: str) -> Path:
    return USER_DATA_DIR / username / "mastery.csv"


def _normalize_goal_text(value: str) -> str:
    return " ".join((value or "").split()).strip()


def _parse_goal_plan(raw_text: str):
    text = (raw_text or "").strip()
    if not text:
        return []

    text = re.sub(r"```(?:json)?", "", text).strip()
    try:
        parsed = json.loads(text)
        if isinstance(parsed, list):
            return parsed
    except json.JSONDecodeError:
        pass

    return []


def expand_goal_description(goal_description: str) -> str:
    system_prompt = "You are an educational assistant. Expand and detail a user's learning goal into a concise description with important keywords. Reply with at most 30 words."
    expanded = send_llm_prompt(
        user_prompt=f"User's learning goal: {goal_description}",
        system_prompt=system_prompt,
        temp=0.7,
    )
    return _normalize_goal_text(expanded or goal_description)


def generate_goal_plan(goal_description: str, count: int = 8):
    system_prompt = (
        "You are an educational assistant. Return ONLY valid JSON. "
        "Create a list of learning-goal items. Each item must be an object with fields: topic, mastery, comment. "
        "Use mastery values between 0.0 and 1.0.",
        "For each topic, include an initial mastery value based on the learner's stated level, mastery must be 0 if the user has not mentioned their level and a short comment such as 'just started', 'good grasp of this topic' depending on users level.",
        "if the user doesnt mention their knowledge level, assume they are a beginner and set mastery to 0.0 and comment to 'just started'."

    )
    user_prompt = (
        f"User's learning goal: {goal_description}. "
        f"Generate {count} concise and relevant learning topics. "
    )
    raw_plan = send_llm_prompt(user_prompt=user_prompt, system_prompt=system_prompt, temp=0.5)
    parsed_plan = _parse_goal_plan(raw_plan)

    if not parsed_plan:
        return expand_goal_description(goal_description), [{"topic": goal_description, "mastery": 0.0, "comment": "Just started"}]

    normalized_rows = []
    for item in parsed_plan[:count]:
        if not isinstance(item, dict):
            continue
        topic = _normalize_goal_text(str(item.get("topic") or item.get("goal") or ""))
        if not topic:
            continue
        try:
            mastery = float(item.get("mastery", 0.0))
        except (TypeError, ValueError):
            mastery = 0.0
        comment = _normalize_goal_text(str(item.get("comment") or item.get("comments") or "Just started")) or "Just started"
        normalized_rows.append({"topic": topic, "mastery": round(max(0.0, min(1.0, mastery)), 3), "comments": comment})

    if not normalized_rows:
        normalized_rows.append({"topic": goal_description, "mastery": 0.0, "comments": "Just started"})

    return expand_goal_description(goal_description), normalized_rows


def _load_mastery_rows(username: str):
    path = _mastery_path(username)
    if not path.exists():
        return []

    with open(path, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def _save_mastery_rows(username: str, rows):
    path = _mastery_path(username)
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["topic", "mastery", "comments"])
        writer.writeheader()
        writer.writerows(rows)


def update_goals(username: str, goal_text: str, mode: str = "replace"):
    profile_path = _profile_path(username)
    if not profile_path.exists():
        raise FileNotFoundError("User profile not found")

    goal_text = _normalize_goal_text(goal_text)
    if not goal_text:
        raise ValueError("Goal text cannot be empty")

    with open(profile_path, encoding="utf-8") as handle:
        profile = json.load(handle)

    expanded_description, plan_rows = generate_goal_plan(goal_text)

    if mode == "replace":
        profile["description"] = expanded_description
        _save_mastery_rows(username, [{"topic": row["topic"], "mastery": row["mastery"], "comments": row["comments"]} for row in plan_rows])
    elif mode == "append":
        existing_description = profile.get("description", "")
        if existing_description:
            if goal_text not in existing_description:
                profile["description"] = f"{existing_description}; {expanded_description}" if expanded_description else existing_description
        else:
            profile["description"] = expanded_description

        rows = _load_mastery_rows(username)
        existing_topics = {row.get("topic", "").strip().lower() for row in rows if row.get("topic")}
        for row in plan_rows:
            topic_key = row["topic"].strip().lower()
            if topic_key not in existing_topics:
                rows.append({"topic": row["topic"], "mastery": row["mastery"], "comments": row["comments"]})
                existing_topics.add(topic_key)
        _save_mastery_rows(username, rows)
    else:
        raise ValueError("Unsupported mode")

    with open(profile_path, "w", encoding="utf-8") as handle:
        json.dump(profile, handle, indent=2)

    return profile
