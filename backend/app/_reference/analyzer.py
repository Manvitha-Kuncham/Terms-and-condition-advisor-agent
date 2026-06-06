from __future__ import annotations

import os
import time
from google import genai
from google.adk.tools import ToolContext


_client = None

def _get_client():
    global _client
    if _client is None:
        _client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    return _client


def _call_with_retry(prompt: str, max_retries: int = 4) -> str:
    """Call Gemini with exponential backoff on 503."""
    from google.genai.errors import ServerError
    delay = 2
    for attempt in range(max_retries):
        try:
            response = _get_client().models.generate_content(
                model="gemini-2.5-flash-lite",
                contents=prompt,
            )
            return response.text or ""
        except ServerError as e:
            if e.code == 503 and attempt < max_retries - 1:
                wait = delay * (2 ** attempt)
                print(f"[analyzer] 503, retrying in {wait}s (attempt {attempt+1})")
                time.sleep(wait)
            else:
                raise
    return ""


def analyze_clauses(tool_context: ToolContext) -> dict:
    """
    Analyze all extracted clauses against the user's context.
    Returns three buckets: favorable, unfavorable, in_between.
    """
    clauses = tool_context.state.get("clauses", [])
    if not clauses:
        return {"success": False, "error": "No clauses found. Please upload a document first."}

    user_ctx = _build_context_summary(tool_context.state)

    results = {"favorable": [], "unfavorable": [], "in_between": []}

    for clause in clauses:
        assessment = _assess_clause(clause, user_ctx)
        bucket = assessment.get("bucket", "in_between")
        if bucket not in results:
            bucket = "in_between"
        results[bucket].append({
            "index": clause["index"],
            "heading": clause["heading"],
            "bucket": bucket,
            "reason": assessment.get("reason", ""),
            "recommendation": assessment.get("recommendation", ""),
        })

    tool_context.state["analysis_results"] = results
    total = len(clauses)
    print(f"[analyzer] analyzed {total} clauses: "
          f"{len(results['favorable'])} favorable, "
          f"{len(results['unfavorable'])} unfavorable, "
          f"{len(results['in_between'])} in_between")
    return {
        "success": True,
        "total_clauses": total,
        "favorable_count": len(results["favorable"]),
        "unfavorable_count": len(results["unfavorable"]),
        "in_between_count": len(results["in_between"]),
        "favorable": results["favorable"],
        "unfavorable": results["unfavorable"],
        "in_between": results["in_between"],
    }


def _build_context_summary(state: dict) -> str:
    parts = []
    if state.get("domain"):
        parts.append(f"Agreement type: {state['domain']}")
    if state.get("address"):
        parts.append(f"Property address: {state['address']}")
    if state.get("display_name"):
        parts.append(f"Geocoded location: {state['display_name']}")
    if state.get("solar_data"):
        sd = state["solar_data"]
        parts.append(
            f"Solar data: {sd.get('solar_quality','?')} sunlight, "
            f"{sd.get('avg_daily_sun_hours','?')} hrs/day avg"
        )
    if state.get("nearby_hazards"):
        hazard_descs = [h.get("description", "") for h in state["nearby_hazards"]]
        parts.append("Nearby hazards: " + "; ".join(hazard_descs))
    skip = {"domain", "lat", "lon", "display_name", "solar_data", "nearby_hazards",
            "document_text", "clauses", "clause_count", "analysis_results", "address"}
    for k, v in state.items():
        if k not in skip and isinstance(v, (str, int, float, bool)):
            parts.append(f"{k}: {v}")
    return "\n".join(parts) if parts else "No user context collected yet."


def _assess_clause(clause: dict, user_context: str) -> dict:
    prompt = f"""You are a legal risk advisor. Assess this agreement clause against the user's personal context.

USER CONTEXT:
{user_context}

CLAUSE (index {clause['index']}):
{clause['text']}

Respond in EXACTLY this format (3 lines, nothing else):
bucket: favorable|unfavorable|in_between
reason: <one sentence explaining WHY this bucket, referencing the user's specific situation>
recommendation: <one sentence of actionable advice, or "None" if not applicable>

Rules:
- "favorable" = clause clearly protects or benefits this specific user
- "unfavorable" = clause exposes this specific user to meaningful risk  
- "in_between" = neutral, conditional, or unclear given their context
- Always tie your reason to something specific in the user's context
"""

    try:
        raw = _call_with_retry(prompt)
        result = {"bucket": "in_between", "reason": "", "recommendation": ""}
        for line in raw.splitlines():
            line = line.strip()
            if line.lower().startswith("bucket:"):
                val = line.split(":", 1)[1].strip().lower()
                if val in ("favorable", "unfavorable", "in_between"):
                    result["bucket"] = val
            elif line.lower().startswith("reason:"):
                result["reason"] = line.split(":", 1)[1].strip()
            elif line.lower().startswith("recommendation:"):
                rec = line.split(":", 1)[1].strip()
                if rec.lower() != "none":
                    result["recommendation"] = rec
        return result
    except Exception as e:
        print(f"[analyzer] clause {clause['index']} error: {e}")
        return {"bucket": "in_between", "reason": "Analysis failed.", "recommendation": ""}



def analyze_clauses(tool_context: ToolContext) -> dict:
    """
    Analyze all extracted clauses against the user's context.
    Returns three buckets: favorable, unfavorable, in_between.
    """
    clauses = tool_context.state.get("clauses", [])
    if not clauses:
        return {"success": False, "error": "No clauses found. Please upload a document first."}

    # Build user context summary
    user_ctx = _build_context_summary(tool_context.state)

    results = {"favorable": [], "unfavorable": [], "in_between": []}

    for clause in clauses:
        assessment = _assess_clause(clause, user_ctx)
        bucket = assessment.get("bucket", "in_between")
        if bucket not in results:
            bucket = "in_between"
        results[bucket].append({
            "index": clause["index"],
            "heading": clause["heading"],
            "bucket": bucket,
            "reason": assessment.get("reason", ""),
            "recommendation": assessment.get("recommendation", ""),
        })

    tool_context.state["analysis_results"] = results
    total = len(clauses)
    print(f"[analyzer] analyzed {total} clauses: "
          f"{len(results['favorable'])} favorable, "
          f"{len(results['unfavorable'])} unfavorable, "
          f"{len(results['in_between'])} in_between")
    return {
        "success": True,
        "total_clauses": total,
        "favorable_count": len(results["favorable"]),
        "unfavorable_count": len(results["unfavorable"]),
        "in_between_count": len(results["in_between"]),
        "favorable": results["favorable"],
        "unfavorable": results["unfavorable"],
        "in_between": results["in_between"],
    }


def _build_context_summary(state: dict) -> str:
    parts = []
    if state.get("domain"):
        parts.append(f"Agreement type: {state['domain']}")
    if state.get("address"):
        parts.append(f"Property address: {state['address']}")
    if state.get("display_name"):
        parts.append(f"Geocoded location: {state['display_name']}")
    if state.get("solar_data"):
        sd = state["solar_data"]
        parts.append(
            f"Solar data: {sd.get('solar_quality','?')} sunlight, "
            f"{sd.get('avg_daily_sun_hours','?')} hrs/day avg"
        )
    if state.get("nearby_hazards"):
        hazard_descs = [h.get("description", "") for h in state["nearby_hazards"]]
        parts.append("Nearby hazards: " + "; ".join(hazard_descs))
    # Any other collected context keys
    skip = {"domain", "lat", "lon", "display_name", "solar_data", "nearby_hazards",
            "document_text", "clauses", "clause_count", "analysis_results", "address"}
    for k, v in state.items():
        if k not in skip and isinstance(v, (str, int, float, bool)):
            parts.append(f"{k}: {v}")
    return "\n".join(parts) if parts else "No user context collected yet."


def _assess_clause(clause: dict, user_context: str) -> dict:
    prompt = f"""You are a legal risk advisor. Assess this agreement clause against the user's personal context.

USER CONTEXT:
{user_context}

CLAUSE (index {clause['index']}):
{clause['text']}

Respond in EXACTLY this format (3 lines, nothing else):
bucket: favorable|unfavorable|in_between
reason: <one sentence explaining WHY this bucket, referencing the user's specific situation>
recommendation: <one sentence of actionable advice, or "None" if not applicable>

Rules:
- "favorable" = clause clearly protects or benefits this specific user
- "unfavorable" = clause exposes this specific user to meaningful risk  
- "in_between" = neutral, conditional, or unclear given their context
- Always tie your reason to something specific in the user's context
"""

    try:
        response = _get_client().models.generate_content(
            model="gemini-2.5-flash-lite",
            contents=prompt,
        )
        raw = (response.text or "").strip()
        result = {"bucket": "in_between", "reason": "", "recommendation": ""}
        for line in raw.splitlines():
            line = line.strip()
            if line.lower().startswith("bucket:"):
                val = line.split(":", 1)[1].strip().lower()
                if val in ("favorable", "unfavorable", "in_between"):
                    result["bucket"] = val
            elif line.lower().startswith("reason:"):
                result["reason"] = line.split(":", 1)[1].strip()
            elif line.lower().startswith("recommendation:"):
                rec = line.split(":", 1)[1].strip()
                if rec.lower() != "none":
                    result["recommendation"] = rec
        return result
    except Exception as e:
        print(f"[analyzer] clause {clause['index']} error: {e}")
        return {"bucket": "in_between", "reason": "Analysis failed.", "recommendation": ""}
