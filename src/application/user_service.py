from zoneinfo import ZoneInfo, available_timezones

from src.application.ports.user_repository import UserRepository
from src.application.user_access_service import UserAccessService
from src.application.user_catalog_service import UserCatalogService
from src.domain.user import (
    PERMISSIONS,
    Language,
    ModerationAction,
    Permission,
    PermissionDefinition,
    RoleDefinition,
    User,
)

MODERATION_PERMISSION: dict[ModerationAction, str] = {
    "verify": PERMISSIONS.VERIFICATION_VERIFY,
    "reject": PERMISSIONS.VERIFICATION_REJECT,
    "unverify": PERMISSIONS.VERIFICATION_VERIFY,
    "block": PERMISSIONS.USERS_BLOCK,
    "unblock": PERMISSIONS.USERS_BLOCK,
    "delete_request": PERMISSIONS.VERIFICATION_REJECT,
}

EXPECTED_STATUS = {
    "verify": "pending",
    "reject": "pending",
    "unverify": "verified",
    "unblock": "blocked",
    "delete_request": "pending",
}

NEXT_STATUS = {
    "verify": "verified",
    "reject": "rejected",
    "unverify": "pending",
    "block": "blocked",
    "unblock": "pending",
}


class UserService(UserAccessService):
    def __init__(self, repository: UserRepository, super_admin_telegram_id: int) -> None:
        super().__init__(repository, super_admin_telegram_id)
        self.catalog = UserCatalogService(repository, self)

    def register(
        self,
        telegram_id: int,
        username: str | None,
        first_name: str,
        last_name: str | None,
    ) -> User:
        if telegram_id == self.super_admin_telegram_id:
            return self.repository.bootstrap_super_admin(
                telegram_id, username, first_name, last_name
            )
        return self.repository.register(telegram_id, username, first_name, last_name)

    def find_by_telegram_id(self, telegram_id: int) -> User | None:
        return self.repository.find_by_telegram_id(telegram_id)

    def has_pending_verification_request(self, telegram_id: int) -> bool:
        return self.repository.has_pending_verification_request(telegram_id)

    def list_verification_reviewers(self) -> list[int]:
        users = self.repository.list_users_with_permissions(
            [
                PERMISSIONS.VERIFICATION_VERIFY,
                PERMISSIONS.VERIFICATION_REJECT,
                PERMISSIONS.USERS_BLOCK,
            ]
        )
        return [
            user.telegram_id
            for user in users
            if self.can_access_user_list(user.telegram_id, "pending")
            and self.can_access_user_detail(user.telegram_id)
        ]

    def get_time_zone(self, telegram_id: int) -> str:
        return self.repository.get_time_zone(telegram_id)

    def set_time_zone(self, actor_telegram_id: int, time_zone: str) -> str:
        if not self.has_verified_access(actor_telegram_id):
            raise PermissionError("Only verified users can change settings.")
        self.require_permission(actor_telegram_id, PERMISSIONS.MENU_SETTINGS_PANEL)
        self.require_permission(actor_telegram_id, PERMISSIONS.MENU_TIMEZONE)
        try:
            if time_zone not in available_timezones():
                raise ValueError("Unsupported time zone.")
            ZoneInfo(time_zone)
        except Exception as error:
            raise ValueError("Invalid time zone.") from error
        self.repository.set_time_zone(actor_telegram_id, time_zone)
        return time_zone

    def set_language(self, actor_telegram_id: int, language: str) -> Language:
        if not self.has_verified_access(actor_telegram_id):
            raise PermissionError("Only verified users can change settings.")
        self.require_permission(actor_telegram_id, PERMISSIONS.MENU_SETTINGS_PANEL)
        self.require_permission(actor_telegram_id, PERMISSIONS.MENU_LANGUAGE)
        if language not in ("id", "en"):
            raise ValueError("Unsupported language.")
        self.repository.set_language(actor_telegram_id, language)  # type: ignore[arg-type]
        return language  # type: ignore[return-value]

    def list_roles(
        self,
        actor_telegram_id: int,
        menu_permission: Permission = PERMISSIONS.MENU_ROLES,
    ) -> list[RoleDefinition]:
        return self.catalog.list_roles(actor_telegram_id, menu_permission)

    def find_role(
        self,
        actor_telegram_id: int,
        role_id: int,
        menu_permission: Permission = PERMISSIONS.MENU_ROLES,
    ) -> RoleDefinition | None:
        return self.catalog.find_role(actor_telegram_id, role_id, menu_permission)

    def create_role(self, actor_telegram_id: int, name: str, description: str) -> RoleDefinition:
        return self.catalog.create_role(actor_telegram_id, name, description)

    def update_role(
        self, actor_telegram_id: int, role_id: int, name: str, description: str
    ) -> RoleDefinition:
        return self.catalog.update_role(actor_telegram_id, role_id, name, description)

    def delete_role(self, actor_telegram_id: int, role_id: int) -> None:
        self.catalog.delete_role(actor_telegram_id, role_id)

    def count_role_members(
        self,
        actor_telegram_id: int,
        role_id: int,
        menu_permission: Permission = PERMISSIONS.MENU_ROLES,
    ) -> int:
        return self.catalog.count_role_members(actor_telegram_id, role_id, menu_permission)

    def list_permissions(
        self,
        actor_telegram_id: int,
        menu_permission: Permission = PERMISSIONS.MENU_PERMISSIONS,
    ) -> list[PermissionDefinition]:
        return self.catalog.list_permissions(actor_telegram_id, menu_permission)

    def find_permission(
        self,
        actor_telegram_id: int,
        permission_id: int,
        menu_permission: Permission = PERMISSIONS.MENU_PERMISSIONS,
    ) -> PermissionDefinition | None:
        return self.catalog.find_permission(actor_telegram_id, permission_id, menu_permission)

    def create_permission(
        self, actor_telegram_id: int, name: str, description: str
    ) -> PermissionDefinition:
        return self.catalog.create_permission(actor_telegram_id, name, description)

    def update_permission(
        self, actor_telegram_id: int, permission_id: int, name: str, description: str
    ) -> PermissionDefinition:
        return self.catalog.update_permission(actor_telegram_id, permission_id, name, description)

    def delete_permission(self, actor_telegram_id: int, permission_id: int) -> None:
        self.catalog.delete_permission(actor_telegram_id, permission_id)

    def set_role_permission_by_id(
        self,
        actor_telegram_id: int,
        role_id: int,
        permission_id: int,
        enabled: bool,
    ) -> None:
        self.catalog.set_role_permission_by_id(actor_telegram_id, role_id, permission_id, enabled)

    def assign_role(self, actor_telegram_id: int, target_telegram_id: int, role_id: int) -> None:
        self.catalog.assign_role(actor_telegram_id, target_telegram_id, role_id)

    def list_assigned_roles(self, actor_telegram_id: int, target_telegram_id: int) -> list[int]:
        return self.catalog.list_assigned_roles(actor_telegram_id, target_telegram_id)

    def get_language(self, telegram_id: int) -> Language:
        return self.repository.get_language(telegram_id)

    def moderate(
        self,
        actor_telegram_id: int,
        target_telegram_id: int,
        action: ModerationAction,
    ) -> User | None:
        self.require_permission(actor_telegram_id, PERMISSIONS.MENU_ADMIN_PANEL)
        self.require_permission(actor_telegram_id, PERMISSIONS.MENU_USERS)
        self.require_user_detail_access(actor_telegram_id)
        self.require_permission(actor_telegram_id, MODERATION_PERMISSION[action])
        if actor_telegram_id == target_telegram_id:
            raise ValueError("Administrators cannot moderate their own account.")
        if target_telegram_id == self.super_admin_telegram_id:
            raise ValueError("The configured super administrator cannot be moderated.")
        target = self.repository.find_by_telegram_id(target_telegram_id)
        if not target:
            return None
        self.require_user_list_access(actor_telegram_id, target.status)
        if action not in ("block", "unblock") and target.status != EXPECTED_STATUS[action]:
            raise ValueError(f"Cannot {action} a user with status {target.status}.")
        if action == "block" and target.status == "blocked":
            raise ValueError("User is already blocked.")
        if action == "unblock" and target.status != EXPECTED_STATUS["unblock"]:
            raise ValueError(f"Cannot {action} a user with status {target.status}.")
        if action == "delete_request":
            deleted = self.repository.delete_pending_verification_request(target_telegram_id)
            if not deleted:
                raise ValueError("Pending verification request was not found.")
            self.repository.add_audit_entry(actor_telegram_id, target_telegram_id, action)
            return target
        result = self.repository.set_status(target_telegram_id, NEXT_STATUS[action])  # type: ignore[arg-type]
        if result:
            self.repository.add_audit_entry(actor_telegram_id, target_telegram_id, action)
            if result.status != "verified":
                for role_id in self.repository.list_user_roles(target_telegram_id):
                    role = self.repository.find_role_by_id(role_id)
                    if not role or role.name == "users":
                        continue
                    self.repository.set_user_role(target_telegram_id, role_id, False)
                    self.repository.add_role_audit_entry(
                        actor_telegram_id,
                        target_telegram_id,
                        "role_revoke",
                        role.name,
                    )
        return result

    def is_trusted_admin(self, telegram_id: int) -> bool:
        return self.has_permission(telegram_id, PERMISSIONS.VERIFICATION_READ)
