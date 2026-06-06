from __future__ import annotations
import os
from google import genai
from dotenv import load_dotenv
load_dotenv()

SUPPORTED_DOMAINS = [
    "solar_installation",
    "rental_lease",
    "employment",
    "software_saas",
    "loan_finance",
    "insurance",
    "real_estate_purchase",
]

_client = genai.Client(api_key=os.getenv("GOOGLE_API_KEY"))
llm_call_count = 0

def detect_domain(user_message: str) -> dict:
    global llm_call_count

    prompt = f"""You are a domain classifier for legal agreements.

Classify the user's message into exactly one of these domains:
{", ".join(SUPPORTED_DOMAINS)}

If none fit, return: unknown

Rules:
- Return ONLY the domain name, nothing else.
- No explanation, no punctuation.

User message: {user_message}
"""
    response = _client.models.generate_content(
        model="gemini-2.5-flash-lite",
        contents=prompt,
    )
    llm_call_count += 1
    print(f"[detect_domain LLM calls so far: {llm_call_count}]")

    domain = response.text.strip().lower().replace(" ", "_")

    if domain not in SUPPORTED_DOMAINS:
        return {"domain": "unknown", "confidence": "low"}

    return {"domain": domain, "confidence": "high"}