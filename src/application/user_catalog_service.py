import re
from typing import Protocol

from src.application.ports.user_repository import UserRepository
from src.domain.user import (
    PERMISSION_VALUES,
    PERMISSIONS,
    Permission,
    PermissionDefinition,
    RoleDefinition,
    UserStatus,
)

CATALOG_NAME_PATTERN = re.compile(r"^[a-z][a-z0-9:_-]{1,63}$")


class UserCatalogAuthorization(Protocol):
    def is_super_admin(self, telegram_id: int) -> bool: ...

    def require_permission(self, telegram_id: int, permission: Permission) -> None: ...

    def require_user_list_access(self, actor_telegram_id: int, status: UserStatus) -> None: ...

    def require_user_role_assignment_access(self, actor_telegram_id: int) -> None: ...


class UserCatalogService:
    def __init__(
        self,
        repository: UserRepository,
        authorization: UserCatalogAuthorization,
    ) -> None:
        self.repository = repository
        self.authorization = authorization

    def require_role_manager(
        self,
        actor_telegram_id: int,
        menu_permission: Permission = PERMISSIONS.MENU_ROLES,
        detail_permission: Permission | None = None,
        input_permission: Permission | None = None,
    ) -> None:
        self.authorization.require_permission(actor_telegram_id, PERMISSIONS.MENU_ADMIN_PANEL)
        self.authorization.require_permission(actor_telegram_id, menu_permission)
        if detail_permission:
            self.authorization.require_permission(actor_telegram_id, detail_permission)
        if input_permission:
            self.authorization.require_permission(actor_telegram_id, input_permission)
        self.authorization.require_permission(actor_telegram_id, PERMISSIONS.ROLES_MANAGE)
        if not self.authorization.is_super_admin(actor_telegram_id):
            raise PermissionError(
                "Only the configured super administrator can manage roles and permissions."
            )

    def list_roles(
        self,
        actor_telegram_id: int,
        menu_permission: Permission = PERMISSIONS.MENU_ROLES,
    ) -> list[RoleDefinition]:
        if menu_permission not in (PERMISSIONS.MENU_ROLES, PERMISSIONS.MENU_USERS):
            raise ValueError("Invalid role catalog access.")
        self.require_role_manager(actor_telegram_id, menu_permission)
        if menu_permission == PERMISSIONS.MENU_USERS:
            self.authorization.require_user_list_access(actor_telegram_id, "verified")
            self.authorization.require_user_role_assignment_access(actor_telegram_id)
        return self.repository.list_roles()

    def find_role(
        self,
        actor_telegram_id: int,
        role_id: int,
        menu_permission: Permission = PERMISSIONS.MENU_ROLES,
    ) -> RoleDefinition | None:
        if menu_permission not in (
            PERMISSIONS.MENU_ROLES,
            PERMISSIONS.MENU_USERS,
            PERMISSIONS.MENU_ROLE_DETAIL,
        ):
            raise ValueError("Invalid role catalog access.")
        self.require_role_manager(
            actor_telegram_id,
            PERMISSIONS.MENU_ROLES
            if menu_permission == PERMISSIONS.MENU_ROLE_DETAIL
            else menu_permission,
            PERMISSIONS.MENU_ROLE_DETAIL
            if menu_permission == PERMISSIONS.MENU_ROLE_DETAIL
            else None,
        )
        if menu_permission == PERMISSIONS.MENU_USERS:
            self.authorization.require_user_list_access(actor_telegram_id, "verified")
            self.authorization.require_user_role_assignment_access(actor_telegram_id)
        return self.repository.find_role_by_id(role_id)

    def create_role(self, actor_telegram_id: int, name: str, description: str) -> RoleDefinition:
        self.require_role_manager(
            actor_telegram_id,
            PERMISSIONS.MENU_ROLES,
            None,
            PERMISSIONS.MENU_ROLE_INPUT,
        )
        normalized_name = self.validate_catalog_name(name, "role")
        normalized_description = self.validate_description(description)
        return self.repository.create_role(normalized_name, normalized_description)

    def update_role(
        self, actor_telegram_id: int, role_id: int, name: str, description: str
    ) -> RoleDefinition:
        self.require_role_manager(
            actor_telegram_id,
            PERMISSIONS.MENU_ROLES,
            PERMISSIONS.MENU_ROLE_DETAIL,
            PERMISSIONS.MENU_ROLE_INPUT,
        )
        current = self.repository.find_role_by_id(role_id)
        if not current:
            raise ValueError("Role not found.")
        if current.name in ("super_admin", "users"):
            raise ValueError(f"The {current.name} role cannot be renamed or edited.")
        if self.repository.count_role_assignments(role_id) > 0 and current.name != name.strip():
            raise ValueError("Assigned roles cannot be renamed while users have them.")
        normalized_name = self.validate_catalog_name(name, "role")
        normalized_description = self.validate_description(description)
        return self.repository.update_role(role_id, normalized_name, normalized_description)

    def delete_role(self, actor_telegram_id: int, role_id: int) -> None:
        self.require_role_manager(
            actor_telegram_id,
            PERMISSIONS.MENU_ROLES,
            PERMISSIONS.MENU_ROLE_DETAIL,
            PERMISSIONS.MENU_ROLE_INPUT,
        )
        role = self.repository.find_role_by_id(role_id)
        if not role:
            raise ValueError("Role not found.")
        if role.name in ("super_admin", "users"):
            raise ValueError(f"The {role.name} role cannot be deleted.")
        if self.repository.count_role_assignments(role_id) > 0:
            raise ValueError("Remove this role from all users before deleting it.")
        if not self.repository.delete_role(role_id):
            raise ValueError("Role could not be deleted.")

    def count_role_members(
        self,
        actor_telegram_id: int,
        role_id: int,
        menu_permission: Permission = PERMISSIONS.MENU_ROLES,
    ) -> int:
        if menu_permission not in (
            PERMISSIONS.MENU_ROLES,
            PERMISSIONS.MENU_USERS,
            PERMISSIONS.MENU_ROLE_DETAIL,
        ):
            raise ValueError("Invalid role catalog access.")
        self.require_role_manager(
            actor_telegram_id,
            PERMISSIONS.MENU_ROLES
            if menu_permission == PERMISSIONS.MENU_ROLE_DETAIL
            else menu_permission,
            PERMISSIONS.MENU_ROLE_DETAIL
            if menu_permission == PERMISSIONS.MENU_ROLE_DETAIL
            else None,
        )
        if menu_permission == PERMISSIONS.MENU_USERS:
            self.authorization.require_user_list_access(actor_telegram_id, "verified")
            self.authorization.require_user_role_assignment_access(actor_telegram_id)
        return self.repository.count_role_members(role_id)

    def _resolve_permission_catalog_access(
        self, menu_permission: Permission
    ) -> tuple[Permission, Permission | None]:
        allowed = (
            PERMISSIONS.MENU_ROLES,
            PERMISSIONS.MENU_PERMISSIONS,
            PERMISSIONS.MENU_USERS,
            PERMISSIONS.MENU_ROLE_DETAIL,
            PERMISSIONS.MENU_PERMISSION_DETAIL,
        )
        if menu_permission not in allowed:
            raise ValueError("Invalid permission catalog access.")
        is_detail = menu_permission in (
            PERMISSIONS.MENU_ROLE_DETAIL,
            PERMISSIONS.MENU_PERMISSION_DETAIL,
        )
        if menu_permission == PERMISSIONS.MENU_ROLE_DETAIL:
            parent = PERMISSIONS.MENU_ROLES
        elif menu_permission == PERMISSIONS.MENU_PERMISSION_DETAIL:
            parent = PERMISSIONS.MENU_PERMISSIONS
        else:
            parent = menu_permission
        return parent, (menu_permission if is_detail else None)

    def list_permissions(
        self,
        actor_telegram_id: int,
        menu_permission: Permission = PERMISSIONS.MENU_PERMISSIONS,
    ) -> list[PermissionDefinition]:
        parent, detail = self._resolve_permission_catalog_access(menu_permission)
        self.require_role_manager(actor_telegram_id, parent, detail)
        if menu_permission == PERMISSIONS.MENU_USERS:
            self.authorization.require_user_list_access(actor_telegram_id, "verified")
            self.authorization.require_user_role_assignment_access(actor_telegram_id)
        return self.repository.list_permissions()

    def find_permission(
        self,
        actor_telegram_id: int,
        permission_id: int,
        menu_permission: Permission = PERMISSIONS.MENU_PERMISSIONS,
    ) -> PermissionDefinition | None:
        parent, detail = self._resolve_permission_catalog_access(menu_permission)
        self.require_role_manager(actor_telegram_id, parent, detail)
        if menu_permission == PERMISSIONS.MENU_USERS:
            self.authorization.require_user_list_access(actor_telegram_id, "verified")
            self.authorization.require_user_role_assignment_access(actor_telegram_id)
        return self.repository.find_permission_by_id(permission_id)

    def create_permission(
        self, actor_telegram_id: int, name: str, description: str
    ) -> PermissionDefinition:
        self.require_role_manager(
            actor_telegram_id,
            PERMISSIONS.MENU_PERMISSIONS,
            None,
            PERMISSIONS.MENU_PERMISSION_INPUT,
        )
        normalized_name = self.validate_catalog_name(name, "permission")
        normalized_description = self.validate_description(description)
        return self.repository.create_permission(normalized_name, normalized_description)

    def update_permission(
        self, actor_telegram_id: int, permission_id: int, name: str, description: str
    ) -> PermissionDefinition:
        self.require_role_manager(
            actor_telegram_id,
            PERMISSIONS.MENU_PERMISSIONS,
            PERMISSIONS.MENU_PERMISSION_DETAIL,
            PERMISSIONS.MENU_PERMISSION_INPUT,
        )
        current = self.repository.find_permission_by_id(permission_id)
        if not current:
            raise ValueError("Permission not found.")
        if current.name in PERMISSION_VALUES:
            raise ValueError("Built-in permissions cannot be renamed or edited.")
        normalized_name = self.validate_catalog_name(name, "permission")
        normalized_description = self.validate_description(description)
        return self.repository.update_permission(
            permission_id, normalized_name, normalized_description
        )

    def delete_permission(self, actor_telegram_id: int, permission_id: int) -> None:
        self.require_role_manager(
            actor_telegram_id,
            PERMISSIONS.MENU_PERMISSIONS,
            PERMISSIONS.MENU_PERMISSION_DETAIL,
            PERMISSIONS.MENU_PERMISSION_INPUT,
        )
        permission = self.repository.find_permission_by_id(permission_id)
        if not permission:
            raise ValueError("Permission not found.")
        if permission.name in PERMISSION_VALUES:
            raise ValueError("Built-in permissions cannot be deleted.")
        if not self.repository.delete_permission(permission_id):
            raise ValueError("Permission could not be deleted.")

    def set_role_permission_by_id(
        self,
        actor_telegram_id: int,
        role_id: int,
        permission_id: int,
        enabled: bool,
    ) -> None:
        self.require_role_manager(
            actor_telegram_id, PERMISSIONS.MENU_ROLES, PERMISSIONS.MENU_ROLE_DETAIL
        )
        role = self.repository.find_role_by_id(role_id)
        if not role:
            raise ValueError("Role not found.")
        if role.name in ("super_admin", "users"):
            raise ValueError(f"The {role.name} role permissions cannot be changed.")
        permission = self.repository.find_permission_by_id(permission_id)
        if not permission:
            raise ValueError("Permission not found.")
        if permission.name == PERMISSIONS.ROLES_MANAGE and enabled:
            raise ValueError("Role management is restricted to the configured super administrator.")
        self.repository.set_role_permission_by_id(role_id, permission_id, enabled)

    def assign_role(self, actor_telegram_id: int, target_telegram_id: int, role_id: int) -> None:
        self.require_role_manager(actor_telegram_id, PERMISSIONS.MENU_USERS)
        self.authorization.require_user_list_access(actor_telegram_id, "verified")
        self.authorization.require_user_role_assignment_access(actor_telegram_id)
        self.authorization.require_permission(actor_telegram_id, PERMISSIONS.VERIFICATION_READ)
        role = self.repository.find_role_by_id(role_id)
        if not role:
            raise ValueError("Role not found.")
        if role.name == "super_admin":
            raise ValueError("The super_admin role is assigned only through configured bootstrap.")
        if role.name == "users":
            raise ValueError(
                "The default users role is assigned automatically during registration."
            )
        if self.authorization.is_super_admin(target_telegram_id) or (
            actor_telegram_id == target_telegram_id
        ):
            raise ValueError(
                "The configured super administrator cannot change this role assignment."
            )
        target = self.repository.find_by_telegram_id(target_telegram_id)
        if target is None or target.status != "verified":
            raise ValueError("Only verified accounts can receive a role.")
        current_roles = self.repository.list_user_roles(target_telegram_id)
        enabled = role_id not in current_roles
        admin_related_permissions = {
            PERMISSIONS.VERIFICATION_READ,
            PERMISSIONS.VERIFICATION_VERIFY,
            PERMISSIONS.VERIFICATION_REJECT,
            PERMISSIONS.USERS_BLOCK,
            PERMISSIONS.MENU_USERS,
        }
        if (
            enabled
            and any(permission in admin_related_permissions for permission in role.permissions)
            and PERMISSIONS.VERIFICATION_READ not in role.permissions
        ):
            raise ValueError("Assign a role with Admin Panel access before assigning this role.")
        self.repository.set_user_role(target_telegram_id, role_id, enabled)
        if enabled:
            for previous_role_id in current_roles:
                previous_role = self.repository.find_role_by_id(previous_role_id)
                if previous_role and previous_role.name != "users":
                    self.repository.add_role_audit_entry(
                        actor_telegram_id,
                        target_telegram_id,
                        "role_revoke",
                        previous_role.name,
                    )
        self.repository.add_role_audit_entry(
            actor_telegram_id,
            target_telegram_id,
            "role_grant" if enabled else "role_revoke",
            role.name,
        )

    def list_assigned_roles(self, actor_telegram_id: int, target_telegram_id: int) -> list[int]:
        self.require_role_manager(actor_telegram_id, PERMISSIONS.MENU_USERS)
        self.authorization.require_user_list_access(actor_telegram_id, "verified")
        self.authorization.require_user_role_assignment_access(actor_telegram_id)
        self.authorization.require_permission(actor_telegram_id, PERMISSIONS.VERIFICATION_READ)
        return self.repository.list_user_roles(target_telegram_id)

    def validate_catalog_name(self, value: str, label: str) -> str:
        normalized = value.strip()
        if not CATALOG_NAME_PATTERN.match(normalized):
            raise ValueError(
                f"Invalid {label} name. Use 2-64 lowercase letters, digits, :, _ or -."
            )
        return normalized

    def validate_description(self, value: str) -> str:
        normalized = value.strip()
        if not normalized or len(normalized) > 200:
            raise ValueError("Description must contain between 1 and 200 characters.")
        return normalized
