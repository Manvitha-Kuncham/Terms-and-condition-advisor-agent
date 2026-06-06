from __future__ import annotations
import uuid
from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai.types import Content, Part
from app.agent import root_agent

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

APP_NAME = "tc_advisor"
session_service = InMemorySessionService()
runner = Runner(agent=root_agent, app_name=APP_NAME, session_service=session_service)

DOMAIN_FORMS = {
    "solar_installation": [
        {"id": "address", "label": "Home address", "type": "text", "required": True},
        {"id": "roof_direction", "label": "Roof direction", "type": "select", "options": ["North", "South", "East", "West"], "required": True},
        {"id": "roof_age", "label": "Roof age (years)", "type": "number", "required": True},
        {"id": "monthly_bill", "label": "Avg monthly electricity bill ($)", "type": "number", "required": True},
        {"id": "owns_home", "label": "Do you own this home?", "type": "yesno", "required": True},
        {"id": "hoa", "label": "Do you have HOA restrictions?", "type": "yesno", "required": True},
        {"id": "shading", "label": "Are there trees or buildings shading your roof?", "type": "yesno", "required": True},
        {"id": "has_ev", "label": "Do you own or plan to get an electric vehicle?", "type": "yesno", "required": True},
    ]
}


@app.post("/chat")
async def chat(req: Request):
    body = await req.json()
    message = body.get("message")
    session_id = body.get("session_id") or str(uuid.uuid4())

    existing = await session_service.get_session(
        app_name=APP_NAME, user_id="user", session_id=session_id
    )
    if existing is None:
        await session_service.create_session(
            app_name=APP_NAME, user_id="user", session_id=session_id
        )

    user_message = Content(role="user", parts=[Part(text=message)])

    reply_parts: list[str] = []
    llm_call_count = 0
    detected_domain = None

    async for event in runner.run_async(
        user_id="user",
        session_id=session_id,
        new_message=user_message,
    ):
        if event.content and event.content.role == "model":
            llm_call_count += 1

        # Detect if agent called detect_domain tool and capture result
        if event.content and event.content.parts:
            for part in event.content.parts:
                if hasattr(part, "function_response") and part.function_response:
                    if part.function_response.name == "detect_domain":
                        result = part.function_response.response
                        if result.get("domain") != "unknown":
                            detected_domain = result.get("domain")

        if event.is_final_response() and event.content and event.content.parts:
            for part in event.content.parts:
                if part.text:
                    reply_parts.append(part.text)

    print(f"[LLM calls: {llm_call_count}]")

    response = {
        "reply": "".join(reply_parts) or "No response from agent.",
        "session_id": session_id,
        "llm_calls": llm_call_count,
    }

    # Only show form if agent reply indicates user said yes
    if detected_domain and detected_domain in DOMAIN_FORMS:
        reply_text = "".join(reply_parts).lower()
        if any(phrase in reply_text for phrase in ["form has appeared", "fill it out", "please fill"]):
            response["form"] = {
                "domain": detected_domain,
                "fields": DOMAIN_FORMS[detected_domain],
            }
    return response