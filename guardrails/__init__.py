"""Guardrails for the Plant Copilot, as LangChain agent middleware.

Order for every question (see guardrails/middleware.py):
  1. PII masking         emails, phones, cards, IBANs, IPs -> <EMAIL>, <PHONE>, ...   (LangChain PIIMiddleware)
  2. Prompt injection    llama-prompt-guard-2-86m score >= 0.5 -> blocked
  3. Content + topic     gpt-oss-safeguard-20b with guardrails/policy.py -> blocked if violation
  -- agent runs: Groq picks fixed queries, Neo4j answers (read-only) --
  4. Output safety       gpt-oss-safeguard-20b on the answer -> replaced if violation
  5. PII masking         on the answer
"""
