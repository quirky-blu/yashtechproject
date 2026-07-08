import os
from dotenv import load_dotenv

load_dotenv()

api_key = os.getenv("GROQ_API_KEY")
MODEL = "llama-3.1-8b-instant"
client = None

try:
    from groq import Groq

    if api_key:
        client = Groq(api_key=api_key)
except ImportError:
    client = None


def _message_content(text: str):
    return [{"type": "text", "text": str(text or "")}] 


def send_llm_prompt(
    user_prompt: str,
    system_prompt: str,
    temp: float = 1.0,
    model: str = MODEL,
) -> str:
    """
    Send prompt to Groq.

    Args:
        user_prompt: User input
        system_prompt: System instruction
        temp: Creativity
        model: LLM model

    Returns:
        AI response text
    """

    if not client:
        print("Groq client unavailable. Install the groq package or set GROQ_API_KEY.")
        return ""

    try:
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": _message_content(system_prompt)},
                {"role": "user", "content": _message_content(user_prompt)},
            ],
            temperature=temp,
            max_tokens=600,
        )

        content = response.choices[0].message.content
        if isinstance(content, list):
            return "".join(part.get("text", "") for part in content if isinstance(part, dict))
        return str(content or "")

    except Exception as e:
        print("Groq error:", e)
        return ""


