import asyncio
import logging
from contextlib import asynccontextmanager
from uuid import UUID

import uvicorn
from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel

from app.agent.conversation import ConversationManager
from app.main import _action_success_message
from app.mcp.action_manager import ActionManager
from app.mcp.client import CustomerContext, SpreeMCPClient
from app.rag.service import RAGService
from llm.groq_client import LLMClient


logger = logging.getLogger(__name__)


class ChatRequest(BaseModel):
    conversation_id: UUID
    customer_id: str | None = None
    customer_token: str | None = None
    customer_name: str | None = None
    guest_session_id: UUID | None = None
    message: str


class ActionRequest(BaseModel):
    conversation_id: UUID
    customer_id: str
    customer_token: str
    action_id: str
    command: str


class SushiSession:
    def __init__(self, rag_service):
        self.mcp_client = SpreeMCPClient()
        self.action_manager = ActionManager()
        self.manager = ConversationManager(
            llm=LLMClient(),
            keep_turns=3,
            rag_service=rag_service,
            mcp_client=self.mcp_client,
            action_manager=self.action_manager,
        )

    async def connect(self):
        await self.mcp_client.connect()

    async def close(self):
        await self.mcp_client.close()


class SushiSessionStore:
    def __init__(self, rag_service):
        self.rag_service = rag_service
        self.sessions: dict[str, SushiSession] = {}
        self.lock = asyncio.Lock()

    async def get(
        self,
        customer_id: str | None,
        customer_token: str | None,
        customer_name: str | None,
        conversation_id: UUID,
        guest_session_id: UUID | None = None,
    ) -> SushiSession:
        if customer_id is not None and customer_token is not None:
            session_key = f"customer:{customer_id}:{conversation_id}"
            customer_context = CustomerContext(
                customer_id=customer_id,
                customer_name=customer_name,
                authenticated=True,
                customer_token=customer_token,
            )
        elif customer_id is None and customer_token is None:
            if guest_session_id is None:
                raise ValueError("Guest session ID is required.")

            session_key = f"guest:{guest_session_id}:{conversation_id}"
            customer_context = None
        else:
            raise ValueError("Customer identity and token must be provided together.")

        async with self.lock:
            session = self.sessions.get(session_key)

            if session is None:
                session = SushiSession(self.rag_service)
                await session.connect()
                self.sessions[session_key] = session

            session.mcp_client.set_customer_context(customer_context)

            return session

    async def close(self):
        async with self.lock:
            sessions = list(self.sessions.values())
            self.sessions.clear()

        for session in sessions:
            await session.close()


rag_service: RAGService | None = None
session_store: SushiSessionStore | None = None


@asynccontextmanager
async def lifespan(_app: FastAPI):
    global rag_service, session_store

    rag_service = RAGService(top_k=2, candidate_k=20)
    session_store = SushiSessionStore(rag_service)

    try:
        yield
    finally:
        if session_store is not None:
            await session_store.close()
        if rag_service is not None:
            rag_service.close()


app = FastAPI(lifespan=lifespan)


def require_internal_secret(
    x_sushi_internal_secret: str | None = Header(default=None),
):
    import os

    expected = os.getenv("SUSHI_INTERNAL_API_SECRET")
    if not expected or x_sushi_internal_secret != expected:
        raise HTTPException(status_code=401, detail="Unauthorized")


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/chat")
async def chat(
    request: ChatRequest,
    _authorized: None = Depends(require_internal_secret),
):
    if (request.customer_id is None) != (request.customer_token is None):
        raise HTTPException(status_code=400, detail="Invalid customer context")

    if request.customer_id is None:
        if request.guest_session_id is None:
            raise HTTPException(
                status_code=400,
                detail="Guest session ID is required",
            )
    elif not request.customer_id.strip() or not request.customer_token.strip():
        raise HTTPException(status_code=400, detail="Invalid customer context")

    if not request.message.strip():
        raise HTTPException(status_code=400, detail="Message is required")

    if session_store is None:
        raise HTTPException(status_code=503, detail="Sushi is unavailable")

    try:
        session = await session_store.get(
            request.customer_id,
            request.customer_token,
            request.customer_name,
            request.conversation_id,
            request.guest_session_id,
        )
        pending_count = len(session.manager.pending_actions)
        response = await session.manager.send_message(request.message)
        pending_actions = (
            session.manager.pending_actions[pending_count:]
            if request.customer_id is not None
            else []
        )

        return {
            "message": response,
            "pending_actions": pending_actions,
        }
    except Exception:
        logger.exception("Sushi chat request failed")
        raise HTTPException(status_code=500, detail="Sushi is unavailable")


@app.post("/action")
async def action(
    request: ActionRequest,
    _authorized: None = Depends(require_internal_secret),
):
    if request.command not in {"confirm", "cancel"}:
        raise HTTPException(status_code=400, detail="Invalid action command")

    if session_store is None:
        raise HTTPException(status_code=503, detail="Sushi is unavailable")

    try:
        session = await session_store.get(
            request.customer_id,
            request.customer_token,
            None,
            request.conversation_id,
        )

        if request.command == "confirm":
            session.action_manager.confirm_action(
                request.action_id,
                request.customer_id,
            )
            result = await session.action_manager.execute_confirmed_action(
                request.action_id,
                request.customer_id,
                session.mcp_client,
            )
            return {
                "status": "executed",
                "message": _action_success_message(result),
            }

        session.action_manager.cancel_action(
            request.action_id,
            request.customer_id,
        )
        return {
            "status": "cancelled",
            "message": "Action cancelled.",
        }
    except Exception:
        logger.exception("Sushi action request failed")
        raise HTTPException(status_code=500, detail="Sushi is unavailable")


if __name__ == "__main__":
    uvicorn.run(
        "app.sushi_server:app",
        host="127.0.0.1",
        port=8000,
        reload=False,
    )
