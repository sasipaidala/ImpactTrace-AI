"""Conservative static linking for the Tree-sitter symbol index."""
import posixpath
from collections import defaultdict


TYPE_KINDS = {"class", "interface", "record", "enum", "struct", "union"}


class NativeLinks:
    def __init__(self, nodes, refs, modules):
        self.nodes = nodes
        self.modules = modules
        self.qualified = defaultdict(list)
        self.local_includes = defaultdict(set)
        self.parents = defaultdict(set)
        self.includes = {}
        self.bases = {}
        for node in nodes.values():
            if node.get("qualified"):
                self.qualified[node["qualified"]].append(node)
        for ref in refs:
            lookup = ref.get("lookup")
            if lookup == "include":
                result = self.include(ref)
                self.includes[id(ref)] = result
                if result[0] and result[1] == "static":
                    self.local_includes[ref["path"]].add(nodes[result[0]]["path"])
            elif lookup in {"java_type", "native_type"}:
                result = self.type_link(ref)
                self.bases[id(ref)] = result
                if result[0]:
                    self.parents[nodes[ref["source"]].get("qualified", "")].add(nodes[result[0]]["qualified"])

    def include(self, ref):
        name, path = ref["target"], ref["path"]
        if ref.get("disabled") or not name or "\\" in name or posixpath.isabs(name):
            return None, "unresolved"
        relative = posixpath.normpath(posixpath.join(posixpath.dirname(path), name))
        if ref.get("quoted") and relative in self.modules:
            return self.modules[relative], "static"
        if ".." in name.split("/"):
            return None, "unresolved"
        candidates = [mod for key, mod in self.modules.items()
                      if key == name or key.endswith("/" + name)]
        return self.unique(candidates, "inferred")

    def java_types(self, name, ref):
        if "." in name:
            candidates = [name]
        else:
            package = ref.get("package")
            scope = ref.get("scope")
            candidates = [f"{scope}.{name}"] if scope else []
            candidates.extend(item for item in ref.get("imports", []) if item.rsplit(".", 1)[-1] == name)
            candidates.append(f"{package}.{name}" if package else name)
        return [node for known in dict.fromkeys(candidates) for node in self.qualified[known]
                if node["language"] == "Java" and node["kind"] in TYPE_KINDS]

    def native_names(self, name, scope):
        # Search nearest scope first. Outer scopes are considered only when the
        # closer one has no visible candidate.
        if name.startswith("::"):
            return [name[2:]]
        scopes = scope.split("::") if scope else []
        return ["::".join([*scopes[:size], name]) for size in range(len(scopes), -1, -1)]

    def visible(self, ref, node):
        path = ref["path"]
        locations = [node["path"], *(item["path"] for item in node.get("locations", []))]
        if path in locations:
            return True
        pending = [path]
        seen = {path}
        while pending and len(seen) <= 300:
            for header in self.local_includes.get(pending.pop(), ()):
                if header in locations:
                    return True
                if header not in seen:
                    pending.append(header)
                    seen.add(header)
        return False

    @staticmethod
    def unique(candidates, certainty="static"):
        if len(candidates) == 1:
            return candidates[0], certainty
        return None, "ambiguous" if candidates else "unresolved"

    def type_link(self, ref):
        if ref.get("disabled"):
            return None, "unresolved"
        if ref["lang"] == "Java":
            options = self.java_types(ref["target"], ref)
        else:
            for name in self.native_names(ref["target"], ref.get("scope", "")):
                options = [node for node in self.qualified[name]
                           if node["language"] == ref["lang"] and node["kind"] in TYPE_KINDS
                           and not node.get("conditional") and self.visible(ref, node)]
                if options:
                    break
        if any(node.get("ambiguous") for node in options):
            return None, "ambiguous"
        return self.unique([node["id"] for node in options])

    def resolve(self, ref):
        lookup, name = ref["lookup"], ref["target"]
        if lookup == "include":
            return self.includes[id(ref)]
        if lookup in {"java_type", "native_type"}:
            return self.bases[id(ref)]
        if ref.get("disabled"):
            return None, "unresolved"
        if lookup == "java_exact":
            options = [node for node in self.qualified[name] if node["kind"] in TYPE_KINDS
                       and not node.get("ambiguous") and node["language"] == "Java"]
            return self.unique([node["id"] for node in options])
        if lookup == "java_call":
            owner = ref["scope"]
            receiver = ref.get("receiver")
            if receiver:
                types = self.java_types(receiver, ref)
                if len(types) != 1:
                    return None, "ambiguous" if types else "unresolved"
                owner = types[0]["qualified"]
            owners = {owner}
            pending = [owner]
            while pending and len(owners) < 50:
                for base in self.parents.get(pending.pop(), ()):
                    if base not in owners:
                        owners.add(base)
                        pending.append(base)
            options = [node for parent in sorted(owners) for node in
                       self.qualified[".".join(filter(None, (parent, name)))]
                       if node.get("callable") and (not receiver or node.get("static"))]
            return self.call(options, ref, certainty="inferred" if not receiver else "static")
        if lookup == "native_call":
            for key in self.native_names(name, ref.get("scope", "")):
                options = [node for node in self.qualified[key] if node["language"] == ref["lang"]
                           and not node.get("conditional") and self.visible(ref, node)]
                if options:
                    macros = [node["id"] for node in options if node["kind"] == "macro"]
                    if macros:
                        return self.unique(macros, "inferred")
                    return self.call([node for node in options if node.get("callable") and not node.get("template")], ref)
        return None, "unresolved"

    def call(self, options, ref, certainty="static"):
        args = ref.get("args", [])
        possible = [node for node in options if len(node["parameters"]) == len(args)
                    and "..." not in " ".join(node["parameters"])]
        if any(node.get("ambiguous") for node in possible):
            return None, "ambiguous"
        exact = [node for node in possible if None not in args and [p.removeprefix("java.lang.") for p in node["parameters"]] == args]
        if exact:
            return self.unique([node["id"] for node in exact], certainty)
        if len(options) == len(possible) == 1:
            return possible[0]["id"], "inferred"
        return None, "ambiguous" if possible else "unresolved"
