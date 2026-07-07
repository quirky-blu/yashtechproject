import csv
import json
from pathlib import Path
from core.utility.utils import send_llm_prompt

USER_DATA_DIR = Path(__file__).resolve().parents[2] / "user_data"


def fetch_user_profile(username: str) -> dict:
    with open(USER_DATA_DIR / username / "profile.json", encoding="utf-8") as f:
        return json.load(f)


def fetch_user_mastery(username: str) -> list:
    mastery_data = []
    with open(USER_DATA_DIR / username / "mastery.csv", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            mastery_data.append(row)
    return mastery_data


def fetch_user_history(username: str) -> dict:
    with open(USER_DATA_DIR / username / "history.json", encoding="utf-8") as f:
        return json.load(f)


def _parse_suggestion_response(response: str) -> dict:
    default_suggestion = {
        "reasoning": "Needs review",
        "topic": "general",
        "keywords": "general",
    }

    if not response:
        return default_suggestion

    if isinstance(response, dict):
        return {
            "reasoning": str(response.get("reasoning", default_suggestion["reasoning"]))[:80],
            "topic": str(response.get("topic", default_suggestion["topic"])).strip() or default_suggestion["topic"],
            "keywords": str(response.get("keywords", default_suggestion["keywords"])).strip() or default_suggestion["keywords"],
        }

    text = str(response).strip()
    if text.startswith("```"):
        text = text.strip("`").strip()
        if text.lower().startswith("json"):
            text = text[4:].strip()

    start = text.find("{")
    end = text.rfind("}") + 1
    if start != -1 and end > start:
        text = text[start:end]

    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        return default_suggestion

    if isinstance(parsed, dict):
        return {
            "reasoning": str(parsed.get("reasoning", default_suggestion["reasoning"]))[:80],
            "topic": str(parsed.get("topic", default_suggestion["topic"])).strip() or default_suggestion["topic"],
            "keywords": str(parsed.get("keywords", default_suggestion["keywords"])).strip() or default_suggestion["keywords"],
        }

    return default_suggestion


def get_next_question_context(username: str) -> dict:
    profile = fetch_user_profile(username)
    mastery = fetch_user_mastery(username)
    history = fetch_user_history(username)

    last_topic = None
    if history:
        last_q_key = max(history.keys(), key=lambda x: int(x[1:]))
        last_topic = history[last_q_key].get("topic")

    system_prompt = (
        """You are an educational content expert. Return ONLY valid JSON with this exact schema: "
        {"reasoning":"...","topic":"...","keywords":"..."},
        The reasoning must be at most 10 words.,
        focus on topics with lower mastery scores and avoid repeating the last topic if it was recent. focus most on 0 mastery topics"""
    )
    topics_info = ", ".join([f"{item['topic']} (mastery: {item['mastery']})" for item in mastery])

    prompt = f"""User description: {profile['description']}
Topics and mastery: {topics_info}
Last topic covered: {last_topic if last_topic else 'None'}

Choose the next topic that needs improvement, avoid repeating '{last_topic}' if it was recent, and suggest 2-3 keywords for question generation.
Return ONLY valid JSON with the requested schema.
try to focus on topics with lower mastery scores and provide concise reasoning for the choice.
"""

    response = send_llm_prompt(
        user_prompt=prompt,
        system_prompt=system_prompt,
        temp=0.6,
    )

    suggestion = _parse_suggestion_response(response)
    suggestion_text = (
        f"Topic: {suggestion['topic']}; Reasoning: {suggestion['reasoning']}; "
        f"Keywords: {suggestion['keywords']}"
    )

    print(f"\n[MEMORY FETCHER] Keywords & Topic Suggestion:\n{json.dumps(suggestion, ensure_ascii=False)}")

    return {
        "profile": profile,
        "mastery": mastery,
        "history": history,
        "topic_suggestion": suggestion,
        "topic_suggestion_text": suggestion_text,
        "last_topic": last_topic,
    }
