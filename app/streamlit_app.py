"""Emberflow Industries - Plant Copilot (Streamlit UI).

Run in Docker:  docker compose up -d --build copilot    then open http://localhost:8501

Style: ISA-101 high-performance HMI. Calm grey surfaces, one steel-blue accent for interaction,
the ember brand colour only in the logo, and green / amber / red reserved for status.
"""
import html
import sys
import time
from collections import defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))  # so "cypher_queries" and "retrieval" import from the project root

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from cypher_queries import GRAPH_COUNTS, PARAM_KINDS, QUERIES, SUPPLY_MAP  # noqa: E402
from retrieval.config import groq_key, groq_model  # noqa: E402
from retrieval.neo4j_client import is_connected, run_read  # noqa: E402
from retrieval.tools import run_tool  # noqa: E402

COMPANY = "Emberflow Industries"
st.set_page_config(page_title=f"{COMPANY} · Plant Copilot",
                   page_icon=":material/precision_manufacturing:", layout="wide")

# ---------------------------------------------------------------- style
st.markdown("""
<style>
:root { --bg:#EEF1F4; --panel:#FFFFFF; --line:#D5DAE0; --line2:#E6E9ED; --text:#1F2933; --muted:#5F6B76;
        --accent:#2F5D8A; --accent-soft:#E6EEF6; --ok:#2E7D32; --warn:#B7791F; --alarm:#C62828;
        --ember:#E0662B; --head1:#1A232A; --head2:#2C3A45; }
.stApp { background: var(--bg); }
.block-container { padding-top: 1.2rem; padding-bottom: 2rem; max-width: 1400px; }
header[data-testid="stHeader"] { background: transparent; }
#MainMenu, footer { visibility: hidden; }

/* header */
.ef-header { background: linear-gradient(120deg, var(--head1) 0%, var(--head2) 100%); color:#fff;
             border-radius: 10px; padding: 16px 22px; display:flex; justify-content:space-between;
             align-items:center; flex-wrap:wrap; gap:12px; position:relative; overflow:hidden;
             box-shadow: 0 2px 6px rgba(16,24,32,.18); }
.ef-header:after { content:""; position:absolute; left:0; right:0; bottom:0; height:3px;
                   background: linear-gradient(90deg, var(--ember), #F3A65A 40%, transparent 85%); }
.ef-brand { display:flex; align-items:center; gap:14px; }
.ef-company { font-size:.7rem; letter-spacing:.18em; text-transform:uppercase; color:#AFC0CC; }
.ef-title { font-size:1.35rem; font-weight:650; letter-spacing:.01em; line-height:1.2; }
.ef-tagline { font-size:.78rem; color:#90A4AE; }
.ef-chips { display:flex; gap:8px; flex-wrap:wrap; justify-content:flex-end; }
.ef-chip { display:inline-flex; align-items:center; gap:7px; background:rgba(255,255,255,.07);
           border:1px solid rgba(255,255,255,.12); color:#E3E9ED; padding:5px 11px; border-radius:999px;
           font-size:.74rem; white-space:nowrap; }
.ef-dot { width:8px; height:8px; border-radius:50%; display:inline-block; box-shadow:0 0 0 3px rgba(255,255,255,.06); }
.ef-time { font-size:.7rem; color:#90A4AE; text-align:right; margin-top:6px; }

/* KPI tiles */
.ef-kpi { background:var(--panel); border:1px solid var(--line); border-radius:10px; padding:14px 16px;
          display:flex; gap:14px; align-items:center; box-shadow:0 1px 2px rgba(16,24,32,.04); height:100%; }
.ef-kpi-icon { width:42px; height:42px; border-radius:9px; background:var(--accent-soft); color:var(--accent);
               display:flex; align-items:center; justify-content:center; flex-shrink:0; }
.ef-kpi.warn { border-color:#E8C77A; background:linear-gradient(180deg,#FFFDF7,#FFFFFF); }
.ef-kpi.warn .ef-kpi-icon { background:#FFF1D6; color:var(--warn); }
.ef-kpi.ok .ef-kpi-icon { background:#E8F5E9; color:var(--ok); }
.ef-kpi-label { font-size:.68rem; text-transform:uppercase; letter-spacing:.1em; color:var(--muted); font-weight:600; }
.ef-kpi-value { font-size:1.75rem; font-weight:650; color:var(--text); line-height:1.1; font-variant-numeric:tabular-nums; }
.ef-kpi-note { font-size:.72rem; color:var(--muted); }
.ef-badge { display:inline-block; font-size:.62rem; font-weight:700; letter-spacing:.08em; padding:2px 7px;
            border-radius:4px; margin-left:6px; vertical-align:middle; }
.ef-badge.warn { background:#FFF1D6; color:#8A5A00; }
.ef-badge.ok { background:#E8F5E9; color:var(--ok); }

/* tabs */
div[data-baseweb="tab-list"] { gap:4px; border-bottom:1px solid var(--line); }
button[data-baseweb="tab"] { padding:8px 18px !important; border-radius:8px 8px 0 0; }
button[data-baseweb="tab"] p { font-weight:600; letter-spacing:.01em; }
button[data-baseweb="tab"][aria-selected="true"] { background:var(--panel); border:1px solid var(--line);
                                                    border-bottom-color:var(--panel); }
div[data-baseweb="tab-highlight"] { background-color:var(--accent) !important; }

/* panels and text */
.ef-section { font-size:.72rem; text-transform:uppercase; letter-spacing:.12em; color:var(--muted);
              font-weight:700; margin:16px 0 8px; display:flex; align-items:center; gap:8px; }
.ef-section:after { content:""; flex:1; height:1px; background:var(--line); }
.ef-card { background:var(--panel); border:1px solid var(--line); border-radius:10px; padding:14px 16px;
           box-shadow:0 1px 2px rgba(16,24,32,.04); }
.ef-q { display:flex; gap:10px; align-items:flex-start; font-weight:600; color:var(--text); margin-bottom:8px; }
.ef-q-badge { background:var(--accent); color:#fff; font-size:.68rem; font-weight:700; border-radius:5px;
              padding:2px 7px; margin-top:2px; }
.ef-pills { display:flex; gap:6px; flex-wrap:wrap; margin-top:10px; }
.ef-pill { font-size:.72rem; color:var(--muted); background:#F3F5F7; border:1px solid var(--line2);
           border-radius:999px; padding:3px 10px; }
.ef-pill b { color:var(--text); font-weight:600; }
.ef-pill.ok { background:#E8F5E9; border-color:#C8E6C9; color:var(--ok); }
.ef-pill.warn { background:#FFF4E0; border-color:#F3DBA6; color:#8A5A00; }
.ef-pill.alarm { background:#FDECEA; border-color:#F5C2BE; color:var(--alarm); }
.ef-notice { background:#FFF8E6; border:1px solid #E8C77A; border-left:4px solid var(--warn);
             padding:10px 16px; border-radius:8px; color:#5C4410; font-size:.88rem; }
.ef-alarm { background:#FDECEA; border:1px solid #F1B5B0; border-left:4px solid var(--alarm);
            padding:12px 16px; border-radius:8px; color:#7A1B1B; }
.ef-meta { font-size:.78rem; color:var(--muted); }
.ef-meta code { color:var(--accent); }
.ef-rail { display:flex; align-items:center; gap:10px; padding:7px 0; border-bottom:1px solid var(--line2);
           font-size:.84rem; color:var(--text); }
.ef-rail:last-child { border-bottom:none; }
.ef-rail small { display:block; color:var(--muted); font-size:.72rem; }
.ef-legend { display:flex; gap:16px; flex-wrap:wrap; font-size:.78rem; color:var(--muted); margin-top:6px; }
.ef-swatch { display:inline-block; width:12px; height:12px; border-radius:3px; margin-right:6px; vertical-align:-2px;
             border:1.5px solid; }
.ef-footer { margin-top:28px; padding-top:10px; border-top:1px solid var(--line); font-size:.72rem;
             color:var(--muted); display:flex; justify-content:space-between; flex-wrap:wrap; gap:8px; }

/* buttons */
div[data-testid="stButton"] button { justify-content:flex-start; text-align:left; background:var(--panel);
                                     border:1px solid var(--line); border-radius:8px; }
div[data-testid="stButton"] button > div, div[data-testid="stButton"] button p { justify-content:flex-start;
                                                                                text-align:left; width:100%; }
div[data-testid="stButton"] button:hover { border-color:var(--accent); color:var(--accent); }
div[data-testid="stExpander"] details { background:var(--panel); border-radius:10px; }
</style>
""", unsafe_allow_html=True)

# ---------------------------------------------------------------- icons (inline SVG, stroke = currentColor)
_ICON_PATHS = {
    "plant": '<path d="M3 21V10l6 4v-4l6 4V5h6v16z"/><path d="M7 17h2M12 17h2M17 17h1"/>',
    "product": '<path d="M12 3l8 4.5v9L12 21l-8-4.5v-9z"/><path d="M12 12l8-4.5M12 12v9M12 12L4 7.5"/>',
    "part": '<circle cx="12" cy="12" r="3.2"/><path d="M12 2.5v3M12 18.5v3M2.5 12h3M18.5 12h3'
            'M5.3 5.3l2.1 2.1M16.6 16.6l2.1 2.1M5.3 18.7l2.1-2.1M16.6 7.4l2.1-2.1"/>',
    "supplier": '<path d="M2.5 6.5h11v9h-11z"/><path d="M13.5 9.5h4l3 3.2v2.8h-7"/>'
                '<circle cx="6.5" cy="17.5" r="1.8"/><circle cx="17" cy="17.5" r="1.8"/>',
    "risk": '<path d="M12 3.5l9.5 16.5h-19z"/><path d="M12 10v4.5M12 17.2v.3"/>',
}


def icon(name, size=22):
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
            f'stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">{_ICON_PATHS[name]}</svg>')


LOGO = """<svg width="40" height="40" viewBox="0 0 40 40"><defs><linearGradient id="ef" x1="0" y1="1" x2="0" y2="0">
<stop offset="0" stop-color="#E0662B"/><stop offset="1" stop-color="#F6B26B"/></linearGradient></defs>
<rect width="40" height="40" rx="9" fill="#26333D" stroke="rgba(255,255,255,.12)"/>
<path d="M20 7c3.6 5.6 9.5 9 9.5 16.2a9.5 9.5 0 0 1-19 0c0-3.6 1.9-6.4 4-8.5.3 2.6 1.5 4.4 3.5 5-1-4.6.4-8.8 2-12.7z"
 fill="url(#ef)"/><path d="M14 27c2.2 1.4 4 1.4 6 0s3.8-1.4 6 0" stroke="#26333D" stroke-width="1.8"
 fill="none" stroke-linecap="round"/></svg>"""

RISK_STYLE = {
    "NO SUPPLIER": "background-color:#FDECEA; color:#C62828; font-weight:600",
    "SINGLE SOURCE": "background-color:#FFF4E0; color:#8A5A00; font-weight:600",
    "OK": "background-color:#E8F5E9; color:#2E7D32; font-weight:600",
    "STOPS PRODUCTION": "background-color:#FDECEA; color:#C62828; font-weight:600",
    "COVERED BY ALTERNATE": "background-color:#FFF4E0; color:#8A5A00; font-weight:600",
}
STATUS_COLUMNS = ["risk", "impact"]  # columns coloured by RISK_STYLE

RAIL_LABELS = {
    "pii_masking": "PII masking (question)",
    "prompt_injection": "Prompt injection",
    "input_safety": "Content safety + topic",
    "output_safety": "Output safety",
    "pii_masking_output": "PII masking (answer)",
}
RAIL_STYLE = {
    "pass": "background-color:#E8F5E9; color:#2E7D32; font-weight:600",
    "masked": "background-color:#FFF4E0; color:#8A5A00; font-weight:600",
    "block": "background-color:#FDECEA; color:#C62828; font-weight:600",
}


# ---------------------------------------------------------------- data helpers (cached)
@st.cache_data(ttl=30, show_spinner=False)
def neo4j_up():
    return is_connected()


@st.cache_data(ttl=60, show_spinner=False)
def graph_counts():
    return run_read(GRAPH_COUNTS)[0]


@st.cache_data(ttl=60, show_spinner=False)
def param_options(kind):
    return run_read(PARAM_KINDS[kind]["options"])


@st.cache_data(ttl=60, show_spinner=False)
def supply_map_rows():
    return run_read(SUPPLY_MAP)


def chip(label, colour):
    return f'<span class="ef-chip"><span class="ef-dot" style="background:{colour}"></span>{label}</span>'


def section(title):
    st.markdown(f'<div class="ef-section">{title}</div>', unsafe_allow_html=True)


def show_table(rows):
    if not rows:
        st.markdown('<div class="ef-meta">No rows found for this value.</div>', unsafe_allow_html=True)
        return
    df = pd.DataFrame(rows)
    df = df.map(lambda v: (", ".join(v) or "—") if isinstance(v, list) else ("—" if v is None else v))
    status = [c for c in STATUS_COLUMNS if c in df.columns]
    if status:
        st.dataframe(df.style.map(lambda v: RISK_STYLE.get(v, ""), subset=status),
                     hide_index=True, width="stretch")
    else:
        st.dataframe(df, hide_index=True, width="stretch")


def show_result(result):
    params = ", ".join(f"{k} = <code>{html.escape(str(v))}</code>" for k, v in result["params"].items())
    st.markdown(f'<div class="ef-meta">Query <code>{result["tool"]}</code> · {params} · '
                f'{len(result["rows"])} row(s)</div>', unsafe_allow_html=True)
    if result.get("error"):
        st.markdown(f'<div class="ef-alarm">{html.escape(result["error"])}</div>', unsafe_allow_html=True)
        return
    show_table(result["rows"])
    with st.expander("Cypher used"):
        st.code(result["cypher"], language="cypher")


def show_guardrails(rails):
    df = pd.DataFrame([{"check": RAIL_LABELS.get(g["rail"], g["rail"]), "result": g["result"].upper(),
                        "detail": g["detail"]} for g in rails])
    st.dataframe(df.style.map(lambda v: RAIL_STYLE.get(v.lower(), ""), subset=["result"]),
                 hide_index=True, width="stretch")


def supply_map_dot(rows):
    """Graphviz DOT for Plants -> Products -> Parts <- Suppliers, parts coloured by supply risk."""
    names, kinds = {}, {}
    suppliers_per_part = defaultdict(int)
    edges = []
    for r in rows:
        if r["rel"] == "BUILDS":
            kinds[r["a"]], kinds[r["b"]] = "plant", "product"
            edges.append(f'"{r["a"]}" -> "{r["b"]}"')
        elif r["rel"] == "CONTAINS":
            kinds[r["a"]], kinds[r["b"]] = "product", "part"
            edges.append(f'"{r["a"]}" -> "{r["b"]}" [label="  ×{r["value"]}  "]')
        else:  # SUPPLIES: drawn part -> supplier with the arrow reversed, so suppliers sit on the right
            kinds[r["a"]], kinds[r["b"]] = "supplier", "part"
            suppliers_per_part[r["b"]] += 1
            edges.append(f'"{r["b"]}" -> "{r["a"]}" [dir=back, label="  {r["value"]} d  ", style=dashed]')
        names[r["a"]], names[r["b"]] = r["a_name"], r["b_name"]

    def node(code):
        kind = kinds[code]
        fill, border = {"plant": ("#E6EEF6", "#2F5D8A"), "product": ("#FFFFFF", "#455A64"),
                        "supplier": ("#F1F3F5", "#78909C")}.get(kind, ("#FFFFFF", "#455A64"))
        if kind == "part":
            n = suppliers_per_part.get(code, 0)
            fill, border = [("#FDECEA", "#C62828"), ("#FFF4E0", "#B7791F")][n] if n < 2 else ("#E8F5E9", "#2E7D32")
        label = f'<<b>{html.escape(code)}</b><br/><font point-size="9" color="#5F6B76">{html.escape(names[code])}</font>>'
        return f'"{code}" [label={label}, fillcolor="{fill}", color="{border}"]'

    clusters = []
    for kind, title in [("plant", "PLANTS"), ("product", "PRODUCTS"), ("part", "PARTS"), ("supplier", "SUPPLIERS")]:
        members = "\n    ".join(node(c) for c in kinds if kinds[c] == kind)
        clusters.append(f'subgraph cluster_{kind} {{ label="{title}"; {members} }}')
    return f"""digraph G {{
  rankdir=LR; bgcolor="transparent"; nodesep=0.35; ranksep=0.9; pad=0.2;
  graph [fontname="Helvetica", fontsize=10, fontcolor="#5F6B76", style="rounded,dashed", color="#C9CED4"];
  node [shape=box, style="rounded,filled", fontname="Helvetica", fontsize=11, penwidth=1.6, margin="0.18,0.08"];
  edge [color="#8A99A6", arrowsize=0.7, fontname="Helvetica", fontsize=9, fontcolor="#5F6B76"];
  {chr(10).join(clusters)}
  {chr(10).join(edges)}
}}"""


# ---------------------------------------------------------------- header
connected = neo4j_up()
llm_ready = groq_key() is not None
now = datetime.now().strftime("%d %b %Y · %H:%M")
st.markdown(f"""
<div class="ef-header">
  <div class="ef-brand">{LOGO}
    <div><div class="ef-company">{COMPANY}</div>
         <div class="ef-title">Plant Copilot</div>
         <div class="ef-tagline">Supply-chain digital twin · knowledge graph + LLM</div></div>
  </div>
  <div><div class="ef-chips">
      {chip("Neo4j connected" if connected else "Neo4j offline", "#4CAF50" if connected else "#E53935")}
      {chip(f"LLM · {groq_model()}" if llm_ready else "LLM not configured", "#4CAF50" if llm_ready else "#F9A825")}
      {chip("Guardrails on" if llm_ready else "Guardrails off", "#4CAF50" if llm_ready else "#90A4AE")}
    </div><div class="ef-time">{now}</div></div>
</div>""", unsafe_allow_html=True)

if not connected:
    st.markdown('<div class="ef-alarm" style="margin-top:14px"><b>Cannot reach Neo4j.</b> '
                'Check NEO4J_URI, NEO4J_USERNAME and NEO4J_PASSWORD in .env, and that the Aura '
                'instance is running.</div>', unsafe_allow_html=True)
    st.stop()

# ---------------------------------------------------------------- KPI tiles
c = graph_counts()
at_risk = c["at_risk_parts"]
tiles = [
    ("plant", "Plants", c["plants"], "", "manufacturing sites"),
    ("product", "Products", c["products"], "", "pump models"),
    ("part", "Parts", c["parts"], "", "in bills of materials"),
    ("supplier", "Suppliers", c["suppliers"], "", "active vendors"),
    ("risk", "Parts at supply risk", at_risk, "warn" if at_risk else "ok", "fewer than 2 suppliers"),
]
st.write("")
for col, (ic, label, value, cls, note) in zip(st.columns(len(tiles)), tiles):
    badge = ""
    if ic == "risk":
        badge = '<span class="ef-badge warn">ATTENTION</span>' if at_risk else '<span class="ef-badge ok">OK</span>'
    col.markdown(f'<div class="ef-kpi {cls}"><div class="ef-kpi-icon">{icon(ic)}</div><div>'
                 f'<div class="ef-kpi-label">{label}</div>'
                 f'<div class="ef-kpi-value">{value}{badge}</div><div class="ef-kpi-note">{note}</div>'
                 f'</div></div>', unsafe_allow_html=True)

st.write("")
tab_ask, tab_map, tab_fixed, tab_onto = st.tabs(
    ["Ask the copilot", "Supply-chain map", "Fixed queries", "Ontology & guardrails"])

# ---------------------------------------------------------------- tab 1: ask
EXAMPLES = [
    "What does the Pune plant build?",
    "What goes into the AquaFlow 200?",
    "Who can supply bearing 6204 fastest?",
    "Is the AquaFlow 120 at supply risk?",
    "Who supplies Motor 2.0 and which plants use it?",
    "If Moravia Motors stops supplying, which products are affected?",
]

with tab_ask:
    main, side = st.columns([5, 2], gap="large")

    with side:
        section("Try asking")
        for ex in EXAMPLES:
            if st.button(ex, width="stretch", disabled=not llm_ready, key=f"ex_{ex}"):
                st.session_state.question = ex
        section("Active guardrails")
        rails_info = [
            ("PII masking", "email, phone, card, IP, IBAN"),
            ("Prompt injection", "llama-prompt-guard-2-86m"),
            ("Content safety + topic", "gpt-oss-safeguard-20b"),
            ("Output safety", "gpt-oss-safeguard-20b"),
        ]
        dot = "#4CAF50" if llm_ready else "#90A4AE"
        st.markdown('<div class="ef-card">' + "".join(
            f'<div class="ef-rail"><span class="ef-dot" style="background:{dot}"></span>'
            f'<div>{name}<small>{detail}</small></div></div>' for name, detail in rails_info) + "</div>",
            unsafe_allow_html=True)

    with main:
        if not llm_ready:
            st.markdown('<div class="ef-notice"><b>LLM not configured.</b> Add <code>GROQ_API_KEY</code> '
                        'to .env and restart the copilot to ask questions in plain English. '
                        'The <b>Fixed queries</b> tab works without it.</div>', unsafe_allow_html=True)

        section("Ask a question")
        with st.form("ask", clear_on_submit=False, border=False):
            q_col, b_col = st.columns([6, 1], vertical_alignment="bottom")
            question = q_col.text_input("Question", key="question", disabled=not llm_ready,
                                        label_visibility="collapsed",
                                        placeholder="Ask about plants, products, parts or suppliers…")
            submitted = b_col.form_submit_button("Ask", type="primary", width="stretch", disabled=not llm_ready)

        if "history" not in st.session_state:
            st.session_state.history = []

        if submitted and question.strip():
            from retrieval.copilot import ask  # imported here so the page loads without the LLM packages
            with st.spinner("Checking guardrails, choosing a query and reading the graph…"):
                started = time.perf_counter()
                try:
                    entry = {"q": question.strip(), **ask(question.strip())}
                except Exception as exc:  # show the error in the page, not a stack trace
                    entry = {"q": question.strip(), "answer": "", "steps": [], "error": str(exc)}
                entry["elapsed"] = time.perf_counter() - started
                st.session_state.history.insert(0, entry)

        if not st.session_state.history:
            st.markdown('<div class="ef-card ef-meta">Answers appear here. Every answer shows the fixed '
                        'query that was run, its rows, and the guardrail checks.</div>', unsafe_allow_html=True)

        for i, item in enumerate(st.session_state.history):
            section("Latest answer" if i == 0 else "Earlier answer")
            if item.get("error"):
                st.markdown(f'<div class="ef-alarm"><div class="ef-q">{html.escape(item["q"])}</div>'
                            f'{html.escape(item["error"])}</div>', unsafe_allow_html=True)
                continue

            shown_q = html.escape(item.get("sent_question") or item["q"])  # PII already masked
            rails = item.get("guardrails", [])
            blocked = [g["rail"] for g in rails if g["result"] == "block"]
            masked = any(g["result"] == "masked" for g in rails)

            pills = []
            for s in item["steps"]:
                pills.append(f'<span class="ef-pill">query <b>{s["tool"]}</b></span>')
            if blocked:
                pills.append(f'<span class="ef-pill alarm">blocked · {", ".join(RAIL_LABELS.get(b, b) for b in blocked)}</span>')
            else:
                pills.append(f'<span class="ef-pill ok">{len(rails)} guardrail checks passed</span>')
            if masked:
                pills.append('<span class="ef-pill warn">personal data masked</span>')
            pills.append(f'<span class="ef-pill">{item.get("elapsed", 0):.1f} s</span>')
            pill_html = f'<div class="ef-pills">{"".join(pills)}</div>'

            if blocked:
                st.markdown(f'<div class="ef-alarm"><div class="ef-q"><span class="ef-q-badge">Q</span>'
                            f'<span>{shown_q}</span></div>{html.escape(item["answer"])}{pill_html}</div>',
                            unsafe_allow_html=True)
            else:
                with st.container(border=True):
                    st.markdown(f'<div class="ef-q"><span class="ef-q-badge">Q</span><span>{shown_q}</span></div>',
                                unsafe_allow_html=True)
                    st.markdown(item["answer"])
                    if item.get("note"):
                        st.markdown(f'<div class="ef-notice">{html.escape(item["note"])}</div>',
                                    unsafe_allow_html=True)
                    st.markdown(pill_html, unsafe_allow_html=True)

            d1, d2 = st.columns(2)
            with d1:
                if rails:
                    with st.expander("Guardrail checks"):
                        show_guardrails(rails)
            with d2:
                if item["steps"]:
                    with st.expander(f"How it was answered · {len(item['steps'])} query run(s)"):
                        for step in item["steps"]:
                            show_result(step)
                else:
                    st.markdown('<div class="ef-meta" style="padding-top:10px">0 queries run: nothing was '
                                'read from the database.</div>', unsafe_allow_html=True)

# ---------------------------------------------------------------- tab 2: supply-chain map
with tab_map:
    section("Supply-chain map")
    st.markdown('<div class="ef-meta">Every plant, product, part and supplier in the graph. '
                'Parts are coloured by how many suppliers they have; edges show quantity per pump '
                'and supplier lead time.</div>', unsafe_allow_html=True)
    with st.container(border=True):
        st.graphviz_chart(supply_map_dot(supply_map_rows()), width="content")
    st.markdown("""<div class="ef-legend">
      <span><span class="ef-swatch" style="background:#E6EEF6;border-color:#2F5D8A"></span>Plant</span>
      <span><span class="ef-swatch" style="background:#FFFFFF;border-color:#455A64"></span>Product</span>
      <span><span class="ef-swatch" style="background:#E8F5E9;border-color:#2E7D32"></span>Part · 2+ suppliers</span>
      <span><span class="ef-swatch" style="background:#FFF4E0;border-color:#B7791F"></span>Part · single source</span>
      <span><span class="ef-swatch" style="background:#FDECEA;border-color:#C62828"></span>Part · no supplier</span>
      <span><span class="ef-swatch" style="background:#F1F3F5;border-color:#78909C"></span>Supplier</span>
    </div>""", unsafe_allow_html=True)

# ---------------------------------------------------------------- tab 3: fixed queries (no LLM)
with tab_fixed:
    section("Run a fixed query")
    left, right = st.columns([1, 1])
    name = left.selectbox("Query", list(QUERIES), format_func=lambda n: QUERIES[n]["title"])
    q = QUERIES[name]
    kind = q["param"]
    options = param_options(kind)
    choice = right.selectbox(PARAM_KINDS[kind]["label"], options,
                             format_func=lambda r: f'{r["id"]} · {r["name"]}')
    st.caption(q["description"])
    if choice:
        show_result(run_tool(name, {kind: choice["id"]}))

# ---------------------------------------------------------------- tab 4: ontology & guardrails
with tab_onto:
    left, right = st.columns([3, 2], gap="large")
    with left:
        section("Graph ontology")
        text = (ROOT / "ontology.md").read_text(encoding="utf-8")
        st.markdown(text.split("## Node types", 1)[-1].split("## Rules", 1)[0]
                    .replace("## Relationship types", "**Relationship types**"))
    with right:
        section("How a question is answered")
        st.markdown(f"""
1. Your question and the **{len(QUERIES)} fixed queries** (as tools) go to the Groq LLM.
2. The LLM **picks a query** and fills in its value, e.g. `product = PMP-200`.
   It never writes Cypher itself.
3. The app runs that query's hand-written Cypher on Neo4j, **read-only**.
4. The rows go back to the LLM. It may pick another query (up to 3 rounds),
   then writes a short answer from the rows only.
""")
        section("Guardrails (LangChain middleware)")
        st.markdown("""
- **PII masking**: email, card, IP, phone and IBAN are replaced with `[REDACTED_…]` before the
  question reaches the LLM, and removed from answers.
- **Prompt injection**: `llama-prompt-guard-2-86m` scores the question; 0.5 or higher is blocked.
- **Content safety + topic**: `gpt-oss-safeguard-20b` checks it against the copilot policy
  (harmful, off-topic, misuse).
- **Output safety**: the same model checks the final answer.
- A blocked question never reaches the agent or the database.
""")
        section("Queries available to the LLM")
        for n, qq in QUERIES.items():
            st.markdown(f"- `{n}`: {qq['title']}")

# ---------------------------------------------------------------- footer
st.markdown(f"""<div class="ef-footer">
  <span>{COMPANY} · Plant Copilot · fictional demo data</span>
  <span>Data: Neo4j Aura (read-only) · LLM: Groq {html.escape(groq_model())} · Guardrails: LangChain middleware</span>
</div>""", unsafe_allow_html=True)
