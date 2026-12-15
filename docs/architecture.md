# System architecture

The repository revision is the boundary for architecture, logs and reports. The workspace exposes the same revision in the dashboard, graph, code explorer and simulator.

```mermaid
flowchart LR
    A["React workspace"] --> B["Python API"]
    B --> C["Analysis engines"]
    B --> D["PostgreSQL"]
    B --> E["Optional Gemini"]
    C --> D
    F["GitHub"] --> B
```

- `frontend/src` contains the screens, navigation, scoped API client, graph layout and shared UI components.
- `backend/app/api` handles HTTP validation and authorization. `services.py` persists snapshots and orchestrates the bounded scan queue.
- `backend/app/engines` contains deterministic AST, change and incident algorithms. `integrations` limits external GitHub requests. `api/intelligence.py` retrieves evidence and handles optional Gemini explanations.
- `backend/app/database.py` defines the SQLAlchemy models. `backend/alembic` contains the production migration.
- `backend/app/demo` holds an original synthetic fixture. A new demo session scans the fixture and stores derived findings.

## Repository analysis

```mermaid
flowchart TD
    I["GitHub or ZIP"] --> V["Validate and filter source"]
    V --> R{"Revision cached?"}
    R -->|Yes| S["Reuse snapshot"]
    R -->|No| J["Queue scan"]
    J --> P["Parse AST and resolve relationships"]
    P --> W["Persist source and graph evidence"]
    W --> S
```

A SHA-256 digest identifies ZIP snapshots. GitHub snapshots use Git commit identifiers. Jobs hold bounded input only until analysis succeeds. Interrupted jobs remain visible and can be retried. The deployment uses a single analysis worker and one API service instance.

## Repository intelligence

Repository Health reads immutable source evidence and snapshot findings. Manifest inventory is extracted during import and stored in existing snapshot JSON. On-demand GitHub, registry and OSV results enter a separate owner-and-snapshot cache and retain their retrieval times. The Gemini engine receives an allowlist of anonymous typed evidence. Its structured observations remain separate from deterministic relationships and risk scores. Combined PDF reports capture the intelligence available when generated.


## Revision and recovery boundaries

A workspace link pinned to an unavailable revision shows an explicit unavailable state across source, analysis and reports. Choose an accessible revision to resume. The command bar leaves the active revision empty while a pinned snapshot is unavailable.

Recovery shares the authentication layout, Optical Glass input and delivery budget with email registration. Completion follows the committed password update and session revocation. [Recovery flow](authentication.md)


## Workflow projection

The scan job stores static workflow candidates and graph metrics with the snapshot. A separate interpretation row holds structured Gemini results. The Workbench reads both through the owner-scoped workflow API. [Workflow capability matrix](workflow-architect.md)
