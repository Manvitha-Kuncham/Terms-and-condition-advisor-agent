from __future__ import annotations

import asyncio
import os
import shutil
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, File, UploadFile, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

load_dotenv()

from app.agent import root_agent
from app import session as db

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types as genai_types


APP_NAME = "tc_advisor"
USER_ID = "default-user"
UPLOAD_DIR = Path("/tmp/tc_advisor_uploads")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

adk_chat_history = InMemorySessionService()
runner = Runner(
    app_name=APP_NAME,
    agent=root_agent,
    session_service=adk_chat_history,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await db.ping()
    yield


app = FastAPI(title="T&C Advisor", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatRequest(BaseModel):
    message: str
    session_id: str | None = None


class ChatResponse(BaseModel):
    session_id: str
    reply: str


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.post("/upload")
async def upload_document(
    file: UploadFile = File(...),
    session_id: str = Form(...),
):
    """Save an uploaded PDF/DOCX and return the file path for the agent."""
    allowed = {".pdf", ".docx", ".doc"}
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in allowed:
        return {"success": False, "error": f"Unsupported file type: {suffix}. Use PDF or DOCX."}

    safe_name = f"{session_id[:8]}_{uuid.uuid4().hex[:8]}{suffix}"
    dest = UPLOAD_DIR / safe_name
    with open(dest, "wb") as f:
        shutil.copyfileobj(file.file, f)

    print(f"[upload] saved {file.filename!r} -> {dest}")
    return {"success": True, "file_path": str(dest), "filename": file.filename}


async def _run_agent(runner, session_id, user_message, max_retries=4):
    """Run agent with exponential backoff on 503 errors."""
    from google.genai.errors import ServerError
    delay = 2
    for attempt in range(max_retries):
        try:
            agent_reply = ""
            gemini_calls = 0
            async for event in runner.run_async(
                user_id=USER_ID,
                session_id=session_id,
                new_message=user_message,
            ):
                if event.content and event.content.role == "model":
                    gemini_calls += 1

                if event.content and event.content.parts:
                    for part in event.content.parts:
                        tool_call = getattr(part, "function_call", None)
                        if tool_call:
                            args = dict(tool_call.args) if tool_call.args else {}
                            print(f"[5] TOOLCALL {tool_call.name}({args})")
                        tool_response = getattr(part, "function_response", None)
                        if tool_response:
                            print(f"[6] TOOLRESP {tool_response.name} -> {tool_response.response}")

                if event.is_final_response() and event.content and event.content.parts:
                    agent_reply = "".join(part.text or "" for part in event.content.parts)
                    print(f"[7] FINAL    {len(agent_reply)} chars")

            return agent_reply, gemini_calls

        except ServerError as e:
            if e.code == 503 and attempt < max_retries - 1:
                wait = delay * (2 ** attempt)
                print(f"[RETRY] 503 on attempt {attempt+1}, waiting {wait}s...")
                await asyncio.sleep(wait)
            else:
                raise
    raise RuntimeError("Max retries exceeded")


@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest) -> ChatResponse:
    print("\n" + "=" * 60)
    print(f"[1] REQUEST  message={request.message!r}  session_id={request.session_id}")

    session = await db.get_or_create(request.session_id)
    session_id = session["session_id"]
    print(f"[2] SESSION  id={session_id}  user_context={session['user_context']}")

    adk_session = await adk_chat_history.get_session(
        app_name=APP_NAME, user_id=USER_ID, session_id=session_id
    )
    if adk_session is None:
        await adk_chat_history.create_session(
            app_name=APP_NAME, user_id=USER_ID, session_id=session_id
        )
        print("[3] ADK      created new chat session")
    else:
        print("[3] ADK      reused existing chat session")

    session["messages"].append({"role": "user", "content": request.message})

    user_message = genai_types.Content(
        role="user",
        parts=[genai_types.Part(text=request.message)],
    )
    print("[4] GEMINI   Runner.run_async starting")

    try:
        agent_reply, gemini_calls = await _run_agent(runner, session_id, user_message)
    except Exception as e:
        # Surface friendly error to UI instead of crashing
        err_msg = str(e)
        if "503" in err_msg or "UNAVAILABLE" in err_msg:
            agent_reply = (
                "⚠️ Gemini is temporarily overloaded (503). "
                "Please wait 30–60 seconds and try again."
            )
        else:
            agent_reply = f"⚠️ Error: {err_msg}"
        print(f"[ERROR] {err_msg}")
        gemini_calls = 0

    session["messages"].append({"role": "assistant", "content": agent_reply})
    fresh_adk_session = await adk_chat_history.get_session(
        app_name=APP_NAME, user_id=USER_ID, session_id=session_id
    )
    if fresh_adk_session:
        session["user_context"].update(dict(fresh_adk_session.state))
    await db.save(session)
    print(f"[8] MONGO    saved (msgs={len(session['messages'])})  gemini_calls={gemini_calls}")
    print("=" * 60)

    return ChatResponse(session_id=session_id, reply=agent_reply)
