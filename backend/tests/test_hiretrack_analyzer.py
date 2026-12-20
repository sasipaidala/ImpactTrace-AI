"""Reduced, synthetic fixtures for HireTrack revision 5ac3dfe90214."""

from app.engines import repomind
from app.services import file_revision
from test_polyglot import bundle

FIXTURE = {
    "backend/app/main.py": """from fastapi import FastAPI
from app.routers.root import router as root
app = FastAPI()
app.include_router(root, prefix="/v1")
""",
    "backend/app/routers/root.py": """from fastapi import APIRouter
from . import applications
router = APIRouter(prefix="/service")
router.include_router(applications.router, prefix="/api")
""",
    "backend/app/routers/applications.py": """from fastapi import APIRouter
from app.models import Application
router = APIRouter(prefix="/applications")
@router.get("")
def list_applications():
    return Application()
@router.post(path="")
async def add_application():
    return Application()
@router.get("/{app_id}")
def read_application(app_id):
    return Application()
""",
    "backend/app/models.py": "class Application: pass",
    "backend/requirements.txt": 'fastapi>=0.115\nSQLAlchemy>=2.0\npsycopg[binary]==3.2.1; python_version < "3.15"\n',
    "frontend/package.json": '{"dependencies":{"next":"^15.1.4","react":"^19.0.0"}}',
    "frontend/tsconfig.json": '{"compilerOptions":{"paths":{"@/*":["./src/*"]}}}',
    "frontend/src/app/page.tsx": 'import {api} from "@/lib/api"; export default function Page(){api();return <div/>}',
    "frontend/src/lib/api.ts": 'export function api(base:string){ return fetch(base + "/v1/service/api/applications"); }',
    "outside.ts": 'import {api} from "@/lib/api"; api()',
}


def test_hiretrack_workspace_resolves_routes_imports_and_manifest_evidence():
    graph = repomind.analyze(bundle(FIXTURE))
    api = [node for node in graph["nodes"] if node["kind"] == "api"]
    assert {node["label"] for node in api} == {
        "GET /v1/service/api/applications",
        "POST /v1/service/api/applications",
        "GET /v1/service/api/applications/{app_id}",
    }
    assert all(node["httpEndpoint"] == node["label"] for node in api)
    imports = [e for e in graph["edges"] if e["kind"] == "import"]
    assert {(e["source"], e["target"], e["line"]) for e in imports} == {
        ("backend.app.main", "backend.app.routers.root", 2),
        ("backend.app.routers.root", "backend.app.routers.applications", 2),
        ("backend.app.routers.applications", "backend.app.models.Application", 2),
        ("TSX:frontend/src/app/page.tsx", "TypeScript:frontend/src/lib/api.ts", 1),
    }
    assert {(row["manifest"], row["name"]) for row in graph["packages"]} == {
        ("backend/requirements.txt", "fastapi"),
        ("backend/requirements.txt", "sqlalchemy"),
        ("backend/requirements.txt", "psycopg"),
        ("frontend/package.json", "next"),
        ("frontend/package.json", "react"),
    }
    assert next(row for row in graph["packages"] if row["name"] == "psycopg")["pinned"] is None
    assert graph["request_coverage"] == {"unsupported": 1}
    assert not any(e["kind"] == "request" for e in graph["edges"])


def test_literal_request_matches_full_path_without_matching_router_fragment():
    files = FIXTURE | {"frontend/src/check.ts": """
fetch("/v1/service/api/applications")
fetch("/applications")
"""}
    graph = repomind.analyze(bundle(files))
    assert graph["request_coverage"] == {"unsupported": 1, "matched": 1, "unmatched": 1}
    requests = [edge for edge in graph["edges"] if edge["kind"] == "request"]
    assert len(requests) == 1 and requests[0]["targetPath"] == "backend/app/routers/applications.py"


def test_dynamic_mount_does_not_claim_a_path_and_nested_aliases_affect_zip_identity():
    files = FIXTURE | {"backend/app/main.py": FIXTURE["backend/app/main.py"].replace('prefix="/v1"', "prefix=runtime_prefix")}
    assert not any(n.get("httpEndpoint") for n in repomind.analyze(bundle(files))["nodes"])
    changed = FIXTURE | {"frontend/tsconfig.json": '{"compilerOptions":{"paths":{"@/*":["./other/*"]}}}'}
    assert file_revision(bundle(FIXTURE)) != file_revision(bundle(changed))


def test_mount_before_route_registration_does_not_claim_endpoint():
    graph = repomind.analyze({"app.py": '''from fastapi import APIRouter, FastAPI
app = FastAPI()
router: APIRouter = APIRouter(prefix="/applications")
app.include_router(router)
@router.get("")
def registered_after_mount():
    pass
'''})
    assert not any(node.get("httpEndpoint") for node in graph["nodes"])
