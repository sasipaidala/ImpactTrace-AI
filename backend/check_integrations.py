"""Check the integrations using only local configuration and safe output."""

import argparse
import json
import re
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request

from httpx import TransportError

from app import config
from app.integrations import gemini, github
from app.integrations.transport import failure_kind
from scripts.check_postgres import neon_check

GOOGLE_API = "https://generativelanguage.googleapis.com/v1beta"
MODEL_NAME = re.compile(r"^models/[A-Za-z0-9_.-]{1,100}$")


class GoogleProbeError(Exception):
    pass


def google_request(path, body=None):
    contents = json.dumps(body).encode() if body else None
    request = Request(
        f"{GOOGLE_API}/{path}", data=contents,
        headers={"X-Goog-Api-Key": config.GEMINI_API_KEY, "Content-Type": "application/json"},
    )
    try:
        with github.OPENER.open(request, timeout=10) as response:
            raw = response.read(2 * 1024 * 1024 + 1)
    except HTTPError as error:
        raise GoogleProbeError(f"Google API returned HTTP {error.code}") from None
    except (OSError, URLError) as error:
        raise GoogleProbeError(f"{failure_kind(error)} failure from this environment") from None
    if len(raw) > 2 * 1024 * 1024:
        raise GoogleProbeError("Google API response exceeded the size limit")
    try:
        return json.loads(raw)
    except (ValueError, UnicodeError):
        raise GoogleProbeError("Google API did not return readable model data") from None


def rest_models():
    names = {}
    following = ""
    for _ in range(10):
        query = {"pageSize": 100}
        if following:
            query["pageToken"] = following
        page = google_request("models?" + urlencode(query))
        for row in page.get("models", []):
            name = row.get("name", "")
            if MODEL_NAME.fullmatch(name):
                names[name.removeprefix("models/")] = "generateContent" in row.get("supportedGenerationMethods", [])
        following = page.get("nextPageToken")
        if not following:
            return names
    raise GoogleProbeError("model list exceeded ten pages")


def sdk_models(client):
    names = {}
    for index, model in enumerate(client.models.list(config={"page_size": 100})):
        if index >= 1000:
            raise GoogleProbeError("model list exceeded the diagnostic limit")
        name = model.name or ""
        if MODEL_NAME.fullmatch(name):
            names[name.removeprefix("models/")] = "generateContent" in (model.supported_actions or [])
    return names


def google_check(smoke, adapter=False):
    if not config.GEMINI_API_KEY:
        print("Gemini: GEMINI_API_KEY is missing or empty.")
        return False

    client, types = None, None
    try:
        client, types = gemini.sdk_client(config.GEMINI_API_KEY)
        print("Gemini SDK: official google-genai import and client construction passed.")
    except gemini.GeminiError:
        print("Gemini SDK: unavailable. Using Google's official REST endpoint for the live diagnostic.")
    except Exception:
        print("Gemini SDK: client could not initialize. Using Google's official REST endpoint for the live diagnostic.")

    try:
        names = sdk_models(client) if client is not None else rest_models()
        print(f"Gemini model listing: {len(names)} live model identifiers.")
        for name, allows_text in sorted(names.items()):
            print(f"  {name}{' (generateContent)' if allows_text else ''}")
        text_models = {name for name, supported in names.items() if supported}
        candidates = gemini.model_candidates(config.GEMINI_MODEL, config.GEMINI_FALLBACK_MODEL)
        model = gemini.available_generation_model(candidates, text_models)
        if not model:
            print("Gemini: neither configured model has verified generateContent access from the model list.")
            return False
        print(f"Gemini selected route: {model}; expected serving route: {gemini.MODEL_ROUTES[model]}.")
        if not smoke:
            print("Gemini generation probe: skipped. Pass --gemini-smoke to send a minimal text request.")
            return True
        prompt = "Reply with only OK."
        if client is not None:
            response = client.models.generate_content(
                model=model, contents=prompt, config=types.GenerateContentConfig(max_output_tokens=120),
            )
            answer, model_version = response.text or "", response.model_version
        else:
            response = google_request(f"models/{model}:generateContent", {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"maxOutputTokens": 120},
            })
            answer = "".join(part.get("text", "") for candidate in response.get("candidates", [])
                             for part in candidate.get("content", {}).get("parts", []) if not part.get("thought"))
            model_version = response.get("modelVersion")
        serving = model_version if isinstance(model_version, str) and gemini.MODEL_ID.fullmatch(model_version) else "not supplied"
        passed = answer.strip().strip(".").upper() == "OK"
        print(f"Gemini generation: {'expected reply received' if passed else 'expected reply absent'}; API-reported model: {serving}.")
        if passed and adapter:
            if client is None:
                print("Gemini adapter: SDK unavailable.")
                return False
            result = gemini.explain([{
                "id": "synthetic.checkout", "kind": "component", "facts": {"incoming_dependencies": 1},
            }], "phase8-diagnostic", diagnostic_model=model)
            passed = result.evidence_indices == (0,)
            print(f"Gemini adapter: {'valid structured response and evidence reference' if passed else 'unexpected reference'}; "
                  f"API-reported model: {result.model or 'not supplied'}.")
        return passed
    except GoogleProbeError as error:
        print(f"Gemini live check: {error}.")
        return False
    except gemini.GeminiError as error:
        status = f" (upstream HTTP {error.upstream_status})" if error.upstream_status else ""
        print(f"Gemini adapter: {error.code}{status}.")
        return False
    except Exception as error:
        status = getattr(error, "code", None)
        if isinstance(status, int):
            report = f"provider HTTP {status} ({gemini.provider_error(error).code})"
        elif isinstance(error, (OSError, TransportError)):
            report = f"{failure_kind(error)} failure from this environment"
        else:
            report = f"diagnostic failure ({type(error).__name__})"
        print(f"Gemini live check: {report}.")
        return False
    finally:
        if client is not None:
            client.close()


def github_step(label, read):
    try:
        result = read()
    except github.GitHubError as error:
        outcome = f"upstream HTTP {error.upstream_status}" if error.upstream_status else "no upstream status available"
        print(f"GitHub {label}: {error.kind or 'provider response error'} ({outcome}).")
        return None
    print(f"GitHub {label}: passed.")
    return result


def github_check(repository_url):
    if not config.GITHUB_TOKEN:
        print("GitHub: GITHUB_TOKEN is missing or empty.")
        return False
    token = github.credentials(config.GITHUB_TOKEN)
    if github_step("token authentication", lambda: github.api_json("user", token)) is None:
        print("GitHub repository, branch, commit and pull request checks: blocked before repository reads.")
        return False
    if repository_url:
        repo = github.slug(repository_url)
    else:
        rows = github_step("owned repository listing", lambda: github.api_json("user/repos?type=owner&per_page=20", token))
        candidate = next((row for row in (rows or []) if row.get("size", 0) > 0 and row.get("html_url")), None)
        if candidate is None:
            print("GitHub: no non-empty owned repository in the response. Use --github-repo with an authorized URL.")
            return False
        repo = github.slug(candidate["html_url"])
    metadata = github_step("repository metadata", lambda: github.metadata(repo, token, allow_private=True))
    if metadata is None:
        return False
    ref = metadata["default_branch"]
    branch = github_step("default branch", lambda: github.endpoint(repo, f"branches/{quote(ref, safe='')}", token))
    commit = github_step("commit retrieval", lambda: github.revision(repo, branch["commit"]["sha"] if branch else ref, token))
    pulls = github_step("pull request listing", lambda: github.endpoint(repo, "pulls?state=all&per_page=1", token))
    if pulls:
        pr = github_step("individual pull request retrieval", lambda: github.endpoint(repo, f"pulls/{int(pulls[0]['number'])}", token))
    else:
        pr = None
        if pulls == []:
            print("GitHub individual pull request: skipped because the authorized repository has no pull requests.")
    return branch is not None and commit is not None and pulls is not None and (not pulls or pr is not None)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--github-repo", help="An existing, authorized https://github.com/owner/repo URL.")
    parser.add_argument("--only", choices=("github", "gemini", "neon"), help="Run checks for one provider.")
    parser.add_argument("--gemini-smoke", action="store_true", help="Send one harmless request from a confirmed unbilled project.")
    parser.add_argument("--gemini-adapter", action="store_true", help="Send synthetic evidence only after the smoke test passes.")
    args = parser.parse_args()
    if (args.gemini_adapter and not args.gemini_smoke) or (args.gemini_smoke and args.only not in {None, "gemini"}):
        parser.error("Use --gemini-adapter with --gemini-smoke and select Gemini.")
    for key, value in {
        "DATABASE_URL": config.DATABASE_URL, "DIRECT_DATABASE_URL": config.DIRECT_DATABASE_URL,
        "GEMINI_API_KEY": config.GEMINI_API_KEY, "GEMINI_MODEL": config.GEMINI_MODEL, "GITHUB_TOKEN": config.GITHUB_TOKEN,
    }.items():
        print(f"{key}: {'configured' if value else 'missing'}")
    outcomes = []
    for name, check, arguments in (
        ("Gemini", google_check, (args.gemini_smoke, args.gemini_adapter)),
        ("GitHub", github_check, (args.github_repo,)),
        ("Neon", neon_check, ()),
    ):
        if args.only and args.only != name.lower():
            continue
        try:
            outcomes.append(check(*arguments))
        except Exception as error:
            print(f"{name}: diagnostic could not complete ({type(error).__name__}).")
            outcomes.append(False)
    return 0 if all(outcomes) else 1


if __name__ == "__main__":
    raise SystemExit(main())
