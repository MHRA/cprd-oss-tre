
from fastapi import HTTPException, status

from models.schemas.workspace import AuthProvider
from resources import strings
from services.aad_authentication import AzureADAuthorization
from services.access_service import AccessService, AuthConfigValidationError


def extract_auth_information(workspace_creation_properties: dict) -> dict:
    access_service = get_access_service('AAD')
    try:
        return access_service.extract_workspace_auth_information(workspace_creation_properties)
    except AuthConfigValidationError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


def get_access_service(provider: str = AuthProvider.AAD) -> AccessService:
    if provider == AuthProvider.AAD:
        return AzureADAuthorization()
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=strings.INVALID_AUTH_PROVIDER)


get_current_tre_user = AzureADAuthorization(require_one_of_roles=['TREUser'])


get_current_admin_user = AzureADAuthorization(require_one_of_roles=['TREAdmin'])


get_current_tre_user_or_tre_admin = AzureADAuthorization(require_one_of_roles=['TREUser', 'TREAdmin'])


get_current_workspace_owner_user = AzureADAuthorization(require_one_of_roles=['WorkspaceOwner'])


get_current_workspace_researcher_user = AzureADAuthorization(require_one_of_roles=['WorkspaceResearcher'])


get_current_airlock_manager_user = AzureADAuthorization(require_one_of_roles=['AirlockManager'])


get_current_workspace_owner_or_researcher_user = AzureADAuthorization(require_one_of_roles=['WorkspaceOwner', 'WorkspaceResearcher'])


get_current_workspace_owner_or_airlock_manager = AzureADAuthorization(require_one_of_roles=['WorkspaceOwner', 'AirlockManager'])


get_current_workspace_owner_or_researcher_user_or_airlock_manager = AzureADAuthorization(require_one_of_roles=['WorkspaceOwner', 'WorkspaceResearcher', 'AirlockManager'])


get_current_workspace_owner_or_researcher_user_or_tre_admin = AzureADAuthorization(require_one_of_roles=["TREAdmin", "WorkspaceOwner", "WorkspaceResearcher"])


get_current_workspace_owner_or_researcher_user_or_airlock_manager_or_tre_admin = AzureADAuthorization(require_one_of_roles=["TREAdmin", "WorkspaceOwner", "WorkspaceResearcher", "AirlockManager"])

# Workspace-scoped access: a member of the workspace in the request path (owner, researcher or airlock manager,
# proven by a token for that workspace's app registration), or a TRE admin. A TRE-wide TREUser token is not enough.
# Routes using it must take the workspace as a `workspace_id` path parameter and sit on a router without a
# broader router-level role check.
get_current_workspace_member_or_tre_admin = get_current_workspace_owner_or_researcher_user_or_airlock_manager_or_tre_admin

WORKSPACE_ACCESS_ROLES = ("WorkspaceOwner", "WorkspaceResearcher", "AirlockManager", "TREAdmin")


def get_workspace_roles(user) -> set:
    """
    The caller's roles on the workspace in the request path, from a user returned by
    get_current_workspace_member_or_tre_admin: any of WorkspaceOwner, WorkspaceResearcher,
    AirlockManager and TREAdmin.
    """
    return {role for role in user.roles if role in WORKSPACE_ACCESS_ROLES}


get_current_workspace_owner_or_tre_admin = AzureADAuthorization(require_one_of_roles=["TREAdmin", "WorkspaceOwner"])

get_current_workspace_owner_or_tre_user_or_tre_admin = AzureADAuthorization(require_one_of_roles=['TREAdmin', 'TREUser', 'WorkspaceOwner'])
