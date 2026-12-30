from src.application.ports.user_repository import UserRepository
from src.domain.user import (
    PERMISSIONS,
    PendingRequest,
    Permission,
    User,
    UserStatus,
)

PERMISSION_BY_STATUS: dict[UserStatus, Permission] = {
    "verified": PERMISSIONS.MENU_USERS_ACTIVE,
    "pending": PERMISSIONS.MENU_USERS_PENDING,
    "rejected": PERMISSIONS.MENU_USERS_REJECTED,
    "blocked": PERMISSIONS.MENU_USERS_BLOCKED,
}


class UserAccessService:
    def __init__(self, repository: UserRepository, super_admin_telegram_id: int) -> None:
        self.repository = repository
        self.super_admin_telegram_id = super_admin_telegram_id

    def is_super_admin(self, telegram_id: int) -> bool:
        return telegram_id == self.super_admin_telegram_id

    def has_permission(self, telegram_id: int, permission: Permission) -> bool:
        user = self.repository.find_by_telegram_id(telegram_id)
        return (
            user is not None
            and user.status == "verified"
            and self.repository.has_permission(telegram_id, permission)
        )

    def require_permission(self, telegram_id: int, permission: Permission) -> None:
        if not self.has_permission(telegram_id, permission):
            raise PermissionError("You do not have permission to perform this action.")

    def require_bot_action(self, telegram_id: int, action: str) -> None:
        self.require_permission(telegram_id, PERMISSIONS.MENU_ADMIN_PANEL)
        self.require_permission(telegram_id, PERMISSIONS.MENU_BOT_SETTINGS)
        self.require_permission(
            telegram_id,
            PERMISSIONS.BOT_RESTART if action == "restart" else PERMISSIONS.BOT_SHUTDOWN,
        )

    def has_verified_access(self, telegram_id: int) -> bool:
        user = self.repository.find_by_telegram_id(telegram_id)
        return user is not None and user.status == "verified"

    def can_access_settings_menu(self, telegram_id: int) -> bool:
        return self.has_permission(telegram_id, PERMISSIONS.MENU_SETTINGS_PANEL)

    def can_access_time_zone_menu(self, telegram_id: int) -> bool:
        return self.can_access_settings_menu(telegram_id) and self.has_permission(
            telegram_id, PERMISSIONS.MENU_TIMEZONE
        )

    def can_access_language_menu(self, telegram_id: int) -> bool:
        return self.can_access_settings_menu(telegram_id) and self.has_permission(
            telegram_id, PERMISSIONS.MENU_LANGUAGE
        )

    def can_access_admin_panel(self, telegram_id: int) -> bool:
        return self.has_permission(telegram_id, PERMISSIONS.MENU_ADMIN_PANEL)

    def can_access_bot_menu(self, telegram_id: int) -> bool:
        return (
            self.can_access_admin_panel(telegram_id)
            and self.has_permission(telegram_id, PERMISSIONS.MENU_BOT_SETTINGS)
            and (self.can_restart_bot(telegram_id) or self.can_shutdown_bot(telegram_id))
        )

    def can_restart_bot(self, telegram_id: int) -> bool:
        return (
            self.can_access_admin_panel(telegram_id)
            and self.has_permission(telegram_id, PERMISSIONS.MENU_BOT_SETTINGS)
            and self.has_permission(telegram_id, PERMISSIONS.BOT_RESTART)
        )

    def can_shutdown_bot(self, telegram_id: int) -> bool:
        return (
            self.can_access_admin_panel(telegram_id)
            and self.has_permission(telegram_id, PERMISSIONS.MENU_BOT_SETTINGS)
            and self.has_permission(telegram_id, PERMISSIONS.BOT_SHUTDOWN)
        )

    def can_access_user_menu(self, telegram_id: int) -> bool:
        return (
            self.has_permission(telegram_id, PERMISSIONS.MENU_ADMIN_PANEL)
            and self.has_permission(telegram_id, PERMISSIONS.MENU_USERS)
            and self.has_permission(telegram_id, PERMISSIONS.VERIFICATION_READ)
        )

    def can_access_user_list(self, telegram_id: int, status: UserStatus) -> bool:
        return self.can_access_user_menu(telegram_id) and self.has_permission(
            telegram_id, PERMISSION_BY_STATUS[status]
        )

    def can_access_user_detail(self, telegram_id: int) -> bool:
        return self.can_access_user_menu(telegram_id) and self.has_permission(
            telegram_id, PERMISSIONS.MENU_USER_DETAIL
        )

    def can_assign_user_roles(self, telegram_id: int) -> bool:
        return (
            self.is_super_admin(telegram_id)
            and self.can_access_user_list(telegram_id, "verified")
            and self.can_access_user_detail(telegram_id)
            and self.has_permission(telegram_id, PERMISSIONS.MENU_USER_ROLE_ASSIGNMENT)
        )

    def can_access_role_menu(self, telegram_id: int) -> bool:
        return (
            self.is_super_admin(telegram_id)
            and self.has_permission(telegram_id, PERMISSIONS.MENU_ADMIN_PANEL)
            and self.has_permission(telegram_id, PERMISSIONS.MENU_ROLES)
        )

    def can_access_role_detail(self, telegram_id: int) -> bool:
        return self.can_access_role_menu(telegram_id) and self.has_permission(
            telegram_id, PERMISSIONS.MENU_ROLE_DETAIL
        )

    def can_access_permission_menu(self, telegram_id: int) -> bool:
        return (
            self.is_super_admin(telegram_id)
            and self.has_permission(telegram_id, PERMISSIONS.MENU_ADMIN_PANEL)
            and self.has_permission(telegram_id, PERMISSIONS.MENU_PERMISSIONS)
        )

    def can_access_permission_detail(self, telegram_id: int) -> bool:
        return self.can_access_permission_menu(telegram_id) and self.has_permission(
            telegram_id, PERMISSIONS.MENU_PERMISSION_DETAIL
        )

    def list_users(
        self, actor_telegram_id: int, status: UserStatus, offset: int, limit: int
    ) -> list[User]:
        self.require_user_list_access(actor_telegram_id, status)
        return self.repository.list_users(status, offset, limit)

    def count_users(self, actor_telegram_id: int, status: UserStatus) -> int:
        self.require_user_list_access(actor_telegram_id, status)
        return self.repository.count_users(status)

    def list_pending_requests(
        self, actor_telegram_id: int, offset: int, limit: int
    ) -> list[PendingRequest]:
        self.require_user_list_access(actor_telegram_id, "pending")
        return self.repository.list_pending_requests(offset, limit)

    def count_pending_requests(self, actor_telegram_id: int) -> int:
        self.require_user_list_access(actor_telegram_id, "pending")
        return self.repository.count_pending_requests()

    def require_user_list_access(self, actor_telegram_id: int, status: UserStatus) -> None:
        self.require_permission(actor_telegram_id, PERMISSIONS.MENU_ADMIN_PANEL)
        self.require_permission(actor_telegram_id, PERMISSIONS.MENU_USERS)
        self.require_permission(actor_telegram_id, PERMISSIONS.VERIFICATION_READ)
        self.require_permission(actor_telegram_id, PERMISSION_BY_STATUS[status])

    def require_user_detail_access(self, actor_telegram_id: int) -> None:
        self.require_permission(actor_telegram_id, PERMISSIONS.MENU_ADMIN_PANEL)
        self.require_permission(actor_telegram_id, PERMISSIONS.MENU_USERS)
        self.require_permission(actor_telegram_id, PERMISSIONS.VERIFICATION_READ)
        self.require_permission(actor_telegram_id, PERMISSIONS.MENU_USER_DETAIL)

    def require_user_role_assignment_access(self, actor_telegram_id: int) -> None:
        self.require_user_detail_access(actor_telegram_id)
        self.require_permission(actor_telegram_id, PERMISSIONS.MENU_USER_ROLE_ASSIGNMENT)
        if not self.is_super_admin(actor_telegram_id):
            raise PermissionError("Only the configured super administrator can assign user roles.")
