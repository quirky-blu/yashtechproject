import csv
import json
from datetime import datetime
from pathlib import Path

from core.utility.utils import send_llm_prompt
from core.profile.update_goals import generate_goal_plan


USER_DATA_DIR = Path(__file__).resolve().parents[2] / "user_data"


def _user_dir(username: str) -> Path:
    return USER_DATA_DIR / username


def _profile_path(username: str) -> Path:
    return _user_dir(username) / "profile.json"


def check_username(username: str) -> bool:
    return _user_dir(username).exists()


def load_profile(username: str):
    profile_path = _profile_path(username)
    if not profile_path.exists():
        return None
    with open(profile_path) as f:
        return json.load(f)


def authenticate_user(username: str, password: str) -> bool:
    profile = load_profile(username)
    if not profile:
        return False
    return profile.get("password") == password


def make_profile(username: str, email: str, password: str, goal_description: str):
    user_path = _user_dir(username)
    user_path.mkdir(parents=True, exist_ok=True)

    try:
        expanded_goals, plan_rows = generate_goal_plan(goal_description)
    except Exception as exc:
        print(f"[profile] make_profile fallback triggered: {exc}")
        expanded_goals = goal_description
        plan_rows = [{"topic": goal_description, "mastery": 0.0, "comments": "Just started"}]

    profile_data = {
        "username": username,
        "email": email,
        "password": password,
        "description": expanded_goals if expanded_goals else goal_description,
        "password_created_at": datetime.utcnow().isoformat() if password else None,
    }

    with open(user_path / "profile.json", "w") as f:
        json.dump(profile_data, f, indent=2)

    mastery_path = user_path / "mastery.csv"
    with open(mastery_path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["topic", "mastery", "comments"])
        for row in plan_rows:
            writer.writerow([row["topic"], row["mastery"], row["comments"]])

    history_path = user_path / "history.json"
    with open(history_path, "w") as f:
        json.dump({}, f)

    return profile_data


def save_password(username: str, password: str):
    profile = load_profile(username)
    if not profile:
        return False

    profile["password"] = password
    with open(_profile_path(username), "w") as f:
        json.dump(profile, f, indent=2)
    return True


def confirm_password(username: str, password: str, new_password: str) -> bool:
    profile = load_profile(username)
    if not profile:
        return False
    if str(profile.get("password", "")) != str(password):
        return False

    profile["password"] = new_password
    profile["password_created_at"] = None
    with open(_profile_path(username), "w") as f:
        json.dump(profile, f, indent=2)
    return True
