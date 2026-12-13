# Emberflow Industries ontology (small example)

The agreed dictionary of the graph. The ETL's validate step enforces these rules,
and the load step only creates these node and relationship types.

## Node types

| Label      | Key (unique)  | Properties   | Comes from      |
|------------|---------------|--------------|-----------------|
| Plant      | plant_id      | name, city   | builds.csv      |
| Product    | product_id    | name         | builds.csv      |
| Part       | part_no       | name         | product_bom.csv |
| Supplier   | supplier_id   | name         | supplies.csv    |

## Relationship types (3)

| Relationship                     | Properties | Comes from      |
|----------------------------------|------------|-----------------|
| (Plant)-[:BUILDS]->(Product)     |            | builds.csv      |
| (Product)-[:CONTAINS]->(Part)    | qty        | product_bom.csv |
| (Supplier)-[:SUPPLIES]->(Part)   | lead_days  | supplies.csv    |

## Rules (checked in dags/etl/validate.py)

- Every code looks like `LETTERS-CODE`, for example `B-6204`, `PL-PUN`, `SUP-01`.
- Every name is filled in.
- A relationship can only join things that exist: a parts list row needs a known product,
  a supplies row needs a known part.
- Quantities are whole numbers above 0. Lead days are whole numbers.

## Later (not in the ETL yet)

- Lots and serial numbers for traceability: (Supplier)-[:SHIPPED]->(Lot)-[:USED_IN]->(Serial)
- Sub-assemblies: (Part)-[:CONTAINS]->(Part)
- Plant hierarchy by ISA-95: (Plant)-[:HAS_AREA]->(Area)-[:HAS_LINE]->(Line)-[:HAS_MACHINE]->(Machine)
