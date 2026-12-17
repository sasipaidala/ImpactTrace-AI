"""Verify public metadata and the semantic generator with fabricated engineering facts."""
import argparse
import json
from pathlib import Path

from app.integrations import freshness, github, registries, semantic


def public_providers(url):
    passed = True
    try:
        details = github.repository(url)
        result = freshness.verify(url, details["branch"], details["revision"], None, private=False)
        print("GitHub", json.dumps({key: result[key] for key in (
            "analyzed_revision", "remote_revision", "relation", "verified_at", "stages")}))
        passed &= all(state == "verified" for state in result["stages"].values())
    except (ValueError, github.GitHubError) as error:
        print("GitHub incomplete", getattr(error, "kind", type(error).__name__))
        passed = False
    for row in (
        {"ecosystem": "npm", "name": "lodash", "resolved": "4.17.21", "pinned": None},
        {"ecosystem": "npm", "name": "lodash", "resolved": "4.17.20", "pinned": None},
        {"ecosystem": "PyPI", "name": "httpx", "resolved": None, "pinned": "0.28.1"},
        {"ecosystem": "Maven", "name": "org.springframework:spring-core", "resolved": None, "pinned": "6.2.3"},
        {"ecosystem": "npm", "name": "lodash", "resolved": None, "pinned": None},
    ):
        reply = registries.verify(row)
        print(row["name"], json.dumps(reply))
        expected = "verified" if row["resolved"] or row["pinned"] else "unresolved"
        passed &= bool(reply["registry"].get("verified_at")) and reply["advisory"]["status"] == expected
    return passed


def main():
    parser = argparse.ArgumentParser()
    choices = parser.add_mutually_exclusive_group(required=True)
    choices.add_argument("--public-github")
    choices.add_argument("--gemini-env", type=Path, help="Existing untracked configuration with a free-quota key")
    parser.add_argument("--topic", choices=semantic.TOPICS, default="architecture")
    args = parser.parse_args()
    if args.public_github:
        return 0 if public_providers(args.public_github) else 1
    print("Gemini generation requires an eligible application session with current consent.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
