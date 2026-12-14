"""Verify public metadata and the semantic generator with fabricated engineering facts."""
import argparse
import json
from pathlib import Path

from dotenv import dotenv_values

from app import config
from app.integrations import freshness, gemini, github, registries, semantic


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


def verify_gemini(path, topic):
    settings = dotenv_values(path)
    config.GEMINI_API_KEY = settings.get("GEMINI_API_KEY") or ""
    config.GEMINI_MODEL = settings.get("GEMINI_MODEL") or config.GEMINI_MODEL
    config.GEMINI_FALLBACK_MODEL = settings.get("GEMINI_FALLBACK_MODEL") or config.GEMINI_FALLBACK_MODEL
    if not config.GEMINI_API_KEY:
        print("No Gemini API key is configured.")
        return False
    try:
        client, _ = gemini.sdk_client(config.GEMINI_API_KEY)
        try:
            available = {model.name.removeprefix("models/") for model in client.models.list()}
        finally:
            client.close()
        allowed = set(gemini.MODEL_ROUTES) | set(gemini.MODEL_ROUTES.values())
        print("Listed Gemini models", len(available), "approved model IDs", sorted(available & allowed))
        synthetic = [
            {"kind": "component", "facts": {"type": "api", "incoming_dependencies": 4}},
            {"kind": "component", "facts": {"type": "function", "incoming_dependencies": 9}},
            {"kind": "architecture", "facts": {"cycles": 1}},
            {"kind": "dependency", "facts": {"update": "major", "advisory_count": 1}},
            {"kind": "impact", "facts": {"heuristic_score": 62}},
        ]
        result = semantic.analyze(topic, synthetic, "synthetic-operator-check")
        print(json.dumps(result, ensure_ascii=True))
        return result["status"] == "complete" and bool(result["serving_model"])
    except gemini.GeminiError as error:
        print("Gemini incomplete", error.code, error.upstream_status)
        return False
    except Exception as error:
        reason = gemini.provider_error(error)
        print("Gemini incomplete", reason.code, reason.upstream_status)
        return False


def main():
    parser = argparse.ArgumentParser()
    choices = parser.add_mutually_exclusive_group(required=True)
    choices.add_argument("--public-github")
    choices.add_argument("--gemini-env", type=Path, help="Existing untracked configuration with a free-quota key")
    parser.add_argument("--topic", choices=semantic.TOPICS, default="architecture")
    args = parser.parse_args()
    if args.public_github:
        return 0 if public_providers(args.public_github) else 1
    return 0 if verify_gemini(args.gemini_env, args.topic) else 1


if __name__ == "__main__":
    raise SystemExit(main())
