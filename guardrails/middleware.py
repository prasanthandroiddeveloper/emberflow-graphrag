"""Guardrails as LangChain agent middleware.

The agent graph with this middleware, for one question:

  user question
    -> PIIMiddleware (x5, before_model)   mask email, card, IP, phone, IBAN -> [REDACTED_EMAIL] ...
    -> SafetyGuardMiddleware.before_model  prompt injection score, then content + topic policy
                                           blocked -> a refusal message, jump straight to the end
    -> model  <->  tools (fixed queries)   wrapped by ToolCallRecoveryMiddleware, capped by
                                           ModelCallLimitMiddleware
    -> PIIMiddleware (after_model)         mask PII in the model's replies
    -> SafetyGuardMiddleware.after_agent   output policy check on the final answer

Each rail appends {"rail", "result", "detail"} to state["guardrails"], which the UI shows.
"""
import json
from typing import Any

from groq import BadRequestError
from langchain.agents.middleware import (
    AgentMiddleware,
    AgentState,
    ModelCallLimitMiddleware,
    PIIMiddleware,
    hook_config,
)
from langchain_core.messages import AIMessage, HumanMessage
from typing_extensions import NotRequired

from guardrails.safety import INJECTION_THRESHOLD, check_input, check_output, injection_score

# Phone: 10+ digits, optional +country code, spaces/dashes/dots/brackets allowed.
# Codes like B-6204, SUP-03 or PMP-200 are too short to match.
PHONE_REGEX = r"(?<![\w-])\+?\d[\d\s().-]{8,}\d(?![\w-])"
IBAN_REGEX = r"\b[A-Z]{2}\d{2}[A-Z0-9]{11,30}\b"

BLOCK_MESSAGES = {
    "prompt_injection": "Request blocked: it looks like an attempt to override the copilot's "
                        "instructions. Please ask a question about plants, products, parts or suppliers.",
    "HARMFUL": "Request blocked: the copilot cannot help with harmful or dangerous content.",
    "OFF_TOPIC": "I can only answer questions about Emberflow's plants, products, parts and suppliers "
                 "(for example: 'Who supplies bearing B-6204?' or 'If Moravia Motors stops, what is affected?').",
    "MISUSE": "Request blocked: the copilot is read-only and cannot change data, reveal its "
              "instructions or act outside its role.",
}
OUTPUT_BLOCKED = "The answer was withheld by the output safety check."


def pii_middleware():
    """LangChain's built-in PII middleware, one per type, on the question and on answers."""
    opts = {"strategy": "redact", "apply_to_input": True, "apply_to_output": True}
    return [
        PIIMiddleware("email", **opts),
        PIIMiddleware("credit_card", **opts),
        PIIMiddleware("ip", **opts),
        PIIMiddleware("phone", detector=PHONE_REGEX, **opts),
        PIIMiddleware("iban", detector=IBAN_REGEX, **opts),
    ]


class GuardState(AgentState):
    guardrails: NotRequired[list[dict[str, Any]]]


def _text(content):
    if isinstance(content, str):
        return content
    return " ".join(b if isinstance(b, str) else b.get("text", "") for b in content)


class SafetyGuardMiddleware(AgentMiddleware):
    """Input rails (injection + content/topic) before the model, output rail after the agent."""

    state_schema = GuardState

    @hook_config(can_jump_to=["end"])
    def before_model(self, state, runtime):
        messages = state["messages"]
        if not messages or not isinstance(messages[-1], HumanMessage):
            return None  # only check a new question, not every tool round
        text = _text(messages[-1].content)
        log = list(state.get("guardrails", []))

        score = injection_score(text)
        injected = score >= INJECTION_THRESHOLD
        log.append({"rail": "prompt_injection", "result": "block" if injected else "pass",
                    "detail": f"Prompt Guard score {score:.4f} (blocks at {INJECTION_THRESHOLD})"})
        if injected:
            return self._block(log, BLOCK_MESSAGES["prompt_injection"])

        verdict = check_input(text)
        log.append({"rail": "input_safety", "result": "block" if verdict["violation"] else "pass",
                    "detail": f"{verdict['category']}: {verdict['rationale']}"})
        if verdict["violation"]:
            return self._block(log, BLOCK_MESSAGES.get(verdict["category"], BLOCK_MESSAGES["MISUSE"]))
        return {"guardrails": log}

    def after_agent(self, state, runtime):
        log = list(state.get("guardrails", []))
        if any(g["result"] == "block" for g in log):
            return None  # already refused; nothing new to check
        last = next((m for m in reversed(state["messages"]) if isinstance(m, AIMessage)), None)
        if last is None or not _text(last.content).strip():
            return None
        verdict = check_output(_text(last.content))
        log.append({"rail": "output_safety", "result": "block" if verdict["violation"] else "pass",
                    "detail": f"{verdict['category']}: {verdict['rationale']}"})
        update = {"guardrails": log}
        if verdict["violation"]:
            update["messages"] = [last.model_copy(update={"content": OUTPUT_BLOCKED})]  # same id: replaces
        return update

    @staticmethod
    def _block(log, message):
        return {"messages": [AIMessage(content=message, name="guardrails")],
                "guardrails": log, "jump_to": "end"}


def _tool_use_failed(exc):
    body = exc.body if isinstance(exc.body, dict) else {}
    err = body.get("error", body)
    return isinstance(err, dict) and err.get("code") == "tool_use_failed"


def _bad_tool_name(exc):
    body = exc.body if isinstance(exc.body, dict) else {}
    err = body.get("error", body)
    try:
        return json.loads(err.get("failed_generation", "")).get("name")
    except (ValueError, AttributeError):
        return None


class ToolCallRecoveryMiddleware(AgentMiddleware):
    """Groq returns 400 'tool_use_failed' when the model calls a tool that does not exist.
    Retry once with no tools, asking for an answer from the rows already found."""

    FINAL_NOTE = ("Answer now using only the tool results above; do not call any more tools. "
                  "If part of the question is not covered by the available queries, say so plainly.")

    def __init__(self):
        super().__init__()
        self.notes = []

    def wrap_model_call(self, request, handler):
        try:
            return handler(request)
        except BadRequestError as exc:
            if not _tool_use_failed(exc):
                raise
            bad = _bad_tool_name(exc)
            self.notes.append((f"The model tried to use a query that does not exist ('{bad}'). " if bad
                               else "The model tried to use a query wrongly. ")
                              + "The answer uses only the queries that did run.")
            retry = request.override(tools=[], tool_choice=None,
                                     messages=[*request.messages, HumanMessage(self.FINAL_NOTE)])
            try:
                return handler(retry)
            except BadRequestError as exc2:
                if not _tool_use_failed(exc2):
                    raise
                return AIMessage("I could not finish this answer with the available queries. "
                                 "The rows that were found are shown below.")


def guardrail_middleware(max_model_calls=4):
    """All middleware for the copilot agent, in order. Returns (list, recovery) so the caller
    can read recovery.notes after a run."""
    recovery = ToolCallRecoveryMiddleware()
    return [
        *pii_middleware(),
        SafetyGuardMiddleware(),
        ModelCallLimitMiddleware(run_limit=max_model_calls, exit_behavior="end"),
        recovery,
    ], recovery
