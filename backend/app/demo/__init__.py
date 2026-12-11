from pathlib import Path

ROOT = Path(__file__).parent
COMMIT = "8c3c67f0a120496ea966cfc75dd418796b2778d26"
PREVIOUS = "16fdaf1669f7417f9ae0a0fe72b46a2265a45e58"


def sources():
    return {file.relative_to(ROOT / "project").as_posix(): file.read_text(encoding="utf-8")
            for file in (ROOT / "project").rglob("*.py")}


def logs():
    return (ROOT / "checkout.log").read_text(encoding="utf-8")


def history():
    return [
        {"sha": COMMIT, "message": "Accept fractional discounts in checkout",
         "timestamp": "2026-12-10T08:30:00+00:00", "files": ["store/pricing.py", "store/services.py"]},
        {"sha": PREVIOUS, "message": "Add checkout request logging",
         "timestamp": "2026-12-09T15:50:00+00:00", "files": ["store/api.py"]},
    ]
