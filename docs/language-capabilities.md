# Repository analysis capabilities

| Inputs | Parser | Evidence | Limits |
| --- | --- | --- | --- |
| Python | Python AST | Modules, qualified symbols, imports, selected calls, models and routes | Dynamic dispatch, plugins and framework inference require review |
| JavaScript, .js, .cjs, .mjs | TypeScript 5.9.3 in JavaScript mode | Named symbols, imports, selected exports, CommonJS calls and Express handlers | Dynamic imports and indirect bindings can be unresolved |
| TypeScript, .ts, .cts, .mts | TypeScript 5.9.3 syntax parser | JavaScript subset plus interfaces, type definitions and selected literal tsconfig aliases | No type checking or dataflow analysis |
| JSX, TSX | TypeScript 5.9.3 JSX and TSX modes | Script symbols, selected component calls and imported bindings | A component label is a syntactic inference |
| Java, C, C++, C#, Go, Rust, PHP, SQL, HTML, CSS, Ruby, Vue | Extension inventory only | Coverage reports skipped files | No semantic claims or graph edges |
| Root npm and Python manifests | Bounded JSON and simple requirements parsing | Direct declared dependencies, npm lock versions and Python exact pins | Markers, extras resolution, workspaces, transitives, alternate locks and other ecosystems are outside this inventory |

The Node worker runs with a restricted environment and parses bounded input from stdin. It does not load repository packages, execute source, emit output or read uploaded configuration as executable code. Tree-sitter bindings and grammars could not be installed in this environment. The TypeScript worker remains the production parser for the script languages above.

A unique method and literal root-relative path can link supported TypeScript or JavaScript `fetch` and imported Axios calls to a recognized Python FastAPI route. The graph records both source locations. Dynamic URLs, alternate hosts and ambiguous matches have no confirmed edge. A static match describes a possible contract. Deployed routing requires independent verification.

Graph results are immutable. GitHub snapshots keep their original revision. ZIP fingerprints include validated manifest inventory when present. Old GitHub snapshots that predate manifest inventory report it as unavailable. A scan of a new revision can record it. The current immutable cache does not rebuild an existing snapshot of the same ref and SHA.
