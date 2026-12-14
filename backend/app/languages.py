"""Only file names are inspected for unsupported languages. Never load a project plugin."""

from pathlib import PurePosixPath

SUFFIXES = {
    ".py": "Python", ".js": "JavaScript", ".mjs": "JavaScript", ".cjs": "JavaScript",
    ".jsx": "JSX", ".ts": "TypeScript", ".mts": "TypeScript", ".cts": "TypeScript", ".tsx": "TSX",
    ".java": "Java", ".c": "C", ".h": "C/C++ header", ".cpp": "C++", ".cc": "C++", ".cxx": "C++",
    ".hpp": "C++", ".hh": "C++", ".hxx": "C++",
}
OTHER = {
    ".cs": "C#", ".go": "Go", ".rs": "Rust", ".php": "PHP", ".sql": "SQL",
    ".html": "HTML", ".css": "CSS", ".rb": "Ruby", ".vue": "Vue",
}


def language(path):
    return SUFFIXES.get(PurePosixPath(path).suffix.lower())


class Archive(dict):
    """Keep aggregate exclusions separate from source contents and source paths."""

    def __init__(self):
        super().__init__()
        self.inventory = {"excluded": 0, "unsupported": {}}
