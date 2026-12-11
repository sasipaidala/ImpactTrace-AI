"""Classify transport errors without exposing provider request details."""

import socket
import ssl
from urllib.error import URLError

from httpx import TimeoutException


def failure_kind(error):
    # libpq reports connection failures as text even when no SQLSTATE is available.
    failure = getattr(error, "orig", None) or error
    if isinstance(failure, URLError):
        failure = failure.reason
    chain = [failure]
    while (cause := getattr(chain[-1], "__cause__", None)) is not None and all(cause is not item for item in chain):
        chain.append(cause)
    message = " ".join(str(item).lower() for item in chain)
    if any(isinstance(item, socket.gaierror) for item in chain) or any(term in message for term in (
        "getaddrinfo", "resolve host", "translate host", "name or service not known", "11001", "11002",
    )):
        return "dns"
    if any(isinstance(item, (TimeoutError, TimeoutException)) for item in chain) or any(term in message for term in (
        "timed out", "timeout expired",
    )):
        return "timeout"
    if any(isinstance(item, ssl.SSLError) for item in chain) or any(term in message for term in (
        "certificate verify failed", "ssl error", "sslmode", "server does not support ssl",
    )):
        return "tls"
    state = getattr(failure, "sqlstate", None)
    if (isinstance(state, str) and state.startswith("28")) or "password authentication failed" in message:
        return "authentication"
    if state == "42501" or "permission denied" in message:
        return "authorization"
    if state == "53300" or "too many connections" in message:
        return "capacity"
    return "connection"
