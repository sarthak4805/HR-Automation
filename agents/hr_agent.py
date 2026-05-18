"""
HR Onboarding Chat Agent
────────────────────────
Groq-powered conversational agent that:
  1. Understands HR / candidate intent in plain English
  2. Calls onboarding graph tools to advance the workflow
  3. Generates intelligent, context-aware next-step explanations

Architecture:
  User message
    → System prompt (role + onboarding context)
    → Groq LLM (llama-3.3-70b-versatile) with tool-calling
    → Tool execution (reads/writes LangGraph state)
    → Groq LLM (final answer synthesis)
    → Next-steps advisor (separate focused call)
    → AgentResponse
"""

import json
from typing import Optional
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage, ToolMessage
from langchain_core.messages import BaseMessage

from utils.llm import get_llm
from utils.agent_tools import ONBOARDING_TOOLS
from utils.store import get
from utils.progress import get_next_steps, calculate_progress
from graphs.onboarding_graph import documents_complete, day_one_complete, daily_complete
from models.schemas import OnboardingState


# ── System prompt ──────────────────────────────────────────────────────────

HR_SYSTEM_PROMPT = """You are an intelligent HR onboarding assistant for LocalStreet.
You help both HR staff and candidates navigate the employee onboarding process.

Your responsibilities:
- Answer questions about onboarding status, missing documents, and next steps
- Update the onboarding checklist when HR or the candidate confirms an item is done
- Explain clearly what is missing and WHY it matters
- Guide the candidate through each stage in a friendly, professional tone

Onboarding stages (in order):
1. DOCUMENT_COLLECTION — pay slips, bank details, personal info
2. OFFER_INITIATED — offer letter generated and sent
3. OFFER_ACCEPTED — candidate confirms acceptance
4. DAY_ONE — HR meet, training, dept intro, contact sharing
5. ACTIVE — daily sheet, WhatsApp group (field roles), selfie policy
6. COMPLETED — fully onboarded

Rules:
- Always fetch the candidate's current status before answering questions about them
- When updating a checklist item, call the appropriate tool immediately
- Be concise but warm — this is a person's first impression of the company
- If a candidate asks "what do I need to do?" always call get_onboarding_status first
- Never make up information about a candidate's status — always use the tools
- For field role candidates, remind them about WhatsApp group and selfie policy
- Pay slip rule: either 6 months pay slips OR relieving letter + 3 months pay slips

You have access to tools to read and update the onboarding state.
Always use them rather than guessing."""


# ── Next-steps advisor ─────────────────────────────────────────────────────

ADVISOR_SYSTEM_PROMPT = """You are an HR onboarding advisor.
Given the current onboarding state, write a clear, warm, and actionable explanation
of what needs to happen next and WHY each step matters.

Format your response as:
- A one-sentence current status summary
- A numbered list of next actions (max 4), each with:
  * The action itself
  * One sentence explaining why it matters or what happens after
- A closing encouraging line

Keep it under 200 words. Be specific, not generic."""


def generate_next_steps_advice(state: OnboardingState) -> str:
    """
    Use Groq to generate an intelligent, human-readable next-steps explanation
    based on the current onboarding state.
    """
    llm = get_llm(tier="smart", temperature=0.4)

    progress    = calculate_progress(state)
    next_steps  = get_next_steps(state)
    doc_done    = documents_complete(state)
    d1_done     = day_one_complete(state)
    daily_done  = daily_complete(state)

    context = f"""
Candidate: {state.candidate_id}
Role type: {state.role_type}
Current stage: {state.stage.value}
Progress: {progress}%
Documents complete: {doc_done}
Day 1 complete: {d1_done}
Daily setup complete: {daily_done}
Offer issued: {state.offer_letter_issued}
Offer accepted: {state.offer_accepted}
Pending items: {json.dumps(next_steps, indent=2)}
Recent notes: {json.dumps(state.notes[-3:], indent=2)}
"""

    messages = [
        SystemMessage(content=ADVISOR_SYSTEM_PROMPT),
        HumanMessage(content=f"Generate next-steps advice for this onboarding state:\n{context}"),
    ]

    response = llm.invoke(messages)
    return response.content


# ── Tool execution ─────────────────────────────────────────────────────────

def _execute_tool_call(tool_call: dict) -> str:
    """Find and execute the tool requested by the LLM."""
    tool_name = tool_call["name"]
    tool_args = tool_call["args"]

    tool_map = {t.name: t for t in ONBOARDING_TOOLS}
    tool_fn  = tool_map.get(tool_name)

    if not tool_fn:
        return json.dumps({"error": f"Unknown tool: {tool_name}"})

    try:
        result = tool_fn.invoke(tool_args)
        return json.dumps(result) if not isinstance(result, str) else result
    except Exception as e:
        return json.dumps({"error": str(e)})


# ── Main agent ─────────────────────────────────────────────────────────────

class HRChatAgent:
    """
    Stateless chat agent — callers manage conversation history externally.
    Pass the full message history on each turn for multi-turn conversations.
    """

    def __init__(self, tier: str = "smart"):
        self.llm   = get_llm(tier=tier, temperature=0.3)
        self.tools = ONBOARDING_TOOLS
        self.llm_with_tools = self.llm.bind_tools(self.tools)

    def chat(
        self,
        user_message: str,
        history: Optional[list[BaseMessage]] = None,
        candidate_id: Optional[str] = None,
    ) -> "AgentResponse":
        """
        Process one conversational turn.

        Args:
            user_message:  The latest message from HR or the candidate
            history:       Previous messages in this conversation (for multi-turn)
            candidate_id:  If provided, injects current status into system prompt

        Returns:
            AgentResponse with reply text, tool calls made, and optional next-steps advice
        """
        history = history or []

        # Inject candidate context into system prompt if ID is known
        system_content = HR_SYSTEM_PROMPT
        if candidate_id:
            state = get(candidate_id)
            if state:
                from utils.progress import calculate_progress
                system_content += f"""

Current candidate context (auto-loaded):
  ID: {state.candidate_id}
  Stage: {state.stage.value}
  Progress: {calculate_progress(state)}%
  Role: {state.role_type}
  Offer issued: {state.offer_letter_issued}
  Offer accepted: {state.offer_accepted}"""

        messages: list[BaseMessage] = [
            SystemMessage(content=system_content),
            *history,
            HumanMessage(content=user_message),
        ]

        tools_called = []
        max_iterations = 5  # prevent infinite tool loops

        for _ in range(max_iterations):
            response = self.llm_with_tools.invoke(messages)
            messages.append(response)

            # No tool calls → final answer ready
            if not response.tool_calls:
                break

            # Execute each tool the LLM requested
            for tool_call in response.tool_calls:
                result = _execute_tool_call(tool_call)
                tools_called.append({
                    "tool":   tool_call["name"],
                    "args":   tool_call["args"],
                    "result": json.loads(result) if result.startswith("{") else result,
                })
                messages.append(
                    ToolMessage(content=result, tool_call_id=tool_call["id"])
                )

        final_reply = response.content or "I've updated the onboarding record."

        # Generate next-steps advice if a candidate is involved and state exists
        advice = None
        effective_id = candidate_id or _extract_candidate_id_from_tools(tools_called)
        if effective_id:
            state = get(effective_id)
            if state:
                advice = generate_next_steps_advice(state)

        return AgentResponse(
            reply=final_reply,
            tools_called=tools_called,
            next_steps_advice=advice,
            updated_history=messages,
        )


def _extract_candidate_id_from_tools(tools_called: list[dict]) -> Optional[str]:
    """Pull candidate_id from tool results so we can load state for advice."""
    for t in tools_called:
        result = t.get("result", {})
        if isinstance(result, dict) and "candidate_id" in result:
            return result["candidate_id"]
    return None


# ── Response model ─────────────────────────────────────────────────────────

class AgentResponse:
    def __init__(
        self,
        reply: str,
        tools_called: list[dict],
        next_steps_advice: Optional[str],
        updated_history: list[BaseMessage],
    ):
        self.reply             = reply
        self.tools_called      = tools_called
        self.next_steps_advice = next_steps_advice
        self.updated_history   = updated_history

    def to_dict(self) -> dict:
        return {
            "reply":             self.reply,
            "tools_called":      self.tools_called,
            "next_steps_advice": self.next_steps_advice,
        }