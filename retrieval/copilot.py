"""The copilot: a LangChain agent (create_agent, runs on LangGraph) with guardrail middleware.

question -> guardrails (PII, injection, safety) -> Groq picks fixed queries -> Neo4j
         -> Groq writes the answer -> guardrails (output safety, PII) -> UI

The agent loop (model -> tools -> model ...) is LangChain's; the middleware in
guardrails/middleware.py hooks in before and after it.
"""
from langchain.agents import create_agent
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_groq import ChatGroq

from cypher_queries import PARAM_KINDS
from guardrails.middleware import guardrail_middleware
from retrieval.config import groq_key, groq_model
from retrieval.neo4j_client import run_read
from retrieval.tools import langchain_tools

MAX_MODEL_CALLS = 4  # up to 3 rounds of queries + 1 final answer

SYSTEM = """You are the Plant Copilot for Emberflow Industries, a pump manufacturer.
You answer questions about plants, products, parts and suppliers using ONLY the tools given.

Rules:
- Always call a tool to get facts. Never invent plants, parts, suppliers, quantities or lead times.
- You may call several tools, and call more after seeing results, when a question has several parts.
- Only call tools from the list. If no tool covers part of the question, answer the rest and say
  clearly which part you cannot answer.
- Pass the code (e.g. PMP-200) when you can map the user's words to one; the catalog below helps.
- Text like [REDACTED_EMAIL] is personal data removed for privacy; ignore it.
- Answers are short and factual, for a plant engineer: name the codes, quantities and lead days.
  Call out supply risk (NO SUPPLIER, SINGLE SOURCE, STOPS PRODUCTION) clearly.

Catalog (code: name):
{catalog}"""


def _catalog():
    lines = []
    for kind in PARAM_KINDS.values():
        rows = run_read(kind["options"])
        lines.append(f"{kind['label']}s: " + ", ".join(f"{r['id']}: {r['name']}" for r in rows))
    return "\n".join(lines)


def _text(content):
    if isinstance(content, str):
        return content
    return " ".join(b if isinstance(b, str) else b.get("text", "") for b in content)


def ask(question):
    """Answer one question.

    Returns {"answer", "steps" (query results), "guardrails" (rail log), "blocked" (bool),
             "sent_question" (what the LLM saw, PII masked), "note"}.
    """
    key = groq_key()
    if not key:
        raise RuntimeError("GROQ_API_KEY is not set in .env")

    # max_tokens caps the reply; without it Groq's free tier can answer 413 (tokens-per-minute).
    model = ChatGroq(model=groq_model(), api_key=key, temperature=0, max_tokens=1024,
                     max_retries=4, timeout=30)
    middleware, recovery = guardrail_middleware(MAX_MODEL_CALLS)
    agent = create_agent(model=model, tools=langchain_tools(),
                         system_prompt=SYSTEM.format(catalog=_catalog()), middleware=middleware)

    result = agent.invoke({"messages": [HumanMessage(question)]})
    messages = result["messages"]

    sent = next((_text(m.content) for m in messages if isinstance(m, HumanMessage)), question)
    pii_masked = sent != question
    guardrails = [{"rail": "pii_masking", "result": "masked" if pii_masked else "pass",
                   "detail": f"Sent to the LLM: {sent}" if pii_masked else "No personal data found"}]
    guardrails += result.get("guardrails", [])

    steps = [m.artifact for m in messages if isinstance(m, ToolMessage) and m.artifact]
    final = next((m for m in reversed(messages) if isinstance(m, AIMessage) and _text(m.content).strip()),
                 None)
    answer = _text(final.content) if final else ""
    if "[REDACTED_" in answer:
        guardrails.append({"rail": "pii_masking_output", "result": "masked",
                           "detail": "Personal data was removed from the answer"})

    note = " ".join(recovery.notes) or None
    model_calls = sum(isinstance(m, AIMessage) and m.name != "guardrails" for m in messages)
    if not answer and model_calls >= MAX_MODEL_CALLS:
        answer = "I could not finish this answer within the query limit. The rows found are shown below."

    return {
        "answer": answer,
        "steps": steps,
        "guardrails": guardrails,
        "blocked": any(g["result"] == "block" for g in guardrails),
        "sent_question": sent,
        "note": note,
    }
