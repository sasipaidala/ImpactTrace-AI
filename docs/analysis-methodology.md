# Analysis methodology

## Repository graph

Python source is parsed with `ast.parse`. Symbols use qualified names so similar identifiers in different scopes remain distinct. Local imports, aliases, relative imports, nested calls, classes and route decorators contribute evidence-linked edges.

The analyzer tracks unresolved targets and parser issues. Database usage, framework routes and similar framework patterns may be inferred from recognizable syntax. The graph tracks module fan-in, fan-out, dependency depth and cycles. Dynamic dispatch, plugin loading and runtime routing can escape static analysis.

## Change impact

```mermaid
flowchart LR
    D["Changed lines or symbol"] --> M["Map to source symbols"]
    M --> T["Walk reverse dependencies"]
    T --> S["Score evidence"]
    T --> P["Show affected paths"]
```

Analysis compares proposed and original AST graphs, or uses the provided diff or symbol on the selected base revision. Breadth-first traversal uses a visited map and retains one shortest path per impacted component. PR changes use the GitHub merge base and PR head. Commit comparisons use pinned base and head commits. The analyzer can flag a possible rename when the old and new symbols have unique matching bodies and interfaces.

| Factor | Contribution |
| --- | --- |
| Affected components | 3 points each, up to 30 |
| Propagation depth | 4 per hop, up to 16 |
| Changed-symbol connectivity | 2 per reverse link, up to 12 |
| Affected API surface | 12 when present |
| Database model | 10 when present |
| Authentication surface | 10 when detected by identifier |
| Changed interface | 10 when identified |
| Supplied coverage below 60% | Up to 5 when coverage is provided to the engine |

The score is capped at 100. Scores below 30 are Low. Scores from 30 to 64 are Moderate. Scores of 65 or higher are High. The score estimates review scope and is uncalibrated as a failure probability.

## Incident correlation

```mermaid
flowchart TD
    U["Uploaded logs"] --> N["Normalize and redact"]
    N --> G["Group recurring errors"]
    G --> E["Match source frames"]
    E --> C["Compare path overlap"]
    G --> T["Correlate deployment times"]
    C --> O["Rank candidates and show evidence"]
    T --> O
```

Event fingerprints use normalized message text, exception type, service, route and stable traceback locations. The parser labels timestamps without an offset as assumed UTC. A matching traceback location ranks above an exact HTTP route match. A deployment event within 48 hours is temporal context. A commit is linked where touched files overlap source evidence. Reproduction and runtime validation remain the engineer's responsibility.


Unified diff analysis uses edited blocks inside each hunk. Context and lines that resemble file headers inside a hunk are excluded from change roots. A manual diff maps removed and replaced lines to the base snapshot. Pure insertions contribute file-level evidence unless a proposed graph is available. Simulation and comparison map each side to its own graph.
