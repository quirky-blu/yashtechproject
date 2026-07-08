import json
import csv
from pathlib import Path
from core.utility.utils import send_llm_prompt


USER_DATA_DIR = Path(__file__).resolve().parents[2] / "user_data"


def update_history(username: str, mcq: dict, user_answer: str):
    history_path = USER_DATA_DIR / username / "history.json"
    
    with open(history_path) as f:
        history = json.load(f)

    q_number = len(history) + 1
    q_key = f"Q{q_number}"

    status = "correct" if user_answer.lower() == mcq["answer"].lower() else "incorrect"
    
    print(f"\n[USER PROGRESS] Question #{q_number}: {status.upper()}")
    print(f"  Topic: {mcq.get('topic', 'unknown')}")
    print(f"  User answered: '{user_answer}' | Correct answer: '{mcq['answer']}'")

    history[q_key] = {
        "question": mcq["question"],
        "options": mcq["options"],
        "hint": mcq.get("hint", ""),
        "answer": mcq["answer"],
        "topic": mcq.get("topic", "unknown"),
        "users_answer": user_answer,
        "status": status
    }

    with open(history_path, "w") as f:
        json.dump(history, f, indent=2)

    return status


def update_mastery(username: str, topic: str, status: str, mcq: dict):
    mastery_path = USER_DATA_DIR / username / "mastery.csv"

    rows = []
    topic_found = False

    with open(mastery_path) as f:
        reader = csv.DictReader(f)
        for row in reader:
            if row["topic"] == topic:
                topic_found = True
                current_mastery = float(row["mastery"])

                system_prompt = (
                    "You are an evaluator of a user's learning progress. "
                    "Return ONLY valid JSON with this exact schema: "
                    '{"new_mastery": 0.0, "new_comment": "..."}'
                )
                comment_prompt = f"""Topic: {topic}
Current mastery: {current_mastery:.2f}
Last attempt: {status}
Question: {mcq.get('question', 'N/A')}
Hint: {mcq.get('hint', 'N/A')}
Correct answer: {mcq.get('answer', 'N/A')}

Update the mastery score based on this attempt and produce a concise, objective comment.
The new mastery value must be between 0.0 and 1.0.
The comment should be a single sentence, no more than 20 words, and should not include advice or emotions.
Return ONLY valid JSON with the requested schema.
NEW MASTERY VALUE MUST NOT BE MORE THAN 0.1 INCREASE OR DECREASE FROM THE CURRENT MASTERY VALUE.
if the user gave wrong answer decrase the mastery depending on the difficulty of the question, harder question means lower decrease in mastery, easier question means higher decrease in mastery
if the user gave correct answer increase the mastery depending on the difficulty of the question, harder question means higher increase in mastery, easier question means lower increase in mastery
the comment should follow a pattern like this: "good progress in fractions, slightly struggled with improper fractions"
"""

                response_text = send_llm_prompt(
                    user_prompt=comment_prompt,
                    system_prompt=system_prompt,
                    temp=0.6
                )

                parsed_response = {}
                if isinstance(response_text, str):
                    try:
                        parsed_response = json.loads(response_text)
                    except json.JSONDecodeError:
                        parsed_response = {}
                elif isinstance(response_text, dict):
                    parsed_response = response_text

                new_mastery_value = parsed_response.get("new_mastery")
                new_comment_value = parsed_response.get("new_comment", f"Progress: {status}")

                if new_mastery_value is None:
                    print(f"[MASTERY UPDATE] No LLM mastery value returned for topic '{topic}'; no update performed.")
                    return

                try:
                    new_mastery_value = float(new_mastery_value)
                except (TypeError, ValueError):
                    print(f"[MASTERY UPDATE] Invalid LLM mastery value for topic '{topic}'; no update performed.")
                    return

                new_mastery_value = max(0.0, min(1.0, round(new_mastery_value, 2)))
                new_comment_value = str(new_comment_value).strip() or f"Progress: {status}"

                row["mastery"] = str(new_mastery_value)
                row["comments"] = new_comment_value

                print(f"[MASTERY UPDATE] Topic '{topic}': {current_mastery:.2f} → {new_mastery_value:.2f} | Status: {status}")
                print(f"  Progress Comment: {new_comment_value}")

            rows.append(row)

    if not topic_found:
        print(f"[MASTERY UPDATE] Topic '{topic}' not found; no update performed.")
        return

    with open(mastery_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["topic", "mastery", "comments"])
        writer.writeheader()
        writer.writerows(rows)
