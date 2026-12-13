"""The fixed Cypher queries the copilot is allowed to run (6, for testing).

Each query is written and tested by hand. The LLM never writes Cypher:
it only picks one of these by name and fills in its one parameter
(see retrieval/tools.py). The same list feeds the "Fixed queries" tab in the UI.

Every query matches its parameter on the code OR the name, case-insensitive,
so "PMP-200", "pmp-200" and "AquaFlow 200" all work.
"""

# What the parameter of each query can be, and how to list the choices for the UI.
PARAM_KINDS = {
    "plant": {
        "label": "Plant",
        "options": "MATCH (n:Plant) RETURN n.plant_id AS id, n.name AS name ORDER BY id",
    },
    "product": {
        "label": "Product",
        "options": "MATCH (n:Product) RETURN n.product_id AS id, n.name AS name ORDER BY id",
    },
    "part": {
        "label": "Part",
        "options": "MATCH (n:Part) RETURN n.part_no AS id, n.name AS name ORDER BY id",
    },
    "supplier": {
        "label": "Supplier",
        "options": "MATCH (n:Supplier) RETURN n.supplier_id AS id, n.name AS name ORDER BY id",
    },
}

QUERIES = {
    # 1. (Plant)-[:BUILDS]->(Product)
    "products_at_plant": {
        "title": "Products built at a plant",
        "description": "List the products a plant builds. Use for questions like "
                       "'what does the Pune plant make?'.",
        "param": "plant",
        "param_help": "Plant code (e.g. PL-PUN), plant name or city",
        "cypher": """
MATCH (pl:Plant)-[:BUILDS]->(pr:Product)
WHERE toLower(pl.plant_id) = toLower($plant)
   OR toLower(pl.name) CONTAINS toLower($plant)
   OR toLower(pl.city) = toLower($plant)
RETURN pl.name AS plant, pr.product_id AS product_id, pr.name AS product
ORDER BY product_id""",
    },

    # 2. (Product)-[:CONTAINS {qty}]->(Part)
    "parts_in_product": {
        "title": "Bill of materials of a product",
        "description": "List the parts in a product and how many of each (the bill of "
                       "materials). Use for questions like 'what goes into the AquaFlow 200?'.",
        "param": "product",
        "param_help": "Product code (e.g. PMP-200) or product name",
        "cypher": """
MATCH (pr:Product)-[c:CONTAINS]->(pa:Part)
WHERE toLower(pr.product_id) = toLower($product)
   OR toLower(pr.name) CONTAINS toLower($product)
RETURN pr.name AS product, pa.part_no AS part_no, pa.name AS part, c.qty AS qty
ORDER BY part_no""",
    },

    # 3. (Supplier)-[:SUPPLIES {lead_days}]->(Part)
    "suppliers_for_part": {
        "title": "Suppliers of a part",
        "description": "List who supplies a part and their lead time in days, fastest first. "
                       "Use for questions like 'who can supply bearing 6204?'.",
        "param": "part",
        "param_help": "Part number (e.g. B-6204) or part name",
        "cypher": """
MATCH (s:Supplier)-[r:SUPPLIES]->(pa:Part)
WHERE toLower(pa.part_no) = toLower($part)
   OR toLower(pa.name) CONTAINS toLower($part)
RETURN pa.name AS part, s.supplier_id AS supplier_id, s.name AS supplier,
       r.lead_days AS lead_days
ORDER BY lead_days""",
    },

    # 4. Product -> Part <- Supplier: two hops, flags supply risk.
    "product_supply_risk": {
        "title": "Supply risk of a product",
        "description": "For each part of a product, count its suppliers and flag the risk: "
                       "NO SUPPLIER, SINGLE SOURCE or OK. Use for questions like "
                       "'is the AquaFlow 200 at supply risk?' or 'which parts are single-sourced?'.",
        "param": "product",
        "param_help": "Product code (e.g. PMP-200) or product name",
        "cypher": """
MATCH (pr:Product)-[c:CONTAINS]->(pa:Part)
WHERE toLower(pr.product_id) = toLower($product)
   OR toLower(pr.name) CONTAINS toLower($product)
OPTIONAL MATCH (s:Supplier)-[r:SUPPLIES]->(pa)
WITH pr, pa, c,
     collect(s.name + ' (' + toString(r.lead_days) + ' d)') AS suppliers,
     min(r.lead_days) AS fastest_lead_days
RETURN pr.name AS product, pa.part_no AS part_no, pa.name AS part, c.qty AS qty,
       size(suppliers) AS supplier_count, suppliers, fastest_lead_days,
       CASE size(suppliers) WHEN 0 THEN 'NO SUPPLIER'
                            WHEN 1 THEN 'SINGLE SOURCE'
                            ELSE 'OK' END AS risk
ORDER BY supplier_count, part_no""",
    },

    # 5. "Where used": Supplier -> Part <- Product <- Plant. One row per product using the part.
    "part_where_used": {
        "title": "Where a part is used and who supplies it",
        "description": "For a part: its part number, its suppliers with lead days, and every product "
                       "that uses it with the plants that build that product. Use for questions like "
                       "'who supplies Motor 2.0 and which plants use it?' or 'where is B-6204 used?'.",
        "param": "part",
        "param_help": "Part number (e.g. MTR-200) or part name (e.g. Motor 2.0)",
        "cypher": """
MATCH (pa:Part)
WHERE toLower(pa.part_no) = toLower($part)
   OR toLower(pa.name) CONTAINS toLower($part)
OPTIONAL MATCH (s:Supplier)-[r:SUPPLIES]->(pa)
WITH pa, collect(s.name + ' (' + s.supplier_id + ', ' + toString(r.lead_days) + ' d)') AS suppliers
OPTIONAL MATCH (pr:Product)-[c:CONTAINS]->(pa)
OPTIONAL MATCH (pl:Plant)-[:BUILDS]->(pr)
RETURN pa.part_no AS part_no, pa.name AS part, suppliers,
       pr.product_id AS product_id, pr.name AS product, c.qty AS qty_per_unit,
       collect(pl.name) AS plants
ORDER BY part_no, product_id""",
    },

    # 6. "What if this supplier stops?": Supplier -> Part <- Product <- Plant, plus other suppliers
    #    of the same part. No other supplier = that product's production stops.
    "supplier_impact": {
        "title": "Impact if a supplier stops",
        "description": "What-if analysis for a supplier: the parts it supplies, whether another supplier "
                       "can cover each part, and the products and plants affected. Use for questions like "
                       "'if Moravia Motors stops supplying, which products are affected?' or "
                       "'what depends on SUP-01?'.",
        "param": "supplier",
        "param_help": "Supplier code (e.g. SUP-03) or supplier name",
        "cypher": """
MATCH (s:Supplier)-[:SUPPLIES]->(pa:Part)
WHERE toLower(s.supplier_id) = toLower($supplier)
   OR toLower(s.name) CONTAINS toLower($supplier)
OPTIONAL MATCH (alt:Supplier)-[ar:SUPPLIES]->(pa) WHERE alt <> s
WITH s, pa, collect(alt.name + ' (' + alt.supplier_id + ', ' + toString(ar.lead_days) + ' d)') AS alternates
OPTIONAL MATCH (pr:Product)-[c:CONTAINS]->(pa)
OPTIONAL MATCH (pl:Plant)-[:BUILDS]->(pr)
WITH s, pa, alternates, pr, c, collect(pl.name) AS plants
RETURN s.name AS supplier, pa.part_no AS part_no, pa.name AS part,
       CASE size(alternates) WHEN 0 THEN 'STOPS PRODUCTION'
                             ELSE 'COVERED BY ALTERNATE' END AS impact,
       alternates, pr.product_id AS product_id, pr.name AS product,
       c.qty AS qty_per_unit, plants
ORDER BY impact DESC, part_no, product_id""",
    },
}

# Every relationship in the graph, for the supply-chain map in the UI (not given to the LLM).
SUPPLY_MAP = """
MATCH (pl:Plant)-[:BUILDS]->(pr:Product)
RETURN 'BUILDS' AS rel, pl.plant_id AS a, pl.name AS a_name, pr.product_id AS b, pr.name AS b_name,
       null AS value
UNION ALL
MATCH (pr:Product)-[c:CONTAINS]->(pa:Part)
RETURN 'CONTAINS' AS rel, pr.product_id AS a, pr.name AS a_name, pa.part_no AS b, pa.name AS b_name,
       c.qty AS value
UNION ALL
MATCH (s:Supplier)-[r:SUPPLIES]->(pa:Part)
RETURN 'SUPPLIES' AS rel, s.supplier_id AS a, s.name AS a_name, pa.part_no AS b, pa.name AS b_name,
       r.lead_days AS value"""

# Counts for the dashboard tiles (not given to the LLM).
GRAPH_COUNTS = """
CALL () { MATCH (n:Plant)    RETURN count(n) AS plants }
CALL () { MATCH (n:Product)  RETURN count(n) AS products }
CALL () { MATCH (n:Part)     RETURN count(n) AS parts }
CALL () { MATCH (n:Supplier) RETURN count(n) AS suppliers }
CALL () { MATCH (p:Part) WHERE COUNT { (:Supplier)-[:SUPPLIES]->(p) } < 2
          RETURN count(p) AS at_risk_parts }
RETURN plants, products, parts, suppliers, at_risk_parts"""
