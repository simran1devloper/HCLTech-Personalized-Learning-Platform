"""Ordered modules per skill. Each module becomes its own study guide; a skill without an entry here keeps the single guide.

``concepts`` are the question-bank concept areas that measure the module: the learner's quiz accuracy on them decides how the module is written.
These are the defaults. Staff can edit them in the admin panel; edited courses are stored in the database (see ``catalogue.py``)."""
from __future__ import annotations

from dataclasses import dataclass

from app.domains.curriculum.role_courses import ROLE_COURSES
from app.domains.skill_registry.normalize import slugify


@dataclass(frozen=True)
class Module:
    key: str
    title: str
    topics: tuple[str, ...]
    concepts: tuple[str, ...]
    former_titles: tuple[str, ...] = ()      # kept after a rename, so earlier study sessions and quizzes stay linked


@dataclass(frozen=True)
class Curriculum:
    skill_slug: str
    skill_name: str
    version: str
    modules: tuple[Module, ...]

    def topic(self, m: Module) -> str:
        """The study-session topic of a module."""
        return f"{self.skill_name}: {m.title}"

    def topics_of(self, m: Module) -> list[str]:
        """Every topic this module has been studied under, current first, lower-cased for matching."""
        return [f"{self.skill_name}: {t}".lower() for t in (m.title, *m.former_titles)]


SAP_HANA = Curriculum("sap-hana", "SAP HANA", "1", (
    Module("fundamentals", "Fundamentals", (
        "what SAP HANA is and the problems it solves", "in-memory computing", "combining transactional and analytical work in one database",
        "where HANA fits with SAP S/4HANA and SAP BW", "on-premise and cloud deployment", "tools: SAP HANA cockpit and database explorer"),
        ("Fundamentals",)),
    Module("architecture", "Architecture", (
        "index server, name server and other main services", "memory areas and persistence", "savepoints, redo logs and recovery",
        "system database and tenant databases", "system replication and high availability"), ("Architecture",)),
    Module("database", "Database", (
        "schemas, tables, views and other objects", "row store and column store", "dictionary encoding and compression",
        "delta storage and delta merge", "partitioning and indexes", "users, roles and privileges"), ("Database",)),
    Module("sql", "SQL", (
        "HANA SQL data types", "queries, joins, aggregation and subqueries", "data definition and data manipulation statements",
        "window functions", "transactions", "reading an execution plan"), ("SQL",)),
    Module("sqlscript", "SQLScript", (
        "procedures and user-defined functions", "table variables", "declarative set-based logic compared with cursors and loops",
        "code pushdown", "error handling", "debugging and performance"), ("SQLScript",)),
    Module("modelling", "Modelling", (
        "calculation views and their data categories", "projection, join, aggregation, union and rank nodes", "star joins and cardinality",
        "input parameters and variables", "analytic privileges", "model performance",
        "calculation views replace the older attribute and analytic views"), ("Modelling",)),
))

CURRICULA: dict[str, Curriculum] = {c.skill_slug: c for c in (SAP_HANA, *(
    Curriculum(slugify(name), name, "1", tuple(Module(slugify(title), title, tuple(t.strip() for t in topics.split(";")), (title,)) for title, topics in modules))
    for name, modules in ROLE_COURSES.items()))}
