"""
F3: data move and data usage routes for one workspace only accept members of that workspace
(owner, researcher, airlock manager, from a token for the workspace's app registration) or a TRE admin.
A TRE-wide TREUser token is no longer enough.

These tests run the real AzureADAuthorization dependency, with token decoding faked.
"""
import pytest
from fastapi import status
from mock import AsyncMock, patch

from services.authentication import get_workspace_roles
from tests_ma.test_api.conftest import (
    create_admin_user, create_non_admin_user, create_workspace_owner_user,
    create_workspace_researcher_user, create_workspace_airlock_manager_user,
)

pytestmark = pytest.mark.asyncio

WORKSPACE_ID = "6a489e5d-18db-453b-9c26-b790cae77674"
PROTOCOL_ID = "26-999999e"
AUTH_HEADER = {"Authorization": "Bearer test-token"}

ROUTES = [
    f"/api/workspaces/{WORKSPACE_ID}/data_move/transactions",
    f"/api/workspaces/{WORKSPACE_ID}/{PROTOCOL_ID}/data_move/status",
    f"/api/data_usage/{WORKSPACE_ID}",
]


@pytest.fixture(autouse=True)
def no_dependency_overrides(app):
    app.dependency_overrides = {}
    yield
    app.dependency_overrides = {}


@pytest.fixture(autouse=True)
def backing_services():
    with patch("api.routes.data_move.WorkspaceRepository.get_workspace_type_by_id", new_callable=AsyncMock, return_value="tre-workspace-e-msl"), \
         patch("api.routes.data_move.DataMoveRepository.get_datamove_requests", new_callable=AsyncMock, return_value=[]), \
         patch("api.routes.data_move.DataMoveRepository.get_datamove_in_progress_transactions", new_callable=AsyncMock, return_value=[]), \
         patch("api.routes.data_usage.DataUsageService.get_data_usage_for_workspace", new_callable=AsyncMock, return_value={}), \
         patch("api.dependencies.database.get_db_client_from_request", new_callable=AsyncMock), \
         patch("db.repositories.base.BaseRepository._get_container", return_value=AsyncMock()):
        yield


def signed_in_as(user):
    """Fakes a valid token for the workspace app registration that carries the given user's roles."""
    return [
        patch("services.aad_authentication.AzureADAuthorization._fetch_ws_app_reg_id_from_ws_id", new_callable=AsyncMock, return_value="workspace-app-id"),
        patch("services.aad_authentication.AzureADAuthorization._decode_token", return_value={}),
        patch("services.aad_authentication.AzureADAuthorization._get_user_from_token", return_value=user),
    ]


async def call(client, route, user):
    patches = signed_in_as(user)
    for p in patches:
        p.start()
    try:
        return await client.get(route, headers=AUTH_HEADER)
    finally:
        for p in patches:
            p.stop()


@pytest.mark.parametrize("route", ROUTES)
async def test_tre_user_without_workspace_role_is_forbidden(client, route):
    response = await call(client, route, create_non_admin_user())

    assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize("user_factory", [
    create_workspace_owner_user,
    create_workspace_researcher_user,
    create_workspace_airlock_manager_user,
    create_admin_user,
])
async def test_workspace_members_and_tre_admins_are_allowed(client, route, user_factory):
    response = await call(client, route, user_factory())

    assert response.status_code == status.HTTP_200_OK


async def test_get_workspace_roles_keeps_only_workspace_access_roles():
    user = create_workspace_owner_user()
    user.roles = ["WorkspaceOwner", "AirlockManager", "AirlockManagerL3", "TREUser"]

    assert get_workspace_roles(user) == {"WorkspaceOwner", "AirlockManager"}
