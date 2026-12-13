"""Turn the fixed queries into LangChain tools and run them.

How the LLM uses a query:
  1. Each query in cypher_queries/library.py becomes one LangChain tool: its name, its
     description and its one parameter. The agent sends these to Groq as tool definitions.
  2. Groq does not run anything. It answers "call products_at_plant with plant='Pune'".
  3. The tool runs that query's fixed Cypher on Neo4j (read-only) with that value.
So the LLM only chooses a query and a value; the Cypher itself is always ours.
"""
import json

from langchain_core.tools import StructuredTool
from pydantic import Field, create_model

from cypher_queries import QUERIES
from retrieval.neo4j_client import run_read


def run_tool(name, args):
    """Run fixed query `name` with the value the LLM (or the UI) gave. Returns a dict."""
    if name not in QUERIES:
        return {"tool": name, "error": f"Unknown query '{name}'", "cypher": "", "params": args, "rows": []}
    q = QUERIES[name]
    value = str(args.get(q["param"], "")).strip()
    params = {q["param"]: value}
    if not value:
        return {"tool": name, "error": f"Missing value for '{q['param']}'",
                "cypher": q["cypher"].strip(), "params": params, "rows": []}
    rows = run_read(q["cypher"], params)
    return {"tool": name, "title": q["title"], "cypher": q["cypher"].strip(), "params": params, "rows": rows}


def _make_tool(name, q):
    args_schema = create_model(f"{name}_args", **{q["param"]: (str, Field(description=q["param_help"]))})

    def _run(**kwargs):
        result = run_tool(name, kwargs)
        # content: what the LLM reads.  artifact: the full result (Cypher, rows) for the UI.
        content = json.dumps({"rows": result["rows"], "error": result.get("error")}, default=str)
        return content, result

    return StructuredTool.from_function(
        func=_run, name=name, description=q["description"],
        args_schema=args_schema, response_format="content_and_artifact",
    )


def langchain_tools():
    return [_make_tool(name, q) for name, q in QUERIES.items()]
