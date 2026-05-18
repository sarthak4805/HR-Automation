"""
Agent Router
────────────
FastAPI endpoints for the Groq HR chat agent.

Endpoints:
  POST /agent/chat          — single-turn chat (stateless)
  POST /agent/chat/session  — multi-turn chat (caller manages history)
  GET  /agent/advice/{id}   — standalone next-steps advice for a candidate
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import Optional

from agents.hr_agent import HRChatAgent
from utils.store import get

router  = APIRouter(prefix="/agent", tags=["HR Chat Agent"])
_agent  = HRChatAgent(tier="smart")   # single instance, stateless inside


# ── Request / Response models ──────────────────────────────────────────────

class ChatRequest(BaseModel):
    message: str = Field(..., description="The user's message to the HR agent")
    candidate_id: Optional[str] = Field(
        None,
        description="If known, injects the candidate's current status into context"
    )


class ChatTurn(BaseModel):
    role: str    = Field(..., description="'user' or 'assistant'")
    content: str = Field(..., description="Message content")


class SessionChatRequest(BaseModel):
    message: str = Field(..., description="The latest user message")
    history: list[ChatTurn] = Field(
        default_factory=list,
        description="Previous turns in this conversation"
    )
    candidate_id: Optional[str] = None


class ChatResponse(BaseModel):
    reply: str
    next_steps_advice: Optional[str] = None
    tools_called: list[dict] = []


class SessionChatResponse(BaseModel):
    reply: str
    next_steps_advice: Optional[str] = None
    tools_called: list[dict] = []
    history: list[ChatTurn]   # updated history to pass back on next turn


class AdviceResponse(BaseModel):
    candidate_id: str
    stage: str
    progress_percent: float
    advice: str


# ── Endpoints ──────────────────────────────────────────────────────────────

@router.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest):
    """
    Single-turn stateless chat with the HR agent.

    The agent will:
    - Fetch live onboarding data via tools if a candidate_id is provided
    - Update checklist items if the message indicates completion
    - Return a reply + intelligent next-steps advice
    """
    try:
        result = _agent.chat(
            user_message=req.message,
            candidate_id=req.candidate_id,
        )
        return ChatResponse(**result.to_dict())
    except EnvironmentError as e:
        raise HTTPException(status_code=500, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Agent error: {str(e)}")


@router.post("/chat/session", response_model=SessionChatResponse)
def chat_with_session(req: SessionChatRequest):
    """
    Multi-turn chat — caller sends the full conversation history each time
    and receives the updated history back.

    Example flow:
      Turn 1: history=[]
      Turn 2: history=[{role: "user", ...}, {role: "assistant", ...}]
      Turn 3: history=[...previous 4 messages...]
    """
    from langchain_core.messages import HumanMessage, AIMessage

    # Reconstruct LangChain message objects from the history payload
    lc_history = []
    for turn in req.history:
        if turn.role == "user":
            lc_history.append(HumanMessage(content=turn.content))
        elif turn.role == "assistant":
            lc_history.append(AIMessage(content=turn.content))

    try:
        result = _agent.chat(
            user_message=req.message,
            history=lc_history,
            candidate_id=req.candidate_id,
        )
    except EnvironmentError as e:
        raise HTTPException(status_code=500, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Agent error: {str(e)}")

    # Serialize updated history back to simple dicts for the response
    updated_history = []
    for msg in result.updated_history:
        if hasattr(msg, "type"):
            if msg.type in ("human", "ai") and msg.content:
                role = "user" if msg.type == "human" else "assistant"
                updated_history.append(ChatTurn(role=role, content=msg.content))

    return SessionChatResponse(
        reply=result.reply,
        next_steps_advice=result.next_steps_advice,
        tools_called=result.tools_called,
        history=updated_history,
    )


@router.get("/advice/{candidate_id}", response_model=AdviceResponse)
def get_next_steps_advice(candidate_id: str):
    """
    Standalone endpoint — returns Groq-generated next-steps advice
    for a candidate without needing a chat message.

    Useful for HR dashboards that want a live AI summary of what to do next.
    """
    state = get(candidate_id)
    if not state:
        raise HTTPException(404, f"Candidate '{candidate_id}' not found.")

    from agents.hr_agent import generate_next_steps_advice
    from utils.progress import calculate_progress

    try:
        advice = generate_next_steps_advice(state)
    except EnvironmentError as e:
        raise HTTPException(status_code=500, detail=str(e))

    return AdviceResponse(
        candidate_id=candidate_id,
        stage=state.stage.value,
        progress_percent=calculate_progress(state),
        advice=advice,
    )