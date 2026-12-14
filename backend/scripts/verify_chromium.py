"""Run each Playwright spec against a fresh loopback preview and SQLite database."""

import argparse
import os
import socket
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.request import urlopen


BACKEND = Path(__file__).resolve().parents[1]
FRONTEND = BACKEND.parent / "frontend"


@contextmanager
def preview(registration):
    with TemporaryDirectory(prefix="impacttrace-browser-") as directory:
        with socket.socket() as port_probe:
            port_probe.bind(("127.0.0.1", 0))
            port = str(port_probe.getsockname()[1])
        origin = f"http://127.0.0.1:{port}"
        database = (Path(directory) / "browser.db").as_posix()
        environment = dict(
            os.environ, APP_ENV="development", ALLOWED_ORIGINS=origin, DATABASE_URL=f"sqlite:///{database}",
            DIRECT_DATABASE_URL="", ENABLE_AI="false", ENABLE_DEMO_MODE="true", GITHUB_TOKEN="",
            GEMINI_API_KEY="", JWT_SECRET_KEY="", PAGES_PROXY_SECRET="", REGISTRATION_MODE=registration, EMAIL_VERIFICATION="local-off",
        )
        with (Path(directory) / "server.log").open("w", encoding="utf-8") as log:
            server = subprocess.Popen(
                [sys.executable, "-m", "scripts.verify_chromium", "--serve-preview", port],
                cwd=BACKEND, env=environment, stdin=subprocess.PIPE, stdout=log, stderr=log,
            )
            try:
                for _ in range(100):
                    if server.poll() is not None:
                        break
                    try:
                        with urlopen(f"{origin}/ready", timeout=1):
                            break
                    except OSError:
                        time.sleep(.2)
                else:
                    raise RuntimeError("Preview readiness timed out.")
                if server.poll() is not None:
                    raise RuntimeError((Path(directory) / "server.log").read_text(encoding="utf-8"))
                yield origin
            finally:
                server.stdin.close()
                if server.poll() is None:
                    try:
                        server.wait(timeout=8)
                    except subprocess.TimeoutExpired:
                        server.kill()
                        server.wait()


def run_spec(spec):
    with preview("open") as origin:
        result = subprocess.run(
            ["node", "node_modules/@playwright/test/cli.js", "test", spec.name, "--workers=1", "--reporter=list",
             f"--output=test-results/{spec.stem}"],
            cwd=FRONTEND, env=dict(os.environ, IMPACTTRACE_E2E_URL=origin),
            capture_output=True, encoding="utf-8", errors="replace", timeout=360,
        )
    return result


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser()
    parser.add_argument("--release", action="store_true", help="Smoke test the Pages build with registration disabled")
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--serve-preview", type=int, help=argparse.SUPPRESS)
    options = parser.parse_args()
    if options.serve_preview:
        from uvicorn import Config, Server

        server = Server(Config("app.preview:app", host="127.0.0.1", port=options.serve_preview,
                               access_log=False, proxy_headers=False))

        def stop_with_parent():
            sys.stdin.buffer.read(1)
            server.should_exit = True

        Thread(target=stop_with_parent, daemon=True).start()
        server.run()
        return 0
    if options.release:
        with preview("disabled") as origin:
            return subprocess.run(["node", "tests/restricted-release.mjs", origin], cwd=FRONTEND, timeout=90).returncode
    specs = sorted((FRONTEND / "e2e").glob("*.spec.mjs"))
    with ThreadPoolExecutor(max_workers=options.workers) as pool:
        failures = 0
        for spec, result in zip(specs, pool.map(run_spec, specs)):
            print(f"\n{spec.name}\n{result.stdout}{result.stderr}", flush=True)
            failures += bool(result.returncode)
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
