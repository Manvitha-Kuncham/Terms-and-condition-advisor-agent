from __future__ import annotations

import os
import uuid

from motor.motor_asyncio import AsyncIOMotorClient

mongo_client = AsyncIOMotorClient(
    os.environ.get("MONGODB_URI", "mongodb://localhost:27017")
)
sessions = mongo_client[os.environ.get("MONGODB_DB", "tc_advisor")]["sessions"]


async def ping() -> None:
    await mongo_client.admin.command("ping")


async def get_or_create(session_id: str | None) -> dict:
    if session_id:
        existing = await sessions.find_one({"session_id": session_id})
        if existing is not None:
            existing.pop("_id", None)
            return existing
    return {
        "session_id": str(uuid.uuid4()),
        "messages": [],
        "user_context": {},
    }


async def save(session: dict) -> None:
    await sessions.replace_one(
        {"session_id": session["session_id"]},
        session,
        upsert=True,
    )