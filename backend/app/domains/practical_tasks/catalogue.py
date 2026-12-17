"""One hand-written practical task per seeded skill. No model call: every learner gets the same task, and it costs nothing.

``(skill name, hours, title, brief, requirements)``. Saved progress refers to requirements by position, so add new ones at the end.
A skill added by staff, or a free typed-in topic, has no task."""
from __future__ import annotations

from typing import NamedTuple

from app.domains.practical_tasks.projects import RICH, Deliverable, Milestone
from app.domains.skill_registry.normalize import slugify


class Task(NamedTuple):
    slug: str
    skill_name: str
    hours: int
    title: str
    brief: str
    requirements: tuple[str, ...]
    # written for fully developed projects only (see projects.py); empty for the others
    scenario: str = ""
    outcome: str = ""
    difficulty: str = ""
    technologies: tuple[str, ...] = ()
    milestones: tuple[Milestone, ...] = ()
    deliverables: tuple[Deliverable, ...] = ()


def _t(name: str, hours: int, title: str, brief: str, *requirements: str) -> Task:
    return Task(slugify(name), name, hours, title, brief, requirements)


_ALL = (
    _t("Python", 3, "Command-line expense tracker", "Build a small program that records and reports spending.",
       "Add, list and delete expenses from the command line", "Save the data to a file so it survives a restart", "Show totals by category and by month", "Reject invalid input with a clear message"),
    _t("Async Programming", 3, "Concurrent status checker", "Check many URLs at once instead of one after another.",
       "Fetch at least 20 URLs concurrently with async/await", "Limit how many requests run at the same time", "Handle timeouts and failures without stopping the run", "Compare the running time with a sequential version"),
    _t("API Development", 3, "To-do list API", "Design and build a small HTTP API.",
       "Create, read, update and delete endpoints", "Return correct status codes for success and failure", "Validate request bodies", "Write at least five tests or example requests"),
    _t("FastAPI", 3, "Book library service", "Serve a small catalogue with FastAPI.",
       "Define request and response models with Pydantic", "Add pagination and filtering to the list endpoint", "Protect write endpoints with a dependency", "Test the endpoints with the test client"),
    _t("SQL", 2, "Small sales report", "Answer business questions with SQL.",
       "Create customers and orders tables with sample data", "Write a join showing total spend per customer", "Use GROUP BY and HAVING to find top customers", "Add an index and explain why it helps"),
    _t("PostgreSQL", 3, "Tune a slow query", "Make a query measurably faster.",
       "Load at least 100,000 rows of sample data", "Capture the plan with EXPLAIN ANALYZE", "Add an index or rewrite the query and compare the plans", "Use a transaction with a constraint that rejects bad data"),
    _t("Redis", 2, "Cache and rate limiter", "Put Redis in front of a slow operation.",
       "Cache a slow result with an expiry time", "Invalidate the cache when the data changes", "Limit requests per user with a counter", "Show what happens when Redis is unavailable"),
    _t("Docker", 2, "Containerise an application", "Package an app so it runs the same everywhere.",
       "Write a Dockerfile with a small base image", "Use a multi-stage build or explain why not", "Run the app and a database with Docker Compose", "Keep secrets out of the image"),
    _t("Kubernetes", 4, "Deploy a service to a local cluster", "Run your container on kind or minikube.",
       "Write a Deployment and a Service", "Add liveness and readiness probes", "Set resource requests and limits", "Do a rolling update and a rollback"),
    _t("Cloud Computing", 4, "Deploy a web app", "Put a small app online using a free tier.",
       "Deploy it to a public address", "Keep configuration and secrets outside the code", "View its logs", "Write down what it would cost and how to remove it"),
    _t("Distributed Systems", 4, "Retry-safe order processor", "Make processing correct when things fail.",
       "Split sending and processing into two processes", "Retry failures with backoff", "Make processing idempotent so a repeat has no effect", "Kill a process mid-run and show nothing is lost or doubled"),
    _t("System Design", 3, "Design a URL shortener", "Write a short design document.",
       "State the requirements and estimate the traffic", "Draw the components and data flow", "Choose a data model and explain the choice", "Describe two failure cases and how you handle them"),
    _t("Machine Learning", 4, "Predict a value from a public dataset", "Train and evaluate a simple model.",
       "Split the data into training and test sets", "Compare your model with a simple baseline", "Report a suitable metric", "Explain one way the model could mislead"),
    _t("Deep Learning", 5, "Image classifier", "Train a small neural network.",
       "Train a network on a public image dataset", "Plot training and validation loss", "Reduce overfitting and show the effect", "Inspect examples the model gets wrong"),
    _t("LLM Fundamentals", 2, "Compare model behaviour", "Find out how settings change the answers.",
       "Run the same prompts at two temperatures", "Count tokens and estimate the cost", "Find an example of a confident wrong answer", "Write down when you would not use an LLM"),
    _t("Prompt Engineering", 2, "Build a reliable extraction prompt", "Turn free text into structured data.",
       "Collect at least 10 test inputs, including awkward ones", "Ask for a fixed JSON shape", "Improve the prompt and record the pass rate before and after", "Treat the input as data, not instructions"),
    _t("Tool Calling", 3, "Assistant with two tools", "Let a model call your functions.",
       "Define two tools with clear argument schemas", "Validate arguments before running a tool", "Handle a tool error and tell the model", "Limit how many calls one request can make"),
    _t("RAG", 4, "Ask questions about your documents", "Answer from your own files with sources.",
       "Split documents into chunks and embed them", "Retrieve the most relevant chunks for a question", "Show which source each answer came from", "Say you do not know when nothing relevant is found"),
    _t("MCP", 3, "Write a small MCP server", "Expose a tool an assistant can use.",
       "Expose at least one tool with a typed schema", "Connect it to an MCP client and call it", "Return a useful error for bad input", "Give the server only the access it needs"),
    _t("LangGraph", 3, "Review-and-revise workflow", "Build a graph with a loop.",
       "Model state and at least three nodes", "Add a conditional edge that sends work back for revision", "Stop after a maximum number of revisions", "Log the path each run takes"),
    _t("Agentic AI", 4, "Research helper agent", "An agent that plans and uses tools to finish a task.",
       "Give it a goal and at least two tools", "Set a step and cost limit", "Ask for approval before any action with side effects", "Test three tasks and record where it fails"),
    _t("Multi-Agent Systems", 5, "Writer and reviewer agents", "Two agents cooperating on one result.",
       "Give each agent a distinct role", "Define exactly what they pass to each other", "Stop loops and runaway cost", "Compare the result with a single agent"),
    _t("JavaScript", 3, "Interactive task board", "Build a page without a framework.",
       "Add, move and delete tasks", "Save them in the browser", "Load sample data with fetch and handle errors", "Make it usable with the keyboard"),
    _t("Java", 3, "Library management program", "Model a small domain in Java.",
       "Model books, members and loans as classes", "Use collections to search and sort", "Handle errors with exceptions", "Write unit tests for the loan rules"),
    _t("Data Structures and Algorithms", 3, "Autocomplete engine", "Suggest words as a user types.",
       "Implement a trie or an equivalent structure", "Return the top five matches by frequency", "State the time and space complexity", "Compare it with a simple list scan"),
    _t("Object-Oriented Programming", 3, "Parking lot model", "Design classes that are easy to extend.",
       "Model vehicles, spots and tickets", "Add a new vehicle type without changing existing classes", "Keep data private behind methods", "Write tests for the pricing rules"),
    _t("REST API Design", 2, "Design a blog API", "Write the contract before the code.",
       "Define resources and URLs for posts and comments", "Choose methods and status codes", "Design pagination and a consistent error format", "Write it as an OpenAPI document"),
    _t("Django", 4, "Simple blog", "Build a blog with Django.",
       "Define models and migrations", "Use the admin to manage posts", "Let only signed-in users comment", "Write tests for the views"),
    _t("Microservices", 5, "Split one app into two services", "Separate orders from inventory.",
       "Give each service its own data", "Define how they communicate", "Keep working sensibly when one is down", "Trace one request across both"),
    _t("Generative AI", 3, "Content assistant", "Generate useful text with checks.",
       "Generate content for one clear use case", "Validate the output before showing it", "Add a limit on length and cost", "Note the risks and how a person reviews the result"),
    _t("Kafka", 4, "Event pipeline", "Publish and consume events.",
       "Create a topic with several partitions", "Write a producer and a consumer group", "Choose a message key and explain ordering", "Restart a consumer and show it resumes correctly"),
    _t("Message Queues", 2, "Background job queue", "Move slow work off the request.",
       "Publish jobs and process them with a worker", "Retry failed jobs", "Send repeatedly failing jobs to a dead-letter queue", "Show two workers sharing the load"),
    _t("CI/CD", 2, "Automated pipeline", "Test and build on every push.",
       "Run tests on every pull request", "Fail the pipeline when a test fails", "Build an artifact or image", "Keep credentials in the pipeline's secret store"),
    _t("Network Security", 3, "Secure a small server", "Reduce what an attacker can reach. Use only machines you own.",
       "List open ports before and after", "Allow only what is needed with a firewall", "Serve traffic over TLS", "Find repeated failed logins in the logs"),
    _t("Application Security", 3, "Fix a vulnerable app", "Work only on a practice app you run yourself.",
       "Fix an SQL injection with parameterised queries", "Fix a cross-site scripting issue", "Store passwords with a suitable hash", "Write a test that proves each fix"),
    _t("Git", 1, "Branch, merge and recover", "Practise everyday Git on a small repository.",
       "Work on a feature branch and merge it", "Create and resolve a merge conflict", "Undo a commit without losing work", "Write clear commit messages"),
    _t("Linux", 2, "Log report script", "Automate a chore with the shell.",
       "Write a script that summarises a log file", "Use pipes with grep, sort and uniq", "Set file permissions correctly", "Schedule it to run automatically"),
    _t("Networking Fundamentals", 2, "Trace a web request", "Follow what happens when you open a page.",
       "Look up the DNS records", "Show the route with traceroute", "Inspect the HTTP request and response headers", "Explain the TCP and TLS handshakes in your own words"),
    _t("Spring Boot", 4, "Product REST service", "Build a small service with Spring Boot.",
       "Create, read, update and delete endpoints", "Save data with Spring Data", "Validate input and return clear errors", "Test the endpoints"),
    _t("HTML and CSS", 2, "Responsive profile page", "Build a page that works on a phone and a desktop.",
       "Use semantic HTML", "Lay it out with flexbox or grid", "Adapt it to a narrow screen", "Give images alt text and check colour contrast"),
    _t("Angular", 4, "Product catalogue app", "Build a small Angular front end.",
       "Split the page into components", "Load data through a service", "Add routing with a detail page", "Validate a form and show errors"),
    _t("C#", 3, "Inventory console program", "Model stock in C#.",
       "Model items and stock movements as classes", "Use LINQ to search and summarise", "Handle invalid input with exceptions", "Write unit tests for the stock rules"),
    _t("ASP.NET Core", 4, "Booking Web API", "Build an API with ASP.NET Core.",
       "Create endpoints for bookings", "Use dependency injection for a service", "Validate requests and return correct status codes", "Require authentication for changes"),
    _t("Entity Framework", 2, "Order database with EF Core", "Map classes to tables.",
       "Define entities with a one-to-many relationship", "Create and apply a migration", "Query related data without repeated queries", "Show the SQL that one query produces"),
    _t("Software Testing Fundamentals", 2, "Test plan for a login page", "Plan and record testing for one feature.",
       "Write test cases for normal and invalid input", "Use boundary values and equivalence classes", "Report a defect with steps to reproduce it", "Say what you would not test and why"),
    _t("Selenium", 3, "Automate a user journey", "Drive a practice website in a browser.",
       "Automate sign-in and one main action", "Use explicit waits instead of fixed pauses", "Keep page locators in page objects", "Save a screenshot when a test fails"),
    _t("API Testing", 2, "Test a public practice API", "Check an API without a user interface.",
       "Cover create, read, update and delete", "Check status codes and response fields", "Test invalid and unauthorised requests", "Run all the tests with one command"),
    _t("Test Automation Frameworks", 4, "Small test framework", "Organise tests so a team could add to them.",
       "Separate test data, page objects and tests", "Run the same test with several data sets", "Produce a readable report", "Run the suite in a pipeline"),
    _t("SAP Fundamentals", 2, "Map a business process", "Describe how one process runs in SAP ERP.",
       "Choose a process such as purchase to pay", "List its steps and the module for each", "Explain master data and transaction data with examples", "Draw the flow"),
    _t("SAP HANA", 3, "Sales analysis model", "Query data in SAP HANA or HANA express.",
       "Create column tables with sample data", "Write an aggregate query with a join", "Build a calculation view or SQL view", "Explain why column storage helps here"),
    _t("SAP Basis Administration", 3, "System health runbook", "Write the daily checks an administrator performs. Use only a practice system.",
       "List daily checks with their transaction codes", "Describe user and role creation", "Describe the transport process from development to production", "Write a backup and recovery procedure"),
    _t("SAP ABAP", 3, "Sales order report", "Write an ABAP report on a practice system.",
       "Accept selection screen input", "Read data with Open SQL without selecting inside a loop", "Display the result in an ALV grid", "Handle the case with no data"),
    _t("SAP Fiori and UI5", 4, "Master-detail UI5 app", "Build a small SAPUI5 app.",
       "Show a list bound to a model", "Open a detail view through routing", "Add search or filtering", "Check it on a phone-sized screen"),
    _t("Routing and Switching", 3, "Lab network with VLANs", "Build it in a simulator or on your own equipment.",
       "Create two VLANs on a switch", "Route between them", "Add a static or dynamic route to a second router", "Verify with ping and show the routing table"),
    _t("LAN Administration", 3, "Small office network plan", "Plan and document an office LAN.",
       "Draw the topology", "Design the IP addressing and DHCP ranges", "Plan who can reach what", "Write a fault-finding checklist"),
)

TASKS: dict[str, Task] = {t.slug: (t._replace(**RICH[t.slug], requirements=tuple(m.title for m in RICH[t.slug]["milestones"])) if t.slug in RICH else t)
                          for t in _ALL}      # by skill slug: skill ids differ between databases
