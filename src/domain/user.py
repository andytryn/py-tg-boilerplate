from dataclasses import dataclass
from typing import Literal

USER_STATUSES = ("pending", "verified", "rejected", "blocked")
UserStatus = Literal["pending", "verified", "rejected", "blocked"]


@dataclass(frozen=True)
class User:
    telegram_id: int
    username: str | None
    first_name: str
    last_name: str | None
    status: UserStatus
    created_at: str
    updated_at: str


@dataclass(frozen=True)
class PendingRequest(User):
    requested_at: str | None = None


ModerationAction = Literal["verify", "reject", "unverify", "block", "unblock", "delete_request"]
AuditAction = Literal[
    "verify",
    "reject",
    "unverify",
    "block",
    "unblock",
    "delete_request",
    "role_grant",
    "role_revoke",
]


class PERMISSIONS:
    VERIFICATION_READ = "verification:read"
    VERIFICATION_VERIFY = "verification:verify"
    VERIFICATION_REJECT = "verification:reject"
    USERS_BLOCK = "users:block"
    ROLES_MANAGE = "roles:manage"
    MENU_SETTINGS_PANEL = "settings:panel"
    MENU_TIMEZONE = "settings:timezone"
    MENU_LANGUAGE = "settings:language"
    MENU_ADMIN_PANEL = "admin:panel"
    MENU_USERS = "admin:users"
    MENU_USERS_ACTIVE = "admin:users:active"
    MENU_USERS_PENDING = "admin:users:pending"
    MENU_USERS_REJECTED = "admin:users:rejected"
    MENU_USERS_BLOCKED = "admin:users:blocked"
    MENU_USER_DETAIL = "admin:users:detail"
    MENU_USER_ROLE_ASSIGNMENT = "admin:users:role-assignment"
    MENU_ROLES = "admin:roles"
    MENU_ROLE_DETAIL = "admin:roles:detail"
    MENU_ROLE_INPUT = "admin:roles:input"
    MENU_PERMISSIONS = "admin:permissions"
    MENU_PERMISSION_DETAIL = "admin:permissions:detail"
    MENU_PERMISSION_INPUT = "admin:permissions:input"
    MENU_BOT_SETTINGS = "admin:bot"
    BOT_RESTART = "bot:restart"
    BOT_SHUTDOWN = "bot:shutdown"


PERMISSION_VALUES: tuple[str, ...] = tuple(
    value for name, value in vars(PERMISSIONS).items() if name.isupper() and isinstance(value, str)
)

Permission = str


@dataclass
class PermissionDefinition:
    id: int
    name: str
    description: str


@dataclass
class RoleDefinition:
    id: int
    name: str
    description: str
    permissions: list[str]


Language = Literal["id", "en"]
