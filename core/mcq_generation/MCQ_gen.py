import json
from pathlib import Path

from core.mcq_generation.faiss_retriever import FAISSRetriever
from core.mcq_generation.rag_keyword_generation import generate_search_plan
from core.utility.utils import send_llm_prompt


VECTOR_DB_DIR = Path(__file__).resolve().parent / "vector_db"
RETRIEVER = FAISSRetriever(db_root=str(VECTOR_DB_DIR))


def _retrieve_context(profile: dict, mastery: list, history: dict, topic_suggestion, topic_suggestion_text: str = "", top_k: int =6) -> list:
    if isinstance(topic_suggestion, dict):
        topic_name = topic_suggestion.get("topic", "general")
    else:
        topic_name = str(topic_suggestion or "general")

    next_topic = topic_suggestion_text or topic_name
    if not next_topic or str(next_topic).strip() == "None":
        next_topic = "general"

    try:
        routing_plan = generate_search_plan(
            mastery=mastery,
            history=history,
            profile=profile,
            next_topic=next_topic,
        )
    except Exception as exc:
        print(f"[RAG RETRIEVAL] Router failed: {exc}")
        routing_plan = {"dbs_to_search": []}

    retrieved_docs = RETRIEVER.retrieve(routing_plan)[:top_k]

    return [
        {
            "text": doc.get("text", ""),
            "subject": doc.get("database", doc.get("subject", "General")),
            "score": float(doc.get("score", 0.0)),
        }
        for doc in retrieved_docs
    ]

def _parse_mcq_response(response: str) -> dict:
    default_mcq = {
        "question": "not connected",
        "options": {"a": "", "b": "", "c": "", "d": ""},
        "hint": "",
        "answer": "a",
        "topic": "mathematics",
    }

    if not response:
        return default_mcq

    if isinstance(response, dict):
        return response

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
        return default_mcq

    if isinstance(parsed, dict):
        return parsed

    return default_mcq


def generate_question(username: str, context: dict) -> dict:
    profile = context.get("profile", {})
    mastery = context.get("mastery", [])
    history = context.get("history", {})
    topic_suggestion = context.get("topic_suggestion", {})
    topic_suggestion_text = context.get("topic_suggestion_text", "")

    if isinstance(topic_suggestion, dict):
        topic_name = topic_suggestion.get("topic", "general")
    else:
        topic_name = str(topic_suggestion or "general")

    retrieved_docs = _retrieve_context(
        profile=profile,
        mastery=mastery,
        history=history,
        topic_suggestion=topic_suggestion,
        topic_suggestion_text=topic_suggestion_text,
        top_k=6,
    )
    rag_context = "\n\n".join(
        [f"[{doc.get('subject', 'General')}] {doc.get('text', '')}" for doc in retrieved_docs]
    ) if retrieved_docs else "No context available"

    print(f"\n[RAG RETRIEVAL] Retrieved {len(retrieved_docs)} context chunks:")
    for i, chunk in enumerate(retrieved_docs, 1):
        text = chunk.get("text", "")
        if not isinstance(text, str):
            text = str(text)
        print(f"  Chunk {i}: {text[:100]}...")

    mastery_str = "\n".join([f"{item['topic']}: {item['mastery']}" for item in mastery if isinstance(item, dict)])

    system_prompt = """You are an MCQ question generator. Create high-quality multiple choice questions based on user's learning profile and history.
Return ONLY valid JSON with this exact structure:
{
    "question": "...",
    "options": {"a": "...", "b": "...", "c": "...", "d": "..."},
    "hint": "...",
    "answer": "a|b|c|d",
    "topic": "..."
}"""

    user_prompt = f"""Generate an MCQ question for user '{username}' with these details:

User Description: {profile.get('description', 'No description')}

User's Mastery Levels:
{mastery_str or 'No mastery data'}

Topic Suggestion: {topic_suggestion_text or topic_name}

RAG Context (related questions) IGNORE THIS IF IT DOESN'T MATCH THE TOPIC:
{rag_context}

History (last 3 questions):
{json.dumps(dict(list(history.items())[-3:]), indent=2) if history else 'No history'}

Requirements:
1. Create a challenging but fair question based on user's mastery levels [0 means beginner, 1 means mastered]
2. Ensure question aligns with suggested topic
3. Make sure the question is different from recent history
4. Return ONLY the JSON object, no additional text



"""

    response = send_llm_prompt(
        user_prompt=user_prompt,
        system_prompt=system_prompt,
        temp=0.8,
        model="llama-3.3-70b-versatile"
    )

    mcq_json = _parse_mcq_response(response)
    if not mcq_json.get("topic"):
        mcq_json["topic"] = topic_name

    return mcq_json