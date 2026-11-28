"""Safe shared errors for upstream AI requests."""
import httpx


class UpstreamError(Exception):
    """Provider failure. Messages belong in server diagnostics, never public responses."""


def _error_code(response: httpx.Response) -> str:
    try:
        return str(response.json().get("error", {}).get("code", "UNKNOWN"))
    except (ValueError, AttributeError):
        return "UNKNOWN"
