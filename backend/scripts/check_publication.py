"""Review Git index blobs and optional build output without printing secret values."""

import argparse
import hashlib
import os
import re
import struct
import subprocess
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlsplit


PATTERNS = {
    "GitHub credential": rb"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,})\b",
    "Google API key": rb"\bAIza[A-Za-z0-9_-]{35}\b",
    "cloud access ID": rb"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b",
    "Slack token": rb"\bxox[baprs]-[A-Za-z0-9-]{14,}\b",
    "Brevo API key": rb"\bxkeysib-[A-Za-z0-9_-]{30,}\b",
    "private key": rb"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----",
    "JWT-shaped value": rb"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{12,}\.[A-Za-z0-9_-]{16,}\b",
    "credential assignment": (
        rb"(?im)^[ \t]*(?:export[ \t]+)?(?:JWT_SECRET_KEY|PAGES_PROXY_SECRET|GITHUB_TOKEN|GEMINI_API_KEY|"
        rb"EMAIL_PROVIDER_API_KEY|OTP_DIGEST_SECRET)"
        rb"[ \t]*=[ \t]*(?:['\"][A-Za-z0-9_./+-]{16,}['\"]|[A-Za-z0-9_./+-]{16,})(?=[ \t]*(?:[,#\r]|$))"
    ),
    "database credentials": rb"postgres(?:ql)?(?:\+psycopg)?://[^:/@\s\"']+:[^@\s\"']+@[\w.-]*",
}
# Intentional redaction and URL-parser fixtures. The exception binds to the file and exact matched bytes.
DB_FIXTURES = {
    "backend/tests/test_api.py": "5dcd9ed7244b2d4ac0e10776c294a1716c7a6b2245e0c2081af1a94e02a0bfe8",
    "backend/tests/test_engines.py": "da610b40c8ebddbe701165167b5a6ceed82865558a54e952dd0791e45487112f",
    "backend/tests/test_provider_integrations.py": "7415cf51e32d8aa6e087a71b980d94dcfce2c2c6bd4810736f81ec21d9f38c65",
}
PRIVATE_DIRS = {
    ".git", ".aws", ".codex", ".agents", ".ssh", "node_modules", "dist", "__pycache__", "reports",
    "snapshots", "uploads", "backups", "playwright-report", "test-results",
}
PRIVATE_SUFFIX = re.compile(r"\.(?:db|sqlite3?)(?:[-.].*)?$|\.(?:zip|har|pem|key|pfx|p12|map|pdf|dpapi|bak)$", re.I)


def git(*arguments):
    return subprocess.check_output(["git", *arguments])


def configured_values(path):
    values = set()
    if path is None:
        return values
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        name, _, raw = line.strip().removeprefix("export ").partition("=")
        if name not in {"GITHUB_TOKEN", "GEMINI_API_KEY", "JWT_SECRET_KEY", "PAGES_PROXY_SECRET",
                        "EMAIL_PROVIDER_API_KEY", "OTP_DIGEST_SECRET", "DATABASE_URL", "DIRECT_DATABASE_URL"}:
            continue
        value = raw.strip()
        if value.startswith(("'", '"')):
            value = value.split(value[0], 2)[1]
        else:
            value = value.split(" #", 1)[0].strip()
        if name.endswith("DATABASE_URL"):
            url = urlsplit(value)
            value = unquote(url.password or "")
        if len(value) >= 8:
            values.add(value.encode())
    return values


def private_name(name):
    path = PurePosixPath(name)
    return (any(part.lower() in PRIVATE_DIRS or part.lower().startswith((".venv", "venv")) for part in path.parts)
            or (path.name.startswith((".env", ".dev.vars")) and path.name != ".env.example")
            or bool(PRIVATE_SUFFIX.search(path.name))
            or (path.suffix == ".log" and name != "backend/app/demo/checkout.log"))


def findings(name, content, values):
    if any(value in content for value in values):
        yield "configured credential match"
    for label, pattern in PATTERNS.items():
        for match in re.finditer(pattern, content):
            if label == "database credentials" and hashlib.sha256(match[0]).hexdigest() == DB_FIXTURES.get(name):
                continue
            yield label
            break
    if name == ".env.example":
        for key, value in re.findall(rb"(?m)^([A-Z_]+)=(.*)$", content):
            if key in {b"JWT_SECRET_KEY", b"PAGES_PROXY_SECRET", b"GITHUB_TOKEN", b"GEMINI_API_KEY",
                       b"EMAIL_PROVIDER_API_KEY", b"OTP_DIGEST_SECRET", b"DIRECT_DATABASE_URL"} and value.strip():
                yield "nonempty secret template field"
    if name.endswith(".png"):
        # Review rendered pixels separately. Reject PNG text and EXIF fields that can conceal metadata.
        offset = 8
        while offset + 12 <= len(content):
            length, kind = struct.unpack_from("!I4s", content, offset)
            if kind in {b"tEXt", b"zTXt", b"iTXt", b"eXIf"}:
                yield "image text or EXIF metadata"
                break
            offset += length + 12
            if kind == b"IEND":
                break


def main():
    arguments = argparse.ArgumentParser()
    arguments.add_argument("--build", type=Path)
    arguments.add_argument("--env", type=Path, help="Optional local ignored env used only to match configured values")
    args = arguments.parse_args()
    values = configured_values(args.env)
    flagged = []
    names = git("ls-files", "--stage", "-z").split(b"\0")
    entries = [entry for entry in names if entry]
    for entry in entries:
        data, raw_name = entry.split(b"\t", 1)
        mode, object_id, stage = data.decode("ascii").split()
        name = os.fsdecode(raw_name)
        if stage != "0" or mode not in {"100644", "100755"} or private_name(name):
            flagged.append((name, "excluded path or unsupported Git entry"))
            continue
        flagged.extend((name, issue) for issue in findings(name, git("cat-file", "blob", object_id), values))
    built = []
    if args.build is not None:
        if not (args.build / "index.html").is_file():
            arguments.error("The build directory must contain index.html.")
        built = [path for path in args.build.rglob("*") if path.is_file()]
        for path in built:
            name = path.relative_to(args.build).as_posix()
            if private_name(name):
                flagged.append((name, "excluded build file"))
                continue
            flagged.extend((name, issue) for issue in findings(name, path.read_bytes(), values))
    print(f"Publication scan: {len(entries)} Git index entries, {len(built)} build files, {len(flagged)} findings.")
    for name, reason in flagged:
        if any(findings("", name.encode(), values)):
            name = "[redacted path]"
        print(f"{name!r}: {reason}")
    return int(bool(flagged) or not entries)


if __name__ == "__main__":
    raise SystemExit(main())
