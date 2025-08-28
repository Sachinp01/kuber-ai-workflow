# llm.py
import os
from groq import Groq

# Get key & model from environment
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
LLM_MODEL = os.getenv("LLM_MODEL", "llama-3.1-8b-instant")  # default fallback

client = Groq(api_key=GROQ_API_KEY) if GROQ_API_KEY else None

def ask_llm(prompt: str) -> str:
    """
    Ask Groq LLM for a response.
    Falls back to a default reply if no key/client is available.
    """
    if not client:
        return "LLM is not configured. Please set GROQ_API_KEY."

    try:
        response = client.chat.completions.create(
            model=LLM_MODEL,  # 👈 dynamically chosen model
            messages=[{"role": "user", "content": prompt}],
            temperature=0.7,
            max_tokens=256,
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        return f"LLM error: {str(e)}"
