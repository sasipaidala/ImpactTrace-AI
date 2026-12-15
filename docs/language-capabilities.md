# Repository analysis capabilities

| Inputs | Parser | Evidence | Limits |
| --- | --- | --- | --- |
| Python | Python AST | Modules, qualified symbols, imports, selected calls, models and routes | Dynamic dispatch, plugins and framework inference require review |
| JavaScript, .js, .cjs, .mjs | TypeScript 5.9.3 in JavaScript mode | Named symbols, imports, selected exports, CommonJS calls and Express handlers | Dynamic imports and indirect bindings can be unresolved |
| TypeScript, .ts, .cts, .mts | TypeScript 5.9.3 syntax parser | JavaScript subset plus interfaces, type definitions and selected literal tsconfig aliases | No type checking or dataflow analysis |
| JSX, TSX | TypeScript 5.9.3 JSX and TSX modes | Script symbols, selected component calls and imported bindings | Component classification is inferred from syntax |
| Java | Tree-sitter Java | Packages, classes, interfaces, records, enums, methods and overloads, explicit imports and inheritance, selected calls and literal Spring mapping annotations | No compiler type solver, wildcard import resolution, dynamic dispatch, Spring configuration evaluation or runtime verification |
| C, .c and eligible .h | Tree-sitter C | Functions, compatible declarations and definitions, local includes, structures, unions, enums, typedefs, globals and simple macro-call evidence | No macro expansion, system include lookup, preprocessing, linker or compiler symbol model |
| C++, .cc, .cpp, .cxx, .hpp, .hh, .hxx and eligible .h | Tree-sitter C++ | Namespaces, type definitions, inheritance, constructors, destructors, signatures, selected calls and local includes | No template instantiation, general overload resolution, arbitrary receiver dispatch, native build configuration or compiler semantics |
| C#, Go, Rust, PHP, SQL, HTML, CSS, Ruby, Vue | Extension inventory only | Coverage reports skipped files | No analysis |
| Manifests | Bounded JSON, XML and literal declaration readers | Direct npm and Python declarations, root npm lock versions, Maven and Gradle declarations, CMake packages, Conan text and vcpkg manifests | No build execution, dependency installation, effective POM or Gradle resolution, transitive resolution or build-specific versions |

The analysis workers receive bounded data through stdin and do not execute, compile or install submitted files. The native worker has a subprocess timeout and a Linux address-space limit. Header dialect uses neighboring source, repository context and syntax. Ambiguous headers are reported and conservatively parsed. Exact relative include links are static. Repository-wide header name matches and selected calls can be inferred. Parse recovery and unsupported dynamic references are reported separately.

A unique method and literal root-relative path can link supported TypeScript or JavaScript `fetch` and imported Axios calls to a recognized FastAPI or Spring route. A static match describes a possible contract. Deployment routing requires independent verification.

Project-local edges drive Architecture Intelligence and What-if analysis. Source locations include additional declaration locations where matched. Monaco uses Java or C/C++ syntax highlighting for native source. It does not run a language server or compiler. Reports and Repository Health retain available language coverage and source evidence.

Graph results and their analyzed revision are immutable. Old snapshots retain the findings from their original scan. GitHub import can reuse an existing snapshot for the same ref and SHA. Use a fresh repository connection, a different ref, or a new source revision when you need newly added analyzers to run.


The release report tracks synthetic pure and mixed language coverage, Windows parser ABI results and the separate Linux verification gate. [Release-readiness report](release-readiness.md)
