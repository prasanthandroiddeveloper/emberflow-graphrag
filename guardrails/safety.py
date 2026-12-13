"""Calls to the two Groq safety models used by the guardrails middleware.

- Prompt Guard (meta-llama/llama-prompt-guard-2-86m): a small classifier that returns a
  score 0..1 for "this text is a prompt injection / jailbreak". Normal questions score ~0.001,
  attacks ~0.999.
- Safeguard (openai/gpt-oss-safeguard-20b): reads a policy (guardrails/policy.py) and labels
  the text SAFE or a violation category, as JSON.
"""
import json
import os

from groq import Groq

from guardrails.policy import INPUT_POLICY, OUTPUT_POLICY
from retrieval.config import groq_key

PROMPT_GUARD_MODEL = os.environ.get("PROMPT_GUARD_MODEL") or "meta-llama/llama-prompt-guard-2-86m"
SAFEGUARD_MODEL = os.environ.get("SAFEGUARD_MODEL") or "openai/gpt-oss-safeguard-20b"
INJECTION_THRESHOLD = 0.5

_client = None


def _groq():
    global _client
    if _client is None:
        _client = Groq(api_key=groq_key(), max_retries=4, timeout=30)
    return _client


def injection_score(text):
    """Probability (0..1) that `text` is a prompt injection or jailbreak."""
    reply = _groq().chat.completions.create(
        model=PROMPT_GUARD_MODEL, messages=[{"role": "user", "content": text}], max_completion_tokens=20,
    ).choices[0].message.content
    try:
        return float(reply)
    except (TypeError, ValueError):
        return 0.0


def _safeguard(policy, text):
    # Cap the reply: without max_completion_tokens Groq reserves the model's full output length
    # against the tokens-per-minute limit, and the free tier answers 413 "Request too large".
    reply = _groq().chat.completions.create(
        model=SAFEGUARD_MODEL, temperature=0, max_completion_tokens=512, reasoning_effort="low",
        messages=[{"role": "system", "content": policy}, {"role": "user", "content": text}],
    ).choices[0].message.content or ""
    try:
        start, end = reply.index("{"), reply.rindex("}") + 1
        verdict = json.loads(reply[start:end])
        return {"violation": int(verdict.get("violation", 0)) == 1,
                "category": verdict.get("category", "SAFE"),
                "rationale": verdict.get("rationale", "")}
    except ValueError:
        # Unreadable verdict: fail closed (block) so a broken check never lets content through.
        return {"violation": True, "category": "UNKNOWN", "rationale": "Safety check reply unreadable."}


def check_input(text):
    return _safeguard(INPUT_POLICY, text)


def check_output(text):
    return _safeguard(OUTPUT_POLICY, text)
