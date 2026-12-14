# Native parser verification

| Package | Pin | Windows Python 3.13 grammar ABI |
| --- | --- | ---: |
| Tree-sitter | 0.25.2 | Accepts 13 through 15 |
| Java grammar | 0.23.5 | 14 |
| C grammar | 0.24.2 | 15 |
| C++ grammar | 0.23.4 | 14 |

The four Windows wheels were hash-verified against their official PyPI SHA-256 values before installation. The Windows ABI probe loaded each grammar and parsed a representative fixture. The distributions include MIT license files. PyPI publishes binary Linux x86-64 wheels compatible with this project’s Python 3.13 and glibc policy. The Linux lock uses the published SHA-256 for each selected wheel. Windows execution and published wheel metadata have been checked. Native Linux installation, execution and connected advisory audits remain required.

- [Tree-sitter wheels](https://pypi.org/project/tree-sitter/0.25.2/#files)
- [Java grammar wheels](https://pypi.org/project/tree-sitter-java/0.23.5/#files)
- [C grammar wheels](https://pypi.org/project/tree-sitter-c/0.24.2/#files)
- [C++ grammar wheels](https://pypi.org/project/tree-sitter-cpp/0.23.4/#files)

On Windows run `python -m scripts.check_native_runtime` from `backend` in the verified environment. The existing Linux Actions job performs a binary-only hashed installation, ABI and syntax checks, schema verification, advisory auditing and backend regression. The Render build also checks the parser ABI. Do not treat a source distribution, Windows wheel, or a published Linux wheel listing as evidence of Linux execution. On subsequent authorized publication, require both CI jobs and separately verify hosted proxy attribution and readiness.
