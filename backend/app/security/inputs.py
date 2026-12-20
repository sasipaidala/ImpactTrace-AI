import io
import json
import re
import stat
import struct
import zipfile
from pathlib import PurePosixPath

from ..languages import Archive, OTHER, language
from ..integrations.registries import INPUTS, manifest_inventory

IGNORED = {".git", ".venv", "venv", "node_modules", "__pycache__", "dist", "build", "vendor", "coverage", "target", "out", "bower_components"}
SECRET_FILE = {"credentials.py", "secrets.py", "local_settings.py"}
SOURCE_LIMIT = 5 * 1024 * 1024
FILE_LIMIT = 256 * 1024
ZIP_DIRECTORY_LIMIT = 2 * 1024 * 1024
ZIP_ENTRY_LIMIT = 5000
ZIP_END = struct.Struct("<4s4H2LH")

MASKS = (
    (r"(?i)\bauthorization[\"']?\s*[:=]\s*[\"']?(?:bearer|basic)\s+[^\s\"',]+", "Authorization: [REDACTED]"),
    (r"""(?i)((?:password|passwd|secret(?:[_-]?key)?|(?:api|gemini_api)[_-]?key|(?:refresh|access|github)[_-]?token)["']?\s*[:=]\s*)(?:"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'|[^\s,;]+)""", r"\1[REDACTED]"),
    (r"(?i)\b(?:postgres(?:ql)?|mysql|mongodb|rediss?)(?:\+[\w-]+)?://[^\s\"']+", "[CONNECTION REDACTED]"),
    (r"\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+", "[TOKEN REDACTED]"),
    (r"\b(?:gh[pousr]_[A-Za-z0-9_]{12,}|github_pat_[A-Za-z0-9_]{12,}|AIza[0-9A-Za-z_-]{30,})\b", "[KEY REDACTED]"),
    (r"\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b", "[EMAIL REDACTED]"),
)


REDACTIONS = tuple((re.compile(pattern), replacement) for pattern, replacement in MASKS)


def redact(value: str) -> str:
    for pattern, replacement in REDACTIONS:
        value = pattern.sub(replacement, value)
    return value


def check_zip_directory(data):
    # Bound central directory allocation before ZipFile parses individual entries.
    end = data.rfind(b"PK\x05\x06", max(0, len(data) - 65_535 - ZIP_END.size))
    if end < 0 or end + ZIP_END.size > len(data):
        raise ValueError("Upload a valid ZIP archive.")
    _, disk, directory_disk, disk_entries, entries, size, offset, comment = ZIP_END.unpack_from(data, end)
    if (disk or directory_disk or disk_entries != entries or offset + size != end
            or end + ZIP_END.size + comment != len(data) or data[max(0, end - 20):end - 16] == b"PK\x06\x07"):
        raise ValueError("Upload a standard, single-part ZIP archive.")
    if entries > ZIP_ENTRY_LIMIT or size > ZIP_DIRECTORY_LIMIT:
        raise ValueError("Archive exceeds the entry or directory size limit.")


def read_archive(data: bytes, max_files: int, strip_root: bool = False) -> dict[str, str]:
    check_zip_directory(data)
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as error:
        raise ValueError("Upload a valid ZIP archive.") from error

    with archive:
        entries = archive.infolist()
        if len(entries) > ZIP_ENTRY_LIMIT or sum(member.file_size for member in entries) > 100 * 1024 * 1024:
            raise ValueError("Archive exceeds the extracted size or entry limit.")

        files = Archive()
        seen = set()
        manifests = {}
        manifest_paths = set()
        tsconfig_paths = set()
        manifest_bytes = 0
        source_size = 0
        for member in entries:
            path = PurePosixPath(member.filename)
            file_type = stat.S_IFMT(member.external_attr >> 16)
            original = member.orig_filename
            if (
                not path.parts or len(path.parts) > 32 or path.is_absolute() or ".." in path.parts or "\\" in original
                or ":" in original or any(ord(char) < 32 for char in original)
                or file_type not in {0, stat.S_IFREG, stat.S_IFDIR} or member.flag_bits & 1
            ):
                raise ValueError("Archive contains an unsafe path or entry.")
            if (member.file_size > 1024 * 1024 and member.file_size > 250 * max(member.compress_size, 1)):
                raise ValueError("Archive contains an unusually compressed entry.")
            parts = path.parts[1:] if strip_root else path.parts
            if not parts or member.is_dir():
                continue
            if (any(part.lower() in IGNORED or part.startswith(".") for part in parts)
                    or path.name.lower() in SECRET_FILE
                    or path.stem.lower() in {"credentials", "secrets", "local_settings"}
                    or path.name.lower().endswith((".min.js", ".bundle.js", ".generated.ts", ".d.ts"))):
                files.inventory["excluded"] += 1
                continue
            if parts[-1] in INPUTS:
                filename = "/".join(parts)
                if filename.casefold() in manifest_paths:
                    raise ValueError("Archive contains duplicate dependency manifests.")
                manifest_paths.add(filename.casefold())
                if (len(filename) <= 500 and len(manifests) < 40 and manifest_bytes + member.file_size <= 2 * 1024 * 1024
                        and member.file_size <= 1024 * 1024 and member.compress_type in (
                    zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED
                )):
                    manifest_bytes += member.file_size
                    try:
                        with archive.open(member) as entry:
                            manifests[filename] = entry.read(1024 * 1024 + 1).decode("utf-8-sig")
                    except (ValueError, RuntimeError, zipfile.BadZipFile):
                        pass
                continue
            if parts[-1] == "tsconfig.json" and len(tsconfig_paths) < 40:
                filename = "/".join(parts).casefold()
                if filename in tsconfig_paths:
                    raise ValueError("Archive contains duplicate TypeScript configuration paths.")
                tsconfig_paths.add(filename)
                if member.file_size > 32768 or member.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
                    files.inventory["excluded"] += 1
                    continue
                # Resolve literal prefix aliases relative to this config's workspace.
                # Imported projects never supply executable resolver configuration.
                try:
                    opts = json.loads(archive.read(member).decode("utf-8-sig"))["compilerOptions"]
                    if opts.get("baseUrl", ".") in (".", "./") and isinstance(opts.get("paths"), dict):
                        aliases = {}
                        for key, values in list(opts["paths"].items())[:32]:
                            if (re.fullmatch(r"[@\w/-]{1,60}/\*", key, re.ASCII)
                                    and isinstance(values, list) and len(values) == 1
                                    and isinstance(values[0], str)
                                    and re.fullmatch(r"(?:\./)?[\w/-]{1,100}/\*", values[0], re.ASCII)
                                    and not values[0].startswith("/")):
                                relative = values[0][:-1]
                                aliases[key[:-1]] = "/".join((*parts[:-1], relative))
                        if aliases:
                            if len(parts) == 1:
                                files.inventory["aliases"] = aliases
                            else:
                                scopes = files.inventory.setdefault("alias_scopes", {})
                                if len(scopes) < 40:
                                    scopes["/".join(parts[:-1])] = aliases
                except (ValueError, KeyError, AttributeError, TypeError, RecursionError, zipfile.BadZipFile):
                    pass
            lang = language(path)
            if not lang:
                files.inventory["excluded"] += 1
                if other := OTHER.get(path.suffix.lower()):
                    counts = files.inventory["unsupported"]
                    counts[other] = counts.get(other, 0) + 1
                continue
            name = "/".join(parts)
            if len(name) > 500:
                raise ValueError("Archive contains an unsupported source path length.")
            if name.casefold() in seen:
                raise ValueError("Archive contains duplicate source paths.")
            seen.add(name.casefold())
            source_size += member.file_size
            if member.file_size > FILE_LIMIT or source_size > SOURCE_LIMIT or len(files) >= max_files:
                raise ValueError("Repository sources exceed the configured size or file limit.")
            try:
                import tokenize

                if member.compress_type not in {zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED}:
                    raise ValueError("Use stored or deflated ZIP compression for source files.")
                with archive.open(member) as entry:
                    raw = entry.read(FILE_LIMIT + 1)
                if len(raw) != member.file_size or b"\0" in raw:
                    raise ValueError(f"Archive contains an invalid or binary {lang} source file.")
                encoding = tokenize.detect_encoding(io.BytesIO(raw).readline)[0] if lang == "Python" else "utf-8-sig"
                files[name] = raw.decode(encoding)
            except (zipfile.BadZipFile, RuntimeError, NotImplementedError, UnicodeError, SyntaxError, LookupError) as error:
                raise ValueError("An archive entry is corrupt or uses an unsupported source encoding.") from error
        if not files:
            raise ValueError("No supported files found. Include Python, JavaScript, TypeScript, JSX, TSX, Java, C or C++ source.")
        files.inventory['packages'] = manifest_inventory(manifests)
        return files
