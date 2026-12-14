"""Run a connected hybrid API probe using fabricated source and disposable SQLite."""
import argparse
import itertools
import json
import secrets
from pathlib import Path
from tempfile import TemporaryDirectory

from dotenv import dotenv_values

from app import config
from app.integrations import gemini, registries


def model_discovery():
    client, _ = gemini.sdk_client(config.GEMINI_API_KEY)
    try:
        names = {model.name.removeprefix("models/") for model in itertools.islice(client.models.list(), 250)
                 if isinstance(model.name, str)}
    finally:
        client.close()
    print("Approved model IDs visible to the project:", sorted(names & (gemini.MODEL_ROUTES.keys() | set(gemini.MODEL_ROUTES.values()))))
    if not gemini.available_generation_model(gemini.model_candidates(config.GEMINI_MODEL, config.GEMINI_FALLBACK_MODEL), names):
        raise SystemExit("No approved configured model was visible. Check Google AI Studio metadata.")


def app_probe(folder, topic):
    # Set the connection before importing app.main or app.database.
    config.DATABASE_URL = "sqlite:///" + (Path(folder) / "hybrid.db").as_posix()
    config.DIRECT_DATABASE_URL = ""
    config.PRODUCTION = False
    config.ORIGINS = ("http://testserver",)
    config.REGISTRATION_MODE = "open"
    config.EMAIL_VERIFICATION = "local-off"
    config.AI = True
    config.GEMINI_SEMANTIC_VERIFIED = True
    from starlette.testclient import TestClient
    from app import demo, services
    from app.api.health import key_for, remember
    from app.database import DB, Repository, User
    from app.engines import repomind
    from app.main import app
    from sqlalchemy import select

    def seed(owner, origin, sources):
        repo = Repository(user_id=owner.id, name="Synthetic verification", origin=origin, private=int(origin == "upload"),
                          url="https://github.com/example/impacttrace-fixture" if origin == "github" else None)
        session.add(repo)
        session.flush()
        graph = repomind.analyze(sources)
        graph["metrics"] = repomind.graph_metrics(graph)
        return services.store_snapshot(session, repo.id, sources, "synthetic", "a" * 40, graph)

    with TestClient(app, headers={"Origin": "http://testserver"}) as client:
        email = "probe@example.test"
        auth = client.post("/api/v1/auth/register", json={"name": "Hybrid verification", "email": email,
                                                          "password": secrets.token_urlsafe(25)})
        auth.raise_for_status()
        client.headers["Authorization"] = "Bearer " + auth.json()["access_token"]
        with DB.begin() as session:
            owner = session.scalar(select(User).where(User.email == email))
            synthetic = {"worker.py": "def total(values):\n    return sum(values)\n",
                         "service.py": "from worker import total\n\ndef checkout():\n    return total([1, 2])\n"}
            snapshot = seed(owner, "github", synthetic)
            snap = snapshot.id
            if topic == "dependency updates":
                package = registries.verify({"ecosystem": "npm", "name": "lodash", "resolved": "4.17.20", "pinned": None})
                if not package["registry"].get("verified_at") or package["advisory"]["status"] != "verified":
                    raise SystemExit("Verified dependency evidence was unavailable. Generation was skipped.")
                remember(key_for(owner, snapshot, "package", ("npm", "lodash")), {"name": "lodash", **package}, 120)
            if topic == "source review":
                snap = seed(owner, "upload", demo.sources()).id
        if topic == "change impact":
            client.post(f"/api/v1/impacts/{snap}", json={"component": "worker.total"}).raise_for_status()
        if topic == "source review":
            body = {"stage": "review", "external": True, "component": "store.pricing.discounted_total", "topic": "potential bugs"}
        else:
            body = {"stage": "semantic", "topic": topic, "external": True}
        response = client.post(f"/api/v1/repository-health/{snap}", json=body)
        response.raise_for_status()
        result = response.json()
        # Never print full code, session tokens or arbitrary provider exception content.
        if "proposed_source" in result:
            result["proposal_returned"] = bool(result.pop("proposed_source"))
        print(json.dumps(result, ensure_ascii=True))
        return result.get("status") == "complete" and bool(result.get("serving_model")) and bool(
            result.get("observations") or result.get("review")
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env", type=Path, required=True)
    parser.add_argument("--confirm-free", action="store_true", help="Confirm free tier, disabled paid billing, and available quota in AI Studio.")
    parser.add_argument("--topic", choices=("architecture", "dependency updates", "change impact", "source review"),
                        default="architecture")
    args = parser.parse_args()
    env = dotenv_values(args.env)
    config.GEMINI_API_KEY = env.get("GEMINI_API_KEY") or ""
    config.GEMINI_MODEL = env.get("GEMINI_MODEL") or config.GEMINI_MODEL
    config.GEMINI_FALLBACK_MODEL = env.get("GEMINI_FALLBACK_MODEL") or config.GEMINI_FALLBACK_MODEL
    if not config.GEMINI_API_KEY:
        parser.error("No configured Gemini API key was found.")
    try:
        model_discovery()
    except Exception as error:
        failure = error if isinstance(error, gemini.GeminiError) else gemini.provider_error(error)
        print("Gemini discovery incomplete:", failure.code, failure.upstream_status)
        return 1
    if not args.confirm_free:
        print("Model discovery only. Check current quotas and billing in AI Studio before requesting generation.")
        return 0
    with TemporaryDirectory(prefix="impacttrace-hybrid-") as folder:
        return 0 if app_probe(folder, args.topic) else 1


if __name__ == "__main__":
    raise SystemExit(main())
