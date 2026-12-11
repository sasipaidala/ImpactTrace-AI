"""Serve a built frontend and the API from one origin during local review."""

from pathlib import Path

from starlette.exceptions import HTTPException
from starlette.requests import Request
from starlette.responses import FileResponse
from starlette.staticfiles import StaticFiles

from . import config
from .main import app

if config.PRODUCTION:
    raise RuntimeError("Use app.main:app in production.")

dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if not (dist / "index.html").is_file():
    raise RuntimeError("Run npm ci and npm run build in frontend before starting the local preview.")

app.mount("/assets", StaticFiles(directory=dist / "assets"), name="frontend-assets")
preview_headers = {
    name: value.strip()
    for line in (dist / "_headers").read_text(encoding="utf-8").splitlines()
    if line.startswith("  ")
    for name, _, value in [line.strip().partition(":")]
    if name.lower() != "strict-transport-security"
}


async def frontend(request: Request):
    path = request.path_params["path"]
    if path.startswith(("api/", "assets/")):
        raise HTTPException(404, "Resource not found.")
    return FileResponse(dist / ("mark.svg" if path == "mark.svg" else "index.html"), headers=preview_headers)


app.add_route("/{path:path}", frontend, methods=["GET"])
