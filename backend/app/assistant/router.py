import asyncio
import json
from typing import Annotated, Any, AsyncIterator, Optional
from uuid import UUID

import anyio
from fastapi import APIRouter, Depends, HTTPException
from fastapi.encoders import jsonable_encoder
from fastapi.sse import EventSourceResponse, format_sse_event
from sqlalchemy.orm import Session

from app.assistant.schema_request import (
    AskAssistantRequest,
    GiveAssistantConsentRequest,
    RateAssistantAnswerRequest,
    SaveAssistantChatRequest,
    UpdateAssistantSettingsRequest,
)
from app.assistant.schema_response import (
    AskAssistantResponse,
    AssistantChat,
    AssistantChatsResponse,
    AssistantSettings,
    AssistantStatusResponse,
    AssistantStep,
)
from app.assistant.service import AssistantService
from app.core.auth.auth import get_authenticated_user
from app.core.authz import Action, Authorization
from app.core.authz.resolvers import EmptyResolver
from app.core.logging import logger
from app.database.database import get_system_db_session
from app.database.deps import get_db_session
from app.users.model import User

router = APIRouter(tags=["Assistant"], prefix="/v2/assistant")

DbSession = Annotated[Session, Depends(get_db_session, scope="function")]
AuthenticatedUser = Annotated[User, Depends(get_authenticated_user)]

StreamDbSession = Annotated[Session, Depends(get_system_db_session, scope="request")]


@router.get("")
def get_assistant_status(
    db: DbSession, user: AuthenticatedUser
) -> AssistantStatusResponse:
    return AssistantService(db).get_status(user.id)


@router.get("/settings")
def get_assistant_settings(db: DbSession) -> AssistantSettings:
    return AssistantService(db).get_settings()


@router.put(
    "/settings",
    dependencies=[
        Depends(
            Authorization.enforce(Action.GLOBAL__UPDATE_CONFIGURATION, EmptyResolver)
        )
    ],
)
def update_assistant_settings(
    request: UpdateAssistantSettingsRequest, db: DbSession
) -> None:
    AssistantService(db).update_settings(request)


@router.post("")
async def ask_assistant(
    request: AskAssistantRequest, db: DbSession, user: AuthenticatedUser
) -> AskAssistantResponse:
    return await AssistantService(db).ask(user.id, request)


@router.post("/stream")
async def ask_assistant_stream(
    request: AskAssistantRequest, db: StreamDbSession, user: AuthenticatedUser
) -> EventSourceResponse:
    user_id = user.id
    events: asyncio.Queue[Optional[bytes]] = asyncio.Queue()

    async def send(event: str, data: Any) -> None:
        await events.put(
            format_sse_event(event=event, data_str=json.dumps(jsonable_encoder(data)))
        )

    async def on_step(index: int, step: AssistantStep) -> None:
        await send("step", {"index": index, **step.model_dump()})

    async def on_answer(text: str) -> None:
        await send("answer_delta", {"text": text})

    async def run() -> None:
        try:
            db.info["current_user_id"] = user_id
            answer = await AssistantService(db).ask(
                user_id, request, on_step, on_answer
            )
            await send("answer", answer)
        except HTTPException as e:
            await send("error", {"status": e.status_code, "detail": e.detail})
        except Exception:
            logger.exception("[Assistant] Streaming the answer failed")
            await send("error", {"status": 500, "detail": "The assistant failed"})
        finally:
            await events.put(None)

    async def stream() -> AsyncIterator[bytes]:
        task = asyncio.create_task(run())
        try:
            while (event := await events.get()) is not None:
                yield event
        finally:
            task.cancel()
            with anyio.CancelScope(shield=True):
                await asyncio.gather(task, return_exceptions=True)

    return EventSourceResponse(stream())


@router.post("/consent")
def give_assistant_consent(
    request: GiveAssistantConsentRequest, db: DbSession, user: AuthenticatedUser
) -> None:
    AssistantService(db).give_consent(user.id, request.recipient)


@router.get("/chats")
def get_assistant_chats(
    db: DbSession, user: AuthenticatedUser
) -> AssistantChatsResponse:
    return AssistantChatsResponse(chats=AssistantService(db).get_chats(user.id))


@router.get("/chats/{id}")
def get_assistant_chat(
    id: UUID, db: DbSession, user: AuthenticatedUser
) -> AssistantChat:
    return AssistantService(db).get_chat(user.id, id)


@router.put("/chats/{id}")
def save_assistant_chat(
    id: UUID, request: SaveAssistantChatRequest, db: DbSession, user: AuthenticatedUser
) -> None:
    AssistantService(db).save_chat(user.id, id, request)


@router.put("/questions/{id}/rating")
def rate_assistant_answer(
    id: UUID,
    request: RateAssistantAnswerRequest,
    db: DbSession,
    user: AuthenticatedUser,
) -> None:
    AssistantService(db).rate_answer(user.id, id, request)
