"""Tree-sitter extraction. Run in a dedicated process with repository data on stdin."""
import hashlib
import json
import posixpath
import re
import sys
from collections import defaultdict

SOURCES = {"Java", "C", "C++", "C/C++ header"}
MAX_FILE = 256 * 1024
MAX_VISITS = 350_000
MAX_RESULT = 7000
MAX_NAME = 350
JAVA_TYPES = {"class_declaration": "class", "interface_declaration": "interface",
              "record_declaration": "record", "enum_declaration": "enum",
              "annotation_type_declaration": "interface"}
NATIVE_TYPES = {"class_specifier": "class", "struct_specifier": "struct",
                "union_specifier": "union", "enum_specifier": "enum",
                "namespace_definition": "namespace"}
DECLARATORS = {"identifier", "field_identifier", "type_identifier", "qualified_identifier",
               "destructor_name", "operator_name", "abstract_pointer_declarator", "abstract_reference_declarator"}
ANNOTATION_METHODS = {"GetMapping": "GET", "PostMapping": "POST", "PutMapping": "PUT",
                      "PatchMapping": "PATCH", "DeleteMapping": "DELETE"}
SIGNALS = {"try_with_resources_statement": "structured_resource_management",
           "catch_clause": "exception_handler", "throw_statement": "explicit_throw",
           "synchronized_statement": "synchronization", "pointer_declarator": "pointer_declaration",
           "pointer_expression": "pointer_operation", "new_expression": "explicit_allocation",
           "delete_expression": "explicit_release", "subscript_expression": "indexed_access",
           "template_declaration": "template_declaration"}
ALLOCATION_CALLS = {"malloc": "explicit_allocation", "calloc": "explicit_allocation",
                    "realloc": "explicit_allocation", "free": "explicit_release",
                    "pthread_create": "concurrency_api", "pthread_mutex_lock": "concurrency_api"}
ROUTE = re.compile(r"/[A-Za-z0-9_./{}~-]{0,200}")


def field(node, name):
    return node.child_by_field_name(name) if node is not None else None


def text(node):
    if node is None or node.end_byte - node.start_byte > MAX_NAME:
        return ""
    return node.text.decode("utf-8", errors="replace")


def compact(node):
    return " ".join(text(node).split())


def select(node, *kinds):
    if node is None:
        return None
    return next((child for child in node.named_children if child.type in kinds), None)


def walk(root):
    stack = [root]
    while stack:
        node = stack.pop()
        yield node
        stack.extend(reversed(node.named_children))


def signature(parameters, java=False):
    parts = []
    for param in parameters.named_children if parameters else []:
        if param.type in {"comment", "receiver_parameter"}:
            continue
        type_node = field(param, "type")
        if java and param.type == "spread_parameter":
            type_node = type_node or next(iter(param.named_children), None)
        value = compact(type_node)
        if not value:
            parts.append("..." if param.type == "variadic_parameter" else "?")
            continue
        if java:
            value += compact(field(param, "dimensions")) + ("..." if param.type == "spread_parameter" else "")
        else:
            declarator = field(param, "declarator")
            name, _ = declarator_name(declarator)
            modifiers = compact(declarator)
            # Only simple declarator names can be removed without guessing where a type occurs.
            if name and declarator and name.start_byte >= declarator.start_byte:
                raw = declarator.text
                start = name.start_byte - declarator.start_byte
                stop = name.end_byte - declarator.start_byte
                if len(raw) <= MAX_NAME:
                    modifiers = " ".join((raw[:start] + raw[stop:]).decode().split())
            qualifiers = " ".join(compact(child) for child in param.named_children if child.type == "type_qualifier")
            value = " ".join(filter(None, (qualifiers, value, modifiers))).replace(" *", "*").replace(" &", "&")
        parts.append(value)
    return [] if parts == ["void"] and not java else parts


def declarator_name(node):
    function = None
    for _ in range(24):
        if node is None or node.type in DECLARATORS:
            return node, function
        if node.type == "function_declarator":
            function = node
            inner = field(node, "declarator")
            if inner and inner.type == "parenthesized_declarator":
                return None, None  # Function pointers cannot be resolved by lexical name.
        node = field(node, "declarator") or (
            next(iter(node.named_children), None) if node.type in {"parenthesized_declarator", "reference_declarator"} else None)
    return None, None


def annotations(node):
    modifiers = select(node, "modifiers")
    if not modifiers:
        return {}
    return {text(field(item, "name")).rsplit(".", 1)[-1]: field(item, "arguments")
            for item in modifiers.named_children if item.type in {"annotation", "marker_annotation"}}


def path_literal(args):
    if args is None:
        return ""
    named = args.named_children
    direct = [item for item in named if item.type == "string_literal"]
    keyed = [field(item, "value") for item in named if item.type == "element_value_pair"
             and text(field(item, "key")) in {"value", "path"}]
    values = direct + keyed
    if not values:
        return None if named else ""
    if len(values) != 1 or values[0] is None or values[0].type != "string_literal":
        return None
    candidate = text(values[0])[1:-1]
    return candidate if ROUTE.fullmatch(candidate) else None


def context_language(path, source, files, parsers):
    if path.rsplit(".", 1)[-1].lower() != "h":
        return files[path][1], False
    stem = posixpath.splitext(path)[0]
    siblings = {lang for name, (_, lang) in files.items() if posixpath.splitext(name)[0] == stem
                and lang in {"C", "C++"}}
    present = {lang for _, lang in files.values()} & {"C", "C++"}
    if len(siblings) == 1 or not siblings and len(present) == 1:
        return next(iter(siblings or present)), False
    c_root = parsers["C"].parse(source).root_node
    cpp_root = parsers["C++"].parse(source).root_node
    if c_root.has_error and not cpp_root.has_error:
        return "C++", False
    return "C/C++ header", True


class Index:
    def __init__(self, data):
        self.files = {path: (source.encode("utf-8"), lang) for path, source, lang in data}
        self.nodes = []
        self.refs = []
        self.issues = []
        self.warnings = []
        self.limited = False
        self.visits = 0
        self.signals = defaultdict(set)

    def reference(self, state, source, item, kind, target, **metadata):
        if target and len(self.refs) < MAX_RESULT:
            self.refs.append({"source": source, "target": target, "kind": kind,
                              "path": state.path, "line": item.start_point.row + 1,
                              "column": item.start_point.column + 1, **metadata})
        elif target:
            self.limited = True

    def scan(self, path, parser, lang, data):
        if len(data) > MAX_FILE:
            self.issues.append(dict(path=path, line=1, message="Native source exceeds parser byte limit."))
            return
        root = parser.parse(data).root_node
        state = Source(self, path, lang, root)
        state.add(root, state.module, path.rsplit("/", 1)[-1], "module")
        stack = [(root, state.module, state.package, False, False)]
        reported = False
        while stack:
            item, source, scope, local, conditional = stack.pop()
            self.visits += 1
            if self.visits > MAX_VISITS or len(self.nodes) >= MAX_RESULT:
                self.limited = True
                self.issues.append(dict(path=path, line=item.start_point.row + 1, message="Native parser traversal limit reached."))
                return
            if item.is_error or item.is_missing:
                if not reported:
                    self.issues.append(dict(path=path, line=item.start_point.row + 1, message="Tree-sitter recovered a syntax error."))
                    reported = True
                continue
            conditional |= item.type in {"preproc_if", "preproc_ifdef", "preproc_elif", "preproc_else"}
            if item.type in {"preproc_if", "preproc_ifdef"} and not state.conditional:
                state.conditional = True
                self.warnings.append(dict(path=path, line=item.start_point.row + 1,
                                          message="Conditional preprocessing is not evaluated."))
            if lang == "Java":
                source, scope, local = state.java(item, source, scope, local)
            else:
                source, scope, local = state.native(item, source, scope, local, conditional)
            if item.type in SIGNALS:
                self.signals[source].add(SIGNALS[item.type])
            if item.type == "call_expression" and (signal := ALLOCATION_CALLS.get(text(field(item, "function")))):
                self.signals[source].add(signal)
            stack.extend((child, source, scope, local, conditional) for child in reversed(item.named_children))

    def result(self):
        # Merge a single implementation with its matching declarations. Keep distinct
        # definitions or language-ambiguous headers separate and report ambiguous lookup.
        grouped = defaultdict(list)
        for node in self.nodes:
            grouped[node["id"]].append(node)
        nodes = {}
        declaration_refs = []
        for identity, entries in grouped.items():
            definitions = [node for node in entries if node.get("definition", True)]
            chosen = definitions[0] if definitions else entries[0]
            if len(definitions) > 1 and chosen["kind"] not in {"namespace", "package", "macro"}:
                self.warnings.append(dict(path=chosen["path"], line=chosen["line"],
                                          message="Multiple definitions share a symbol identity. References may be ambiguous."))
                chosen["ambiguous"] = True
            locations = [{key: node[key] for key in ("path", "line", "end", "definition")}
                         for node in entries if node is not chosen and "definition" in node][:24]
            if locations:
                chosen["locations"] = locations
            if signals := self.signals.get(identity):
                chosen["syntax_signals"] = sorted(signals)
            nodes[identity] = chosen
            for node in entries:
                if node is not chosen and node["module"] != chosen["module"]:
                    declaration_refs.append(dict(source=node["module"], target=identity, kind="declares",
                                                 path=node["path"], line=node["line"], column=node["column"]))
        return dict(nodes=list(nodes.values()), refs=self.refs, declaration_refs=declaration_refs,
                    issues=self.issues, warnings=self.warnings, limited=self.limited)


class Source:
    def __init__(self, index, path, lang, root):
        self.index, self.path, self.lang = index, path, lang
        self.module = f"{lang}:{path}"
        self.conditional = False
        package = select(root, "package_declaration") if lang == "Java" else None
        self.package = text(select(package, "identifier", "scoped_identifier"))
        self.imports = []
        for item in root.named_children if lang == "Java" else []:
            if item.type == "import_declaration" and not any(child.type == "static" for child in item.children):
                name = text(select(item, "identifier", "scoped_identifier"))
                if name and not select(item, "asterisk"):
                    self.imports.append(name)
        self.controllers = {}

    def add(self, node, symbol, label, kind, **metadata):
        if len(symbol) > 850 or not label:
            return None
        self.index.nodes.append(dict(id=symbol, label=label, kind=kind, language=self.lang,
                                     path=self.path, module=self.module, line=node.start_point.row + 1,
                                     end=max(node.start_point.row + 1, node.end_point.row + int(bool(node.end_point.column))),
                                     column=node.start_point.column + 1, endColumn=node.end_point.column + 1, **metadata))
        return symbol

    def ref(self, item, source, kind, name, **metadata):
        self.index.reference(self, source, item, kind, name, lang=self.lang, **metadata)

    def java(self, node, source, scope, local):
        kind = node.type
        name = text(field(node, "name"))

        def join(part):
            return ".".join(filter(None, (scope, part)))

        if kind == "package_declaration" and self.package:
            self.add(node, f"Java:package:{self.package}:{self.path}", self.package, "package")
        elif kind == "import_declaration":
            target = text(select(node, "identifier", "scoped_identifier"))
            wildcard = select(node, "asterisk") is not None
            static = any(child.type == "static" for child in node.children)
            self.ref(node, self.module, "import", target + (".*" if wildcard else ""), lookup="java_exact",
                     disabled=static or wildcard)
        elif kind in JAVA_TYPES and name:
            owner = join(name)
            identity = self.add(node, "Java:" + owner if not local else f"Java:{self.path}#{owner}",
                                owner, JAVA_TYPES[kind], qualified=owner, definition=True)
            if not identity:
                return source, scope, local
            for container, relationship in (("superclass", "inherits"), ("interfaces", "implements")):
                bases = field(node, container)
                if not bases and container == "interfaces":
                    bases = select(node, "extends_interfaces")
                    relationship = "inherits"
                if bases:
                    entries = select(bases, "type_list") or bases
                    for base in entries.named_children:
                        hint = text(select(base, "type_identifier", "scoped_type_identifier") or base).split("<", 1)[0]
                        self.ref(base, identity, relationship, hint, lookup="java_type", package=self.package,
                                 imports=self.imports, scope=owner)
            tags = annotations(node)
            if {"RestController", "Controller"} & tags.keys():
                self.controllers[owner] = path_literal(tags.get("RequestMapping"))
            scope, source = owner, identity
        elif kind in {"method_declaration", "constructor_declaration", "compact_constructor_declaration"} and name:
            params = signature(field(node, "parameters"), java=True)
            variant = "(" + ",".join(params) + ")"
            body = field(node, "body")
            tags = annotations(node)
            endpoints = []
            if scope in self.controllers and self.controllers[scope] is not None:
                for tag, verb in ANNOTATION_METHODS.items():
                    if tag in tags and (suffix := path_literal(tags[tag])) is not None:
                        endpoint = (self.controllers[scope].rstrip("/") + suffix) or "/"
                        endpoints.append(f"{verb} {endpoint}")
            identity = self.add(node, f"{source}#{name}{variant}", name + variant,
                                "api" if endpoints else "constructor" if kind != "method_declaration" else "method",
                                defined_name=name, qualified=join(name), owner=scope, parameters=params,
                                signature=variant, definition=body is not None, callable=True,
                                static=bool(select(node, "modifiers") and any(child.type == "static" for child in select(node, "modifiers").children)),
                                body_hash=hashlib.sha256(body.text).hexdigest() if body else None,
                                **({"httpEndpoint": endpoints[0], "httpEndpoints": endpoints} if endpoints else {}))
            return identity or source, scope, True
        elif kind == "method_invocation" and local and name:
            receiver = field(node, "object")
            obj = text(receiver)
            arguments = field(node, "arguments")
            types = [java_argument(arg) for arg in arguments.named_children if arg.type != "comment"] if arguments else []
            if receiver is None or obj == "this":
                self.ref(node, source, "calls", name, lookup="java_call", scope=scope, args=types,
                         package=self.package, imports=self.imports)
            else:
                # An arbitrary variable receiver cannot establish dispatch. A known type
                # can be recognized later, and only explicit static methods are eligible.
                self.ref(node, source, "calls", name, lookup="java_call", receiver=obj, scope=scope,
                         args=types, package=self.package, imports=self.imports)
        return source, scope, local

    def native(self, node, source, scope, local, conditional):
        kind = node.type
        if kind == "preproc_include":
            literal = field(node, "path")
            value = text(literal)
            quoted = bool(literal and literal.type == "string_literal")
            spec = value[1:-1] if quoted or value.startswith("<") else value
            self.ref(node, self.module, "include", spec, lookup="include", quoted=quoted,
                     disabled=conditional or not value.startswith(('"', '<')))
        elif kind in {"preproc_def", "preproc_function_def"}:
            name = text(field(node, "name"))
            self.add(node, f"{self.module}#{name}", name, "macro", defined_name=name, qualified=name,
                     definition=True, conditional=conditional)
        elif kind in NATIVE_TYPES:
            name = text(field(node, "name"))
            if not name and kind == "namespace_definition":
                name = f"(anonymous@{self.path})"
            body = field(node, "body")
            if name and (body is not None or node.parent.type in {"translation_unit", "declaration_list"}):
                namespace = "::".join(filter(None, (scope, name)))
                identity = f"{self.lang}:{namespace}" if not local else f"{source}#{name}"
                identity = self.add(node, identity, namespace, NATIVE_TYPES[kind],
                                    qualified=namespace, definition=body is not None, conditional=conditional)
                if identity:
                    for base in (select(node, "base_class_clause").named_children
                                 if select(node, "base_class_clause") else []):
                        if base.type in {"type_identifier", "qualified_identifier", "template_type"}:
                            self.ref(base, identity, "inherits", compact(base).split("<", 1)[0], lookup="native_type",
                                     scope=scope, disabled=conditional)
                    return identity, namespace, local
        elif kind in {"function_definition", "declaration", "field_declaration", "type_definition"} and not local:
            declarators = node.children_by_field_name("declarator")
            for declarator in declarators:
                named, function = declarator_name(declarator)
                name = compact(named)
                if not name:
                    continue
                qualified = "::".join(filter(None, (scope, name)))
                internal = any(compact(child) == "static" for child in node.named_children
                               if child.type == "storage_class_specifier") and "::" not in qualified
                prefix = self.module + "#" if internal else f"{self.lang}:"
                if function and kind != "type_definition":
                    parameters = signature(field(function, "parameters"))
                    qualifiers = " ".join(compact(child) for child in function.named_children
                                          if child.type in {"type_qualifier", "ref_qualifier"})
                    variant = "(" + ",".join(parameters) + ")" + (" " + qualifiers if qualifiers else "")
                    template = node.parent.type == "template_declaration"
                    if template:
                        variant += " template[" + str(len(field(node.parent, "parameters").named_children)) + "]"
                    owner, _, simple = qualified.rpartition("::")
                    owner_name = owner.rsplit("::", 1)[-1]
                    body = field(node, "body")
                    member = (source != self.module and source.split(":", 1)[-1] == owner and
                              node.parent.type == "field_declaration_list")
                    function_kind = ("destructor" if simple.startswith("~") else
                                     "constructor" if simple == owner_name else
                                     "method" if kind == "field_declaration" or member or "::" in name and bool(owner) else "function")
                    identity = self.add(node, prefix + qualified + variant, qualified + variant, function_kind,
                                        qualified=qualified, defined_name=simple, owner=owner, parameters=parameters,
                                        signature=variant, definition=kind == "function_definition", callable=True,
                                        conditional=conditional, template=template,
                                        body_hash=hashlib.sha256(body.text).hexdigest() if body else None)
                    if kind == "function_definition":
                        return identity or source, owner, True
                elif kind == "type_definition":
                    self.add(node, prefix + qualified + "#typedef", qualified, "typedef",
                             qualified=qualified, definition=True, conditional=conditional)
                elif kind == "declaration":
                    self.add(node, prefix + qualified + "#global", qualified, "global",
                             qualified=qualified, definition=not any(compact(child) == "extern" for child in node.named_children),
                             conditional=conditional)
        elif kind == "call_expression":
            function = field(node, "function")
            if function and function.type in {"identifier", "qualified_identifier"}:
                args = field(node, "arguments")
                types = [native_argument(arg, self.lang) for arg in args.named_children if arg.type != "comment"] if args else []
                self.ref(node, source, "calls", compact(function), lookup="native_call", scope=scope,
                         args=types, disabled=conditional)
            elif function and function.type == "field_expression":
                self.ref(node, source, "calls", compact(function), lookup="native_call", disabled=True)
        return source, scope, local


def java_argument(node):
    labels = {"decimal_integer_literal": "int", "hex_integer_literal": "int", "octal_integer_literal": "int",
              "character_literal": "char", "string_literal": "String", "true": "boolean", "false": "boolean"}
    if labels.get(node.type) == "int" and text(node).lower().endswith("l"):
        return "long"
    return labels.get(node.type)


def native_argument(node, language):
    value = text(node)
    if node.type == "number_literal" and re.fullmatch(r"[0-9]+", value):
        return "int"
    if node.type == "char_literal":
        return "char" if language == "C++" else "int"
    if node.type in {"true", "false"} and language == "C++":
        return "bool"
    return None


def analyze(data):
    from tree_sitter import LANGUAGE_VERSION, MIN_COMPATIBLE_LANGUAGE_VERSION, Language, Parser
    import tree_sitter_c
    import tree_sitter_cpp
    import tree_sitter_java

    languages = {name: Language(module.language()) for name, module in
                 (("Java", tree_sitter_java), ("C", tree_sitter_c), ("C++", tree_sitter_cpp))}
    if not all(MIN_COMPATIBLE_LANGUAGE_VERSION <= item.abi_version <= LANGUAGE_VERSION for item in languages.values()):
        raise RuntimeError("Native grammar ABI is incompatible.")
    parsers = {name: Parser(grammar) for name, grammar in languages.items()}
    index = Index(data)
    for path, (source, _) in index.files.items():
        if index.limited or len(source) > MAX_FILE:
            index.issues.append(dict(path=path, line=1, message="Native parser input limit reached."))
            index.limited = True
            continue
        language, ambiguous = context_language(path, source, index.files, parsers)
        if ambiguous:
            index.warnings.append(dict(path=path, line=1, message="Header dialect is uncertain. Parsed conservatively as C."))
        index.scan(path, parsers["C" if ambiguous else language], language, source)
    return index.result()


if __name__ == "__main__":
    if sys.platform.startswith("linux"):
        import resource
        resource.setrlimit(resource.RLIMIT_AS, (256 * 1024 * 1024, 256 * 1024 * 1024))
    raw = sys.stdin.buffer.read(32 * 1024 * 1024 + 1)
    if len(raw) > 32 * 1024 * 1024:
        raise ValueError("Native parser payload exceeds its limit.")
    json.dump(analyze(json.loads(raw)), sys.stdout, separators=(",", ":"))
