"""
Groq LLM client
───────────────
Provides a shared ChatGroq instance for all agents.

Setup:
  pip install langchain-groq
  Add GROQ_API_KEY to your .env file
"""

import os
from functools import lru_cache
from langchain_groq import ChatGroq
from dotenv import load_dotenv


load_dotenv()


GROQ_MODELS = {
    "smart":   "llama-3.3-70b-versatile",   # best reasoning, HR agent default
    "fast":    "llama-3.1-8b-instant",       # low-latency quick replies
    "balanced": "gemma2-9b-it",              # good instruction following, mid-size
}


@lru_cache(maxsize=4)
def get_llm(tier: str = "smart", temperature: float = 0.3) -> ChatGroq:
    """
    Return a cached ChatGroq instance.

    Args:
        tier: "smart" | "fast" | "balanced"
        temperature: 0.0 = deterministic, 1.0 = creative
    """
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise EnvironmentError(
            "GROQ_API_KEY is not set. Add it to your .env file.\n"
            "Get a free key at https://console.groq.com"
        )

    model = GROQ_MODELS.get(tier, GROQ_MODELS["smart"])

    return ChatGroq(
        api_key=api_key,
        model=model,
        temperature=temperature,
        max_tokens=1024,
    )