"""Verify binary parser wheels, grammar ABI and syntax on the current runtime."""
import json
import sys
from importlib.metadata import distribution

import tree_sitter
import tree_sitter_c
import tree_sitter_cpp
import tree_sitter_java

PINNED = {
    "tree-sitter": "0.25.2", "tree-sitter-java": "0.23.5",
    "tree-sitter-c": "0.24.2", "tree-sitter-cpp": "0.23.4",
}


def main():
    if sys.version_info[:2] != (3, 13):
        raise SystemExit("The production lock targets Python 3.13.")
    for package, expected in PINNED.items():
        metadata = distribution(package)
        if metadata.version != expected:
            raise SystemExit(f"{package} must match the production pin.")
        licenses = [str(path) for path in metadata.files or () if "LICENSE" in path.name.upper()]
        if not licenses:
            raise SystemExit(f"No wheel license file found for {package}.")
        print(f"{package} {metadata.version}: {', '.join(licenses)}")
    for grammar, source in (
        (tree_sitter_java, b"record Entry(int id) {}"),
        (tree_sitter_c, b"int value(void) { return 1; }"),
        (tree_sitter_cpp, b"namespace fixture { struct Entry {}; }"),
    ):
        language = tree_sitter.Language(grammar.language())
        if not tree_sitter.MIN_COMPATIBLE_LANGUAGE_VERSION <= language.abi_version <= tree_sitter.LANGUAGE_VERSION:
            raise SystemExit(f"ABI mismatch for {grammar.__name__}.")
        tree = tree_sitter.Parser(language).parse(source)
        if tree.root_node.has_error or not tree.root_node.named_child_count:
            raise SystemExit(f"Grammar fixture failed for {grammar.__name__}.")
        print(json.dumps({"grammar": grammar.__name__, "abi": language.abi_version, "syntax": "verified"}))


if __name__ == "__main__":
    main()
