from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from backend.app.api.auth import AuthenticatedAdmin
from backend.app.api.routes import mcp as mcp_route
from backend.app.mcp_server import server
from backend.app.schemas.extract import RecipeImportRecord
from backend.main import app


SITE = "https://moonbites.example"
METADATA_URL = f"{SITE}/.well-known/oauth-protected-resource/api/mcp"
HEADERS = {
    "Accept": "application/json, text/event-stream",
    "Authorization": "Bearer admin-token",
    # The server must not reject its public hostname as DNS rebinding.
    "Host": "moonbites.example",
}


@pytest.fixture
def client():
    settings = SimpleNamespace(
        public_site_url=f"{SITE}/", supabase_url="https://project.supabase.co"
    )
    with patch.object(mcp_route, "get_settings", return_value=settings):
        yield TestClient(app)


@pytest.fixture
def signed_in():
    def authenticate(authorization):
        token = authorization.removeprefix("Bearer ")
        return AuthenticatedAdmin(email="admin@example.com", access_token=token)

    with patch.object(mcp_route, "require_admin_user", side_effect=authenticate):
        yield


def _rpc(method: str, params: dict | None = None) -> dict:
    return {"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}


def _record(**overrides) -> RecipeImportRecord:
    return RecipeImportRecord(
        id="r1",
        submitted_url="https://blog.example/bread",
        final_url="https://blog.example/bread",
        page_title="Bread",
        recipes_json=[{"name": "Bread", "ingredients": ["flour"], "instructions": ["Bake."]}],
        created_at=datetime(2026, 3, 1, tzinfo=timezone.utc),
        **overrides,
    )


def test_missing_token_gets_a_401_that_points_to_sign_in(client):
    response = client.post("/api/mcp", json=_rpc("tools/list"))

    assert response.status_code == 401
    assert f'resource_metadata="{METADATA_URL}"' in response.headers["www-authenticate"]


def test_signed_in_non_admin_is_refused_before_any_tool_runs(client):
    denied = HTTPException(status_code=403, detail="Admin access required")
    with (
        patch.object(mcp_route, "require_admin_user", side_effect=denied),
        patch.object(server, "handle_http_request") as handle,
    ):
        response = client.post("/api/mcp", json=_rpc("tools/list"), headers=HEADERS)

    assert response.status_code == 403
    handle.assert_not_called()


@pytest.mark.parametrize("suffix", ["", "/api/mcp"])
def test_metadata_names_this_server_and_supabase(client, suffix):
    body = client.get(f"/.well-known/oauth-protected-resource{suffix}").json()

    assert body["resource"] == f"{SITE}/api/mcp"
    assert body["authorization_servers"] == ["https://project.supabase.co/auth/v1"]


def test_admin_can_list_tools_without_a_session(client, signed_in):
    response = client.post("/api/mcp", json=_rpc("tools/list"), headers=HEADERS)

    assert response.status_code == 200
    names = {tool["name"] for tool in response.json()["result"]["tools"]}
    assert {"get_recipe", "add_recipe", "set_recipe_variant"} <= names


def test_writes_run_as_the_calling_admin(client, signed_in):
    with (
        patch.object(server, "get_recipe_import", return_value=_record()),
        patch.object(
            server, "toggle_favorite", return_value=_record(is_favorite=True)
        ) as toggle,
    ):
        for token in ("first", "second"):
            response = client.post(
                "/api/mcp",
                json=_rpc(
                    "tools/call",
                    {
                        "name": "set_favorite",
                        "arguments": {"recipe_id": "r1", "favorite": True},
                    },
                ),
                headers={**HEADERS, "Authorization": f"Bearer {token}"},
            )
            assert response.json()["result"]["isError"] is False

    assert [call.kwargs["access_token"] for call in toggle.call_args_list] == [
        "first",
        "second",
    ]
    assert server._access_token.get() is None


def _update_details(client, **arguments) -> dict:
    response = client.post(
        "/api/mcp",
        json=_rpc(
            "tools/call",
            {
                "name": "update_recipe_details",
                "arguments": {"recipe_id": "r1", **arguments},
            },
        ),
        headers=HEADERS,
    )
    return response.json()["result"]


def test_cuisine_edit_leaves_title_and_servings_alone(client, signed_in):
    with (
        patch.object(server, "get_recipe_import", return_value=_record()),
        patch.object(
            server, "update_recipe_cuisines", return_value=_record()
        ) as cuisines,
        patch.object(server, "update_recipe_metadata") as metadata,
    ):
        assert _update_details(client, cuisines=["Filipino"])["isError"] is False

    cuisines.assert_called_once_with("r1", ["Filipino"], access_token="admin-token")
    metadata.assert_not_called()


def test_detail_edit_without_cuisines_leaves_them_alone(client, signed_in):
    with (
        patch.object(server, "get_recipe_import", return_value=_record()),
        patch.object(server, "update_recipe_cuisines") as cuisines,
        patch.object(
            server, "update_recipe_metadata", return_value=_record()
        ) as metadata,
    ):
        assert _update_details(client, title="Loaf")["isError"] is False

    cuisines.assert_not_called()
    metadata.assert_called_once()


def test_event_streams_are_not_offered(client, signed_in):
    assert client.get("/api/mcp", headers=HEADERS).status_code == 405


def test_pasted_page_text_may_exceed_the_app_body_limit(client, signed_in):
    text = "flour " * 20_000
    body = _rpc("tools/call", {"name": "nope", "arguments": {"page_text": text}})

    assert client.post("/api/mcp", json=body, headers=HEADERS).status_code == 200
    assert client.post("/api/extract", json=body).status_code == 413


def test_vercel_routes_every_public_path_to_the_backend():
    config = json.loads((Path(__file__).resolve().parents[3] / "vercel.json").read_text())
    rewrites = {item["source"]: item["destination"] for item in config["rewrites"]}

    for path in (
        mcp_route.MCP_PATH,
        mcp_route.METADATA_PATH,
        mcp_route.METADATA_PATH + mcp_route.MCP_PATH,
    ):
        assert rewrites[path] == f"/_/backend{path}"
