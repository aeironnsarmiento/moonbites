"""Hosted MCP endpoint: lets an admin's Claude use the recipe tools.

Supabase Auth is the OAuth server. Claude reads the metadata below to find it,
the admin approves access on the site's /oauth/consent page, and every MCP
request then carries that admin's access token.
"""

from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from starlette.responses import Response
from starlette.types import Receive, Scope, Send

from ..auth import AuthenticatedAdmin, require_admin_user
from ...core.config import get_settings
from ...core.rate_limit import limiter


MCP_PATH = "/api/mcp"
METADATA_PATH = "/.well-known/oauth-protected-resource"

router = APIRouter(include_in_schema=False)


def _public_url(path: str) -> str:
    return f"{get_settings().public_site_url.rstrip('/')}{path}"


def require_mcp_admin(
    authorization: Optional[str] = Header(default=None),
) -> AuthenticatedAdmin:
    """The app's admin check, with the 401 header that makes Claude sign in."""
    try:
        return require_admin_user(authorization)
    except HTTPException as error:
        if error.status_code != 401:
            raise
        metadata_url = _public_url(f"{METADATA_PATH}{MCP_PATH}")
        raise HTTPException(
            status_code=401,
            detail=error.detail,
            headers={
                "WWW-Authenticate": (
                    f'Bearer resource_metadata="{metadata_url}", scope="email"'
                )
            },
        ) from error


class _McpResponse(Response):
    """Hands the raw request to the MCP server, which writes its own reply."""

    def __init__(self, access_token: str) -> None:
        super().__init__()
        self._access_token = access_token

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        # Imported on first use so ordinary site requests don't pay for it.
        from ...mcp_server.server import handle_http_request

        await handle_http_request(
            scope, receive, send, access_token=self._access_token
        )


# POST only: the server is stateless, so there is no event stream to GET and no
# session to DELETE. The MCP spec expects a 405 for those.
@router.post(MCP_PATH)
@limiter.limit("120/minute")
async def mcp_endpoint(
    request: Request,
    admin: AuthenticatedAdmin = Depends(require_mcp_admin),
) -> Response:
    return _McpResponse(admin.access_token)


@router.get(METADATA_PATH)
@router.get(f"{METADATA_PATH}{MCP_PATH}")
async def protected_resource_metadata() -> dict[str, object]:
    supabase_url = get_settings().supabase_url
    if not supabase_url:
        raise HTTPException(status_code=503, detail="Supabase Auth is not configured")

    return {
        "resource": _public_url(MCP_PATH),
        "resource_name": "Moonbites",
        "authorization_servers": [f"{supabase_url.rstrip('/')}/auth/v1"],
        "scopes_supported": ["email"],
        "bearer_methods_supported": ["header"],
    }
