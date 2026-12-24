"""Optional Groq language interpretation. NBA facts are supplied by the app."""
import json
import os

import requests

SYSTEM_PROMPT = """Return JSON with strings "query" and "explanation".
For live NBA data, put a query like "Lakers record", "Compare Lakers and Celtics",
"Live games", "West standings" or "Find LeBron James" in query. Leave explanation empty.
For basketball concepts, leave query empty and explain briefly in explanation.
Never invent current scores or records. Return only JSON."""


def ai_enabled():
    return bool(os.getenv("GROQ_API_KEY") or os.getenv("LOCAL_AI_URL"))


def explain(message, facts=None):
    """Answer general basketball concepts when no live data is required."""
    key = os.getenv("GROQ_API_KEY")
    local_url = os.getenv("LOCAL_AI_URL")
    if not key and not local_url:
        return None
    try:
        instruction = (
            "Analyze only the supplied NBA facts. Give a short interpretation. "
            "Do not add scores, records, player statistics or claims beyond the facts."
            if facts else
            "You are a concise basketball tutor. Explain the requested basketball concept "
            "in plain language. Give a simple example if useful. Avoid current scores and statistics."
        )
        response = requests.post(
            "https://api.groq.com/openai/v1/chat/completions" if key else local_url,
            headers={"Authorization": f"Bearer {key}"} if key else {},
            json={
                "model": os.getenv("GROQ_MODEL", "openai/gpt-oss-20b") if key else "local",
                "messages": [
                    {"role": "system", "content": instruction},
                    {"role": "user", "content": message if not facts else
                     f"Question: {message}\nVerified data: {facts}"},
                ],
                "temperature": 0.2,
                **({"max_completion_tokens": 400} if key else {
                    "chat_template_kwargs": {"enable_thinking": False}, "max_tokens": 120
                }),
            },
            timeout=75 if not key else 20,
        )
        response.raise_for_status()
        content = response.json()["choices"][0]["message"]["content"]
        return content.strip()[:1500] if isinstance(content, str) and content.strip() else None
    except (requests.RequestException, ValueError, KeyError, IndexError, TypeError):
        return None


def interpret(message, context):
    key = os.getenv("GROQ_API_KEY")
    local_url = os.getenv("LOCAL_AI_URL")
    if not key and not local_url:
        return None
    try:
        url = "https://api.groq.com/openai/v1/chat/completions" if key else local_url
        options = {"max_completion_tokens": 1200} if key else {
            "chat_template_kwargs": {"enable_thinking": False}, "max_tokens": 140
        }
        response = requests.post(
            url,
            headers={"Authorization": f"Bearer {key}"} if key else {},
            json={
                "model": os.getenv("GROQ_MODEL", "openai/gpt-oss-20b") if key else "local",
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": json.dumps({"message": message, "context": context})},
                ],
                "response_format": {"type": "json_object"},
                "temperature": 0,
                **options,
            },
            timeout=60 if not key else 20,
        )
        response.raise_for_status()
        data = json.loads(response.json()["choices"][0]["message"]["content"])
        if not isinstance(data, dict):
            return None
        query = data.get("query", "")
        explanation = data.get("explanation", "")
        if not isinstance(query, str) or not isinstance(explanation, str):
            return None
        return {"query": query[:300].strip(), "explanation": explanation[:1500].strip()}
    except (requests.RequestException, ValueError, KeyError, IndexError, TypeError):
        return None
