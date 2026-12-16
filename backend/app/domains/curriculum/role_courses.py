"""Default courses for the other career-role skills. A module's title is also the question-bank concept area that measures it."""

# skill name: ((module title, topics separated by ";"), ...)
ROLE_COURSES = {
    "Spring Boot": (
        ("Core container", "inversion of control; dependency injection styles; beans, scopes and lifecycle; component scanning and configuration classes"),
        ("Web layer", "REST controllers; request mapping and parameters; validation; exception handling"),
        ("Spring Boot features", "starters; auto-configuration; properties and profiles; Actuator"),
        ("Data and transactions", "Spring Data JPA repositories; entity mapping; transactions; common performance problems")),
    "HTML and CSS": (
        ("HTML structure", "document structure; semantic elements; forms; accessibility basics"),
        ("CSS selectors and cascade", "selectors; specificity; cascade order; inheritance and custom properties"),
        ("Layout", "box model; flexbox; grid; positioning"),
        ("Responsive and accessible design", "media queries; relative units; responsive images; contrast and keyboard use; stacking context")),
    "Angular": (
        ("Components and templates", "components; data binding; inputs and outputs; control flow in templates"),
        ("Services and dependency injection", "services; injector levels; providers"),
        ("Routing and data", "routes; lazy loading; route guards; HttpClient and observables"),
        ("Change detection and lifecycle", "lifecycle hooks; change detection; signals; releasing subscriptions")),
    "C#": (
        ("Type system", "value and reference types; nullability; type inference; records"),
        ("Object orientation", "classes; inheritance and overriding; interfaces; access modifiers"),
        ("Collections and LINQ", "collections; generics; LINQ queries; deferred execution"),
        ("Async and resources", "async and await; tasks; exceptions; disposing resources")),
    "ASP.NET Core": (
        ("Request pipeline", "hosting; middleware; ordering; error handling"),
        ("Dependency injection", "service registration; lifetimes; common lifetime mistakes"),
        ("APIs and routing", "controllers and minimal APIs; routing; model binding and validation; status codes"),
        ("Configuration and security", "configuration sources; secrets; authentication; authorization; CORS")),
    "Entity Framework": (
        ("Modelling", "DbContext and DbSet; keys and relationships; configuration"),
        ("Querying", "LINQ to SQL translation; loading related data; N+1 queries"),
        ("Saving and change tracking", "change tracking; SaveChanges; transactions; concurrency"),
        ("Migrations and performance", "migrations; projections; indexes; client-side evaluation")),
    "Software Testing Fundamentals": (
        ("Fundamentals", "why test; errors, defects and failures; testing principles"),
        ("Test levels and types", "unit, integration, system and acceptance testing; regression and smoke testing; functional and non-functional testing"),
        ("Test design", "equivalence partitioning; boundary values; decision tables; state transitions; exploratory testing"),
        ("Test process", "planning; test cases; defect reporting; severity and priority; coverage")),
    "Selenium": (
        ("WebDriver basics", "WebDriver architecture; browser sessions; navigation; element actions"),
        ("Locators", "id, name and CSS locators; XPath; finding one or many elements"),
        ("Waits and synchronisation", "implicit and explicit waits; expected conditions; stale elements; flakiness"),
        ("Frameworks and interactions", "page object model; frames, windows and alerts; parallel execution")),
    "API Testing": (
        ("HTTP basics", "methods; status codes; headers; authentication"),
        ("Assertions", "status, body and header checks; schema validation; verifying side effects"),
        ("Test design", "positive and negative tests; boundaries; idempotency; authorisation checks"),
        ("Automation and tooling", "Postman and REST Assured; environments; test data; mocks and contract tests; running in CI")),
    "Test Automation Frameworks": (
        ("TestNG and JUnit", "annotations; assertions; setup and teardown; grouping and parameters"),
        ("Framework design", "data-driven, keyword-driven and hybrid designs; layering; reporting"),
        ("BDD", "Gherkin; Cucumber step definitions; maintainable scenarios"),
        ("Execution and reliability", "running in CI; parallel runs; flaky tests; retries")),
    "SAP Fundamentals": (
        ("ERP and modules", "what ERP is; finance, controlling, materials, sales, production and HR modules; integration between them"),
        ("Architecture and landscape", "three-tier architecture; system landscape; S/4HANA"),
        ("Data and navigation", "SAP GUI and Fiori navigation; transaction codes; clients; master and transaction data"),
        ("Configuration and change", "organisational units; customising; transports; custom development")),
    "SAP Basis Administration": (
        ("System administration", "role of Basis; instances and services; starting and stopping; profiles"),
        ("Monitoring", "work processes; system log; short dumps; performance monitoring"),
        ("Transports and clients", "Transport Management System; import order; client administration"),
        ("Users, jobs and locks", "user maintenance and roles; background jobs; lock entries; spool")),
    "SAP ABAP": (
        ("Language basics", "data types and declarations; control statements; output; system fields"),
        ("Internal tables", "table types; reading and looping; field symbols; performance"),
        ("Database access", "data dictionary; ABAP SQL; joins; avoiding repeated database reads"),
        ("Modularisation and enhancements", "function modules; ABAP Objects; enhancements and BAdIs; debugging")),
    "SAP Fiori and UI5": (
        ("UI5 basics", "SAPUI5; model-view-controller; XML views; controllers"),
        ("Data binding and models", "JSON and OData models; property and aggregation binding; binding modes; formatters"),
        ("Services and backend", "OData services; SAP Gateway; application descriptor"),
        ("Fiori design and launchpad", "Fiori design principles; launchpad, catalogues and roles; Fiori elements")),
    "Routing and Switching": (
        ("Switching", "MAC address learning; forwarding and flooding; spanning tree; link aggregation"),
        ("VLANs", "VLAN purpose; access and trunk ports; 802.1Q tagging; inter-VLAN routing"),
        ("Routing", "routing tables; longest prefix match; static and default routes"),
        ("Routing protocols", "OSPF; BGP; distance-vector and link-state; administrative distance")),
    "LAN Administration": (
        ("Addressing", "IPv4 addressing; subnetting; DHCP; IPv6 basics"),
        ("LAN hardware and cabling", "switches and access points; cabling standards; Power over Ethernet"),
        ("Services and wireless", "DNS; wireless channels; wireless security"),
        ("Troubleshooting", "a layered method; ping, traceroute and packet capture; common faults")),
}
