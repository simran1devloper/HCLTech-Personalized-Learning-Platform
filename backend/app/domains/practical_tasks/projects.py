"""Fully written projects. A task without an entry here still works: its requirements become milestones that have a title and nothing else.

Milestone *i* is requirement *i* of the task, so progress saved before milestones existed keeps its meaning."""
from __future__ import annotations

from typing import NamedTuple


class Milestone(NamedTuple):
    title: str
    objective: str = ""
    minutes: int = 0
    concepts: tuple[str, ...] = ()
    steps: tuple[str, ...] = ()               # detailed instructions (beginner guidance)
    expected: str = ""
    acceptance: tuple[str, ...] = ()
    hints: tuple[str, ...] = ()               # beginner guidance
    starter: str = ""                         # beginner guidance: a worked starting point
    constraints: tuple[str, ...] = ()         # minimal guidance: what a strong solution must satisfy
    resources: tuple[tuple[str, str], ...] = ()   # (title, https URL)


class Deliverable(NamedTuple):
    key: str
    label: str
    required: bool
    needs: str        # repository | links | notes | decisions | learnings | any: which part of the submission satisfies it
    hint: str = ""


PG = "https://www.postgresql.org/docs/current/"

SQL = dict(
    title="Build a Customer Sales Analytics Report",
    brief="Design a small sales database and write the queries a sales team would use to find and look after its best customers.",
    scenario="A retailer wants to understand how its customers buy. Management asks which customers spend the most, so the sales team can look after them first. "
             "You have been given nothing but an empty database.",
    outcome="A small reporting database and a set of queries that rank customers by spending, with a short note on how you made the main query faster.",
    difficulty="Intermediate",
    technologies=("SQL", "Relational databases", "Indexes"),
    milestones=(
        Milestone("Database setup", "Model customers and orders and load sample data, so there is something to analyse.", 25,
                  ("Primary and foreign keys", "CREATE TABLE", "INSERT"),
                  ("Use any relational database: SQLite, PostgreSQL or MySQL all work.",
                   "Create a customers table with an id, a name, a city and the date they joined.",
                   "Create an orders table with an id, a customer_id that refers to customers, an amount and an order date.",
                   "Insert at least 10 customers and 30 orders. Give amounts a real spread, and leave at least two customers with no orders.",
                   "Save the statements as schema.sql and seed.sql."),
                  "Both tables exist, and SELECT COUNT(*) shows at least 10 customers and 30 orders.",
                  ("customers has a primary key", "orders.customer_id is a foreign key to customers", "At least one customer has no orders",
                   "The scripts run again on an empty database without errors"),
                  ("A foreign key is written REFERENCES customers(id).", "Dates can be stored as text in ISO form, such as 2026-03-14."),
                  "CREATE TABLE customers (\n  id INTEGER PRIMARY KEY,\n  name TEXT NOT NULL,\n  city TEXT,\n  joined_on DATE\n);\n\nCREATE TABLE orders (\n  id INTEGER PRIMARY KEY,\n  customer_id INTEGER NOT NULL REFERENCES customers(id),\n  amount NUMERIC NOT NULL,\n  ordered_on DATE NOT NULL\n);",
                  ("Make both scripts safe to run twice.", "Add NOT NULL and a CHECK that amount is positive.", "Choose each column type deliberately."),
                  (("CREATE TABLE", PG + "sql-createtable.html"),)),
        Milestone("Customer spending analysis", "Show how much each customer has spent.", 30,
                  ("JOIN", "SUM", "GROUP BY", "COALESCE"),
                  ("Join customers to orders on the customer id.",
                   "Add up the amount for each customer with SUM and group by the customer.",
                   "Use a LEFT JOIN so customers without orders still appear, and show their total as 0 rather than empty.",
                   "Sort so the highest spender comes first."),
                  "One row for every customer, with the name and total_spent, highest first.",
                  ("The number of rows equals the number of customers", "Customers without orders show 0, not NULL",
                   "The sum of all totals equals SELECT SUM(amount) FROM orders"),
                  ("An INNER JOIN would leave out customers with no orders.", "COALESCE(x, 0) gives 0 when x is empty."),
                  "SELECT c.name,\n       COALESCE(SUM(o.amount), 0) AS total_spent\nFROM customers c\nLEFT JOIN orders o ON o.customer_id = c.id\nGROUP BY c.id, c.name\nORDER BY total_spent DESC;",
                  ("Explain why an INNER JOIN gives a different answer.", "Check your totals against a separate query on orders alone."),
                  (("Joins", PG + "queries-table-expressions.html#QUERIES-FROM"),)),
        Milestone("Identify top customers", "Find the customers the business should prioritise, using a rule you can defend.", 30,
                  ("GROUP BY", "HAVING", "COUNT", "WHERE compared with HAVING"),
                  ("Decide what high value means, for example a total above a set amount and at least three orders. Write the rule down.",
                   "Extend your grouped query with COUNT(*) as order_count.",
                   "Filter the groups with HAVING, because the rule depends on aggregates.",
                   "Change the threshold and check that the list changes as you expect."),
                  "A short list of customers that meet the rule, with total_spent and order_count.",
                  ("The rule is written down in a comment", "The filter on totals uses HAVING, not WHERE",
                   "You checked at least one listed customer by hand against the raw orders"),
                  ("WHERE filters rows before they are grouped. HAVING filters the groups afterwards.",),
                  "SELECT c.name, SUM(o.amount) AS total_spent, COUNT(*) AS order_count\nFROM customers c\nJOIN orders o ON o.customer_id = c.id\nGROUP BY c.id, c.name\nHAVING SUM(o.amount) > 500 AND COUNT(*) >= 3\nORDER BY total_spent DESC;",
                  ("Derive the threshold from the data instead of hard-coding it, for example above the average customer total.", "State what the rule leaves out."),
                  (("GROUP BY and HAVING", PG + "sql-select.html#SQL-HAVING"),)),
        Milestone("Query optimisation", "Add an index to the join column and explain what it changes.", 35,
                  ("EXPLAIN", "Indexes", "Query plans", "Trade-offs"),
                  ("Run EXPLAIN (EXPLAIN QUERY PLAN in SQLite) on your spending query and save the plan.",
                   "Create an index on orders(customer_id).",
                   "Run EXPLAIN again and save the second plan.",
                   "Write three to five sentences: what changed in the plan, why, and what the index costs on every insert.",
                   "Be honest if nothing changed: on a very small table the database may prefer a full scan."),
                  "Two plans, before and after, and a short written explanation.",
                  ("The index is on the column used in the join", "Both plans are included", "The explanation says whether the plan changed and why",
                   "The explanation names a cost of the index"),
                  ("The plan shows how the database finds rows: a scan reads every row, an index lookup jumps to matching ones.",),
                  "CREATE INDEX idx_orders_customer ON orders (customer_id);\n\nEXPLAIN SELECT c.name, SUM(o.amount)\nFROM customers c LEFT JOIN orders o ON o.customer_id = c.id\nGROUP BY c.id, c.name;",
                  ("Load at least 100,000 orders so the difference is measurable.", "Compare timings over repeated runs, not a single run."),
                  (("Using EXPLAIN", PG + "using-explain.html"), ("CREATE INDEX", PG + "sql-createindex.html"))),
    ),
    deliverables=(
        Deliverable("scripts", "SQL scripts", True, "links", "Schema, sample data and queries, as a link to a repository, gist or shared file"),
        Deliverable("results", "Query results", True, "links", "A link to a screenshot or file showing the output of your queries"),
        Deliverable("indexing", "Indexing explanation", True, "decisions", "Write it under Technical decisions: what you indexed, what changed and why"),
        Deliverable("summary", "Implementation summary", True, "notes", "What you built and how, in your own words"),
        Deliverable("repo", "GitHub repository", False, "repository", "If you keep the work in a repository"),
    ),
)

RICH = {"sql": SQL}
