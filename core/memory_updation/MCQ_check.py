def verify_answer(mcq: dict, user_answer: str) -> dict:
    correct = user_answer.lower() == mcq["answer"].lower()
    return {
        "is_correct": correct,
        "correct_answer": mcq["answer"],
        "user_answer": user_answer
    }
