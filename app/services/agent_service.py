"""
app/services/agent_service.py
───────────────────────────────
Agent Layer — LangChain ReAct / Tool-Calling Agent.

Architecture
------------
┌───────────────────────────────────────────────────────┐
│  LangChain Agent (OpenAI Tool-Calling)                │
│  ┌─────────────────────────────────────────────────┐  │
│  │  System Prompt  (internal KB priority)          │  │
│  └─────────────────────────────────────────────────┘  │
│  ┌─────────────────────────────────────────────────┐  │
│  │  Tools: [internal_knowledge_base]               │  │
│  └─────────────────────────────────────────────────┘  │
│  ┌─────────────────────────────────────────────────┐  │
│  │  Memory: RedisChatMessageHistory (per session)  │  │
│  └─────────────────────────────────────────────────┘  │
└───────────────────────────────────────────────────────┘

The agent uses ``RunnableWithMessageHistory`` so that every invocation
automatically loads/saves history from/to Redis.
"""

from __future__ import annotations

from langchain.agents import AgentExecutor, create_tool_calling_agent
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.runnables.history import RunnableWithMessageHistory

from app.core.config import get_settings
from app.core.llm_factory import get_langchain_llm
from app.infrastructure.logger import logger
from app.services.memory_service import get_message_history
from app.tools.rag_tool import get_rag_tool

# ---------------------------------------------------------------------------
# System Prompt
# ---------------------------------------------------------------------------

_SYSTEM_PROMPT = (
    "You are a helpful AI assistant for our organisation. "
    "Always prioritise using the internal_knowledge_base tool to answer "
    "questions regarding internal data, company policies, or any "
    "organisation-specific information. "
    "If the information is not found in the tool, admit that you do not know "
    "and avoid making up an answer. "
    "Be concise, professional, and friendly."
)

# ---------------------------------------------------------------------------
# Agent factory
# ---------------------------------------------------------------------------


def _build_agent_executor() -> AgentExecutor:
    """Construct the LangChain Tool-Calling Agent with the RAG tool.

    This is called once at startup and the resulting ``AgentExecutor``
    is reused for all sessions (it is stateless; state lives in Redis).
    """
    settings = get_settings()

    llm = get_langchain_llm()

    tools = [get_rag_tool()]

    # Prompt must contain:
    #   - "system"          → system instructions
    #   - "chat_history"    → placeholder for memory messages
    #   - "human" + "agent_scratchpad" → required by create_tool_calling_agent
    prompt = ChatPromptTemplate.from_messages(
        [
            ("system", _SYSTEM_PROMPT),
            MessagesPlaceholder(variable_name="chat_history"),
            ("human", "{input}"),
            MessagesPlaceholder(variable_name="agent_scratchpad"),
        ]
    )

    agent = create_tool_calling_agent(llm=llm, tools=tools, prompt=prompt)

    executor = AgentExecutor(
        agent=agent,
        tools=tools,
        verbose=False,          # set True for debugging tool traces
        handle_parsing_errors=True,
        max_iterations=8,
    )

    logger.info(
        "Agent initialised | model={model} | tools={tools}",
        model=settings.llm_model,
        tools=[t.name for t in tools],
    )
    return executor


# ---------------------------------------------------------------------------
# Singleton + history-aware runner
# ---------------------------------------------------------------------------

_agent_executor: AgentExecutor | None = None


def get_agent_executor() -> AgentExecutor:
    """Return the cached :class:`AgentExecutor` (built lazily)."""
    global _agent_executor
    if _agent_executor is None:
        _agent_executor = _build_agent_executor()
    return _agent_executor


def get_agent_with_history() -> RunnableWithMessageHistory:
    """Wrap the AgentExecutor with Redis-backed per-session memory.

    Returns
    -------
    RunnableWithMessageHistory
        A runnable that automatically loads/saves chat history from Redis.
        Invoke it with::

            agent = get_agent_with_history()
            result = await agent.ainvoke(
                {"input": user_message},
                config={"configurable": {"session_id": session_id}},
            )
    """
    executor = get_agent_executor()
    agent_with_history = RunnableWithMessageHistory(
        executor,
        get_session_history=get_message_history,
        input_messages_key="input",
        history_messages_key="chat_history",
    )
    return agent_with_history


async def run_agent(session_id: str, user_message: str) -> str:
    """High-level coroutine: run the agent and return the answer string.

    Parameters
    ----------
    session_id:
        Used to key the Redis conversation history.
    user_message:
        The user's raw input text.

    Returns
    -------
    str
        The agent's final answer.
    """
    logger.info(
        "Agent invoked | session_id={sid} | message_len={length}",
        sid=session_id,
        length=len(user_message),
    )

    agent = get_agent_with_history()
    result = await agent.ainvoke(
        {"input": user_message},
        config={"configurable": {"session_id": session_id}},
    )

    answer: str = result.get("output", "")
    logger.info(
        "Agent responded | session_id={sid} | answer_len={length}",
        sid=session_id,
        length=len(answer),
    )
    return answer
