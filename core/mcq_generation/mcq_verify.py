import json
from pathlib import Path

from core.utility.utils import send_llm_prompt


NO_CHANGES_TOKEN = "NO_CHANGES"


def _parse_verify_response(response: str) -> dict:
    if not response:
        return {}

    text = str(response).strip()

    if text == NO_CHANGES_TOKEN:
        return {}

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
        return {}

    if isinstance(parsed, dict):
        return parsed

    return {}


def verify_mcq(mcq: dict) -> dict:
    print("Verifying MCQ....")
    question = mcq.get("question", "")
    options = mcq.get("options", {})
    hint = mcq.get("hint", "")
    answer = mcq.get("answer", "a")

    system_prompt = f"""You are an MCQ fact-checker. You are given a question, 4 options, a hint, and the marked correct answer.

Check ONLY for factual correctness. There are exactly 3 possible cases:

CASE 1 - Everything is correct (question, all options, and the marked answer are accurate):
Reply with exactly this token and nothing else:
{NO_CHANGES_TOKEN}

CASE 2 - one of the options is factually correct, but the WRONG option was marked as the answer:
Reply with ONLY:
{{"answer": "a/b/c/d"}} ONLY 1 LETTER, the letter of the option that is actually correct.
DO THINK OF THE MATHEMATICAL RESULT IF ANY
(the letter of the option that is actually correct)

CASE 3 - The marked answer's option text itself is factually wrong or nonsensical, and no
ne of the other options are correct either:
Reply with ONLY:
{{"a/b/c/d": "corrected option text", "answer": "a/b/c/d"}} only one option's text should be corrected, and the "answer" key should indicate the letter of the corrected option.
(replace ONLY the one option that should be correct, with new factually correct text, and mark it as the answer. Do not touch the other 3 options.)

In ANY case, if the hint is unclear, misleading, or unhelpful, you may ALSO include a "hint" key with a corrected hint, e.g.:
{{"answer": "b", "hint": "corrected hint text"}}

Rules:
- IT IS NOT EXPECTED THAT EVERY MCQ NEEDS CORRECTION. If everything is correct, reply with the token {NO_CHANGES_TOKEN} and nothing else.
- Return ONLY the token or the JSON object, nothing else.
- Never change more than one option's text.
- Never change the question text.
- Only include keys that need correction (except in Case 3, where both the option letter and "answer" must be present together).
"""

    user_prompt = f"""Question: {question}

Options:
a) {options.get('a', '')}
b) {options.get('b', '')}
c) {options.get('c', '')}
d) {options.get('d', '')}

Marked Answer: {answer}
Hint: {hint}
"""

    response = send_llm_prompt(
        user_prompt=user_prompt,
        system_prompt=system_prompt,
        temp=0.2,
        model="llama-3.3-70b-versatile"
    )

    correction = _parse_verify_response(response)

    if not correction:
        return mcq

    corrected_mcq = dict(mcq)
    corrected_mcq["options"] = dict(options)

    if "hint" in correction:
        corrected_mcq["hint"] = correction["hint"]

    option_letter = next((k for k in ("a", "b", "c", "d") if k in correction), None)

    if option_letter:
        corrected_mcq["options"][option_letter] = correction[option_letter]
        corrected_mcq["answer"] = correction.get("answer", option_letter)
    elif "answer" in correction:
        corrected_mcq["answer"] = correction["answer"]
    print(f"MCQ verification completed. Corrections made: {correction}")
    return corrected_mcq