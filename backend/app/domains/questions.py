from __future__ import annotations

DOMAIN_QUESTIONS = {
    "solar_installation": [
        "What is your full address or ZIP code? (We'll check sunlight hours and weather patterns for your area.)",
        "What direction does your roof face? (South-facing roofs get the most sunlight.)",
        "Are there tall trees, buildings, or structures near your house that could shade the roof?",
        "What is the approximate age and condition of your roof? (A roof older than 15 years may need replacement before installing panels.)",
        "What is your average monthly electricity bill? (This helps estimate your payback period.)",
        "Do you own or rent your home? (Solar installation typically requires ownership.)",
        "Are there any HOA rules or local regulations that restrict roof modifications in your area?",
        "What is the typical weather in your area — lots of cloudy/rainy days or mostly sunny?",
        "Are there any golf courses, water bodies, airports, or industrial zones near your property?",
        "Do you have or plan to get an electric vehicle? (This affects how much energy capacity you need.)",
    ]
}


def get_next_question(domain: str, answered: int) -> dict:
    """
    Returns the next question to ask the user for a given domain.

    Args:
        domain: The detected domain (e.g. 'solar_installation').
        answered: How many questions have already been answered.

    Returns:
        A dict with 'question', 'question_number', 'total', 'remaining', 'is_last'.
    """
    questions = DOMAIN_QUESTIONS.get(domain)

    if not questions:
        return {"done": True, "message": f"No questions available for domain: {domain}"}

    total = len(questions)

    if answered >= total:
        return {"done": True, "total": total}

    return {
        "done": False,
        "question": questions[answered],
        "question_number": answered + 1,
        "total": total,
        "remaining": total - answered - 1,
        "is_last": answered == total - 1,
    }