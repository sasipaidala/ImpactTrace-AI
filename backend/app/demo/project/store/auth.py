from .validation import nonempty


def verify_session(session_id: str) -> str:
    """Fixture validation for source analysis."""
    if not nonempty(session_id):
        raise ValueError("A session ID is required")
    return session_id
