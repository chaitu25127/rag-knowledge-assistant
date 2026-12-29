import itertools
import time
from functools import lru_cache

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_groq import ChatGroq
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode

from backend import memory
from backend.agent.prompts import SYSTEM_PROMPT
from backend.config import CHAT_MODEL, get_groq_keys
from backend.observability import agent_callbacks
from backend.tools import get_tools
from backend.tools.documents import sources_from_tool_text

MAX_HISTORY_MESSAGES = 20


def build_agent_llm(api_key):
    """One Groq client for the agent.

    reasoning_effort is kept low and max_tokens small so answers come back
    quickly, which helps the latency target.
    """
    return ChatGroq(
        model=CHAT_MODEL,
        temperature=0,
        api_key=api_key,
        reasoning_effort="low",
        max_tokens=450,
    )


def message_text(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, dict) and item.get("text"):
                parts.append(item["text"])
            elif isinstance(item, str):
                parts.append(item)
        return "\n".join(parts)
    return str(content or "")


def build_agent_graph(checkpointer):
    """Build the LangGraph agent.

    The graph has two nodes:
    - agent: calls the LLM with the tools attached
    - tools: runs whatever tool calls the LLM picked

    After the agent node, if the model asked for tools we go to the tools
    node and then back to the agent. Otherwise the run ends.
    """
    tools = get_tools()
    keys = get_groq_keys()
    llm_clients = [
        build_agent_llm(api_key).bind_tools(tools) for api_key in keys
    ]
    key_rotation = itertools.count()
    tool_node = ToolNode(tools)

    def call_model(state):
        # rotate across all configured Groq keys to spread rate limits
        llm_with_tools = llm_clients[next(key_rotation) % len(llm_clients)]
        history = state["messages"][-MAX_HISTORY_MESSAGES:]
        messages = [SystemMessage(content=SYSTEM_PROMPT)] + list(history)
        response = llm_with_tools.invoke(messages)
        return {"messages": [response]}

    def next_step(state):
        last = state["messages"][-1]
        if isinstance(last, AIMessage) and last.tool_calls:
            return "tools"
        return END

    builder = StateGraph(MessagesState)
    builder.add_node("agent", call_model)
    builder.add_node("tools", tool_node)
    builder.add_edge(START, "agent")
    builder.add_conditional_edges("agent", next_step, {"tools": "tools", END: END})
    builder.add_edge("tools", "agent")
    return builder.compile(checkpointer=checkpointer)


@lru_cache(maxsize=1)
def get_agent_graph():
    return build_agent_graph(memory.checkpointer)


def collect_tool_names(messages):
    names = []
    for message in messages:
        if isinstance(message, AIMessage):
            for call in message.tool_calls or []:
                names.append(call.get("name"))
    return names


def collect_sources(messages, question):
    sources = []
    seen = set()
    for message in messages:
        if isinstance(message, ToolMessage) and message.name == "search_documents":
            text = message_text(message.content)
            for source in sources_from_tool_text(text, question):
                key = (source.get("filename"), source.get("page"), source.get("snippet"))
                if key in seen:
                    continue
                seen.add(key)
                sources.append(source)
    return sources


def final_answer(messages):
    for message in reversed(messages):
        if isinstance(message, AIMessage) and not message.tool_calls:
            text = message_text(message.content).strip()
            if text:
                return text
    return "I could not produce an answer. Please try again."


def run_agent(question, session_id=None, extra_metadata=None, tags=None, run_name="agent-chat"):
    """Run one turn of the agent and return the answer plus trace details."""
    started = time.perf_counter()
    session_id = session_id or memory.new_session_id()
    memory.ensure_session(session_id, question)

    graph = get_agent_graph()
    base_config = {"configurable": {"thread_id": session_id}}

    metadata = {"session_id": session_id}
    if extra_metadata:
        metadata.update(extra_metadata)

    config = {
        "configurable": {"thread_id": session_id},
        "recursion_limit": 10,
        "callbacks": agent_callbacks(),
        "run_name": run_name,
        "tags": ["rag-agent"] + list(tags or []),
        "metadata": metadata,
    }

    with memory.graph_lock:
        previous = graph.get_state(base_config)
        previous_count = 0
        if previous and previous.values:
            previous_count = len(previous.values.get("messages", []))

        result = graph.invoke(
            {"messages": [HumanMessage(content=question)]},
            config=config,
        )

    messages = result.get("messages", [])
    new_messages = messages[previous_count:]
    answer = final_answer(new_messages)
    tools_used = collect_tool_names(new_messages)
    sources = collect_sources(new_messages, question)
    memory.touch_session(session_id)
    latency_ms = round((time.perf_counter() - started) * 1000, 2)

    return {
        "answer": answer,
        "session_id": session_id,
        "sources": sources,
        "tools_used": tools_used,
        "latency_ms": latency_ms,
    }


def get_session_messages(session_id):
    """Rebuild the user/assistant turns stored in the SQLite checkpointer."""
    graph = get_agent_graph()
    with memory.graph_lock:
        state = graph.get_state({"configurable": {"thread_id": session_id}})
    messages = state.values.get("messages", []) if state and state.values else []

    turns = []
    pending_tools = []
    pending_sources = []
    last_question = ""

    for message in messages:
        if isinstance(message, HumanMessage):
            last_question = message_text(message.content)
            turns.append(
                {"role": "user", "content": last_question, "tools_used": [], "sources": []}
            )
            pending_tools = []
            pending_sources = []
        elif isinstance(message, AIMessage):
            for call in message.tool_calls or []:
                pending_tools.append(call.get("name"))
            content = message_text(message.content).strip()
            if content and not message.tool_calls:
                turns.append(
                    {
                        "role": "assistant",
                        "content": content,
                        "tools_used": list(pending_tools),
                        "sources": list(pending_sources),
                    }
                )
                pending_tools = []
                pending_sources = []
        elif isinstance(message, ToolMessage):
            if message.name == "search_documents":
                pending_sources.extend(
                    sources_from_tool_text(message_text(message.content), last_question)
                )

    return turns


def delete_agent_session(session_id):
    with memory.graph_lock:
        memory.delete_session_checkpoints(session_id)
    memory.delete_session_record(session_id)
