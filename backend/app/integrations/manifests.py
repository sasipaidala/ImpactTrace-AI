"""Read literal declarations from bounded text. Build tools are never invoked."""
import json
import re
from xml.etree import ElementTree

NATIVE_INPUTS = {"pom.xml", "build.gradle", "build.gradle.kts", "CMakeLists.txt", "conanfile.txt", "vcpkg.json"}
MAVEN = re.compile(r"[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*:[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*")
EXACT = re.compile(r"[0-9][A-Za-z0-9._+-]{0,49}")
NAME = re.compile(r"[A-Za-z0-9_.+-]{1,100}")
GRADLE = re.compile(r"""^\s*(?:api|implementation|compileOnly|runtimeOnly|testImplementation|testRuntimeOnly)\s*(?:\(\s*|\s+)["']([^"'$]{1,240})["']\s*\)?\s*(?://.*)?$""")
CMAKE = re.compile(r"^\s*find_package\s*\(\s*([A-Za-z0-9_.+-]{1,100})(?:\s+([0-9.]{1,30}))?(?:\s+(?:REQUIRED|QUIET|EXACT|CONFIG|MODULE|NO_MODULE))*\s*\)\s*(?:#.*)?$", re.I)


def safe_xml(raw):
    if len(raw) > 1024 * 1024 or "\x00" in raw or "<!" in raw.replace("<!--", ""):
        raise ValueError("Unsupported XML metadata.")
    # Decode to text before parsing so alternate encodings cannot hide declarations.
    try:
        root = ElementTree.fromstring(raw)
    except ElementTree.ParseError as error:
        raise ValueError("Malformed XML metadata.") from error
    for node in root.iter():
        if "}" in node.tag:
            node.tag = node.tag.rsplit("}", 1)[1]
    return root


def dependencies(path, text):
    if path == "pom.xml":
        try:
            root = safe_xml(text)
        except ValueError:
            return
        if root.tag != "project":
            return
        for row in root.findall("./dependencies/dependency")[:200]:
            name = f"{(row.findtext('groupId') or '').strip()}:{(row.findtext('artifactId') or '').strip()}"
            version = (row.findtext("version") or "").strip()
            if len(name) <= 200 and MAVEN.fullmatch(name):
                yield "Maven", name, version or None
    elif path in {"build.gradle", "build.gradle.kts"}:
        # Multiline strings, interpolated variables, version catalogs and build
        # execution are outside this literal scanner's scope.
        clean = re.sub(r'/\*.*?\*/|"""[\s\S]*?"""|\x27\x27\x27[\s\S]*?\x27\x27\x27', "", text, flags=re.S)
        for line in clean.splitlines():
            match = GRADLE.fullmatch(line)
            if match:
                parts = match[1].split(":")
                name = ":".join(parts[:2])
                if len(parts) in {2, 3} and len(name) <= 200 and MAVEN.fullmatch(name):
                    yield "Maven", name, parts[2] if len(parts) == 3 else None
    elif path == "CMakeLists.txt":
        for line in text.splitlines():
            if match := CMAKE.fullmatch(line):
                yield "CMake", match[1], match[2]
    elif path == "conanfile.txt":
        requires = False
        for line in text.splitlines():
            item = line.strip()
            if item.startswith("["):
                requires = item == "[requires]"
            elif requires:
                name, _, version = item.partition("/")
                if NAME.fullmatch(name) and EXACT.fullmatch(version):
                    yield "Conan", name, version
    elif path == "vcpkg.json":
        try:
            data = json.loads(text)
            entries = data.get("dependencies", []) if isinstance(data, dict) else []
        except (ValueError, RecursionError):
            return
        for entry in entries[:200] if isinstance(entries, list) else []:
            name = entry.get("name") if isinstance(entry, dict) else entry
            version = entry.get("version>=") if isinstance(entry, dict) else None
            if isinstance(name, str) and NAME.fullmatch(name):
                yield "vcpkg", name, ">=" + version if isinstance(version, str) and EXACT.fullmatch(version) else None
