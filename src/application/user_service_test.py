from datetime import UTC, datetime

import pytest

from src.application.user_service import UserService
from src.domain.user import (
    PERMISSION_VALUES,
    PERMISSIONS,
    Language,
    PendingRequest,
    Permission,
    PermissionDefinition,
    RoleDefinition,
    User,
    UserStatus,
)


class MemoryUserRepository:
    def __init__(self) -> None:
        self.users: dict[int, User] = {}
        self.pending_requests: set[int] = set()
        self.time_zones: dict[int, str] = {}
        self.languages: dict[int, Language] = {}
        self.audit: list[str] = []
        self.roles: list[RoleDefinition] = [
            RoleDefinition(
                id=1,
                name="super_admin",
                description="Full access",
                permissions=list(PERMISSION_VALUES),
            ),
            RoleDefinition(
                id=2,
                name="users",
                description="Default users",
                permissions=[
                    PERMISSIONS.MENU_SETTINGS_PANEL,
                    PERMISSIONS.MENU_TIMEZONE,
                    PERMISSIONS.MENU_LANGUAGE,
                ],
            ),
        ]
        self.custom_permissions: list[PermissionDefinition] = []
        self.assigned_roles: dict[int, set[int]] = {}
        self.next_role_id = 3
        self.next_permission_id = len(PERMISSION_VALUES) + 1

    def find_by_telegram_id(self, telegram_id: int) -> User | None:
        return self.users.get(telegram_id)

    def remove_role_permission(self, role_name: str, permission: Permission) -> None:
        role = next((item for item in self.roles if item.name == role_name), None)
        if role is not None:
            role.permissions = [item for item in role.permissions if item != permission]

    def list_users_with_permissions(self, permissions: list[Permission]) -> list[User]:
        return [
            user
            for user in self.users.values()
            if user.status == "verified"
            and any(self.has_permission(user.telegram_id, p) for p in permissions)
        ]

    def has_permission(self, telegram_id: int, permission: Permission) -> bool:
        user = self.users.get(telegram_id)
        assigned = self.assigned_roles.get(telegram_id, set())
        return (
            user is not None
            and user.status == "verified"
            and any(role.id in assigned and permission in role.permissions for role in self.roles)
        )

    def list_roles(self) -> list[RoleDefinition]:
        return self.roles

    def find_role_by_id(self, role_id: int) -> RoleDefinition | None:
        return next((role for role in self.list_roles() if role.id == role_id), None)

    def create_role(self, name: str, description: str) -> RoleDefinition:
        if any(item.name == name for item in self.roles):
            raise ValueError("Role name already exists")
        role = RoleDefinition(
            id=self.next_role_id, name=name, description=description, permissions=[]
        )
        self.next_role_id += 1
        self.roles.append(role)
        return role

    def update_role(self, role_id: int, name: str, description: str) -> RoleDefinition:
        role = next((item for item in self.roles if item.id == role_id), None)
        if role is not None and role.name == "users":
            raise ValueError("The users role cannot be renamed or edited.")
        if role is None or role.name == "super_admin":
            raise ValueError("Role not found")
        if any(item.id != role_id and item.name == name for item in self.roles):
            raise ValueError("Role name already exists")
        role.name = name
        role.description = description
        return role

    def delete_role(self, role_id: int) -> bool:
        role = self.find_role_by_id(role_id)
        if role is not None and role.name == "users":
            raise ValueError("The users role cannot be deleted.")
        if self.count_role_assignments(role_id) > 0:
            raise ValueError("Remove this role from all users before deleting it.")
        index = next(
            (
                i
                for i, item in enumerate(self.roles)
                if item.id == role_id and item.name != "super_admin"
            ),
            -1,
        )
        if index < 0:
            return False
        self.roles.pop(index)
        return True

    def count_role_members(self, role_id: int) -> int:
        return sum(
            1
            for telegram_id, roles in self.assigned_roles.items()
            if role_id in roles
            and self.users.get(telegram_id) is not None
            and self.users[telegram_id].status == "verified"
        )

    def count_role_assignments(self, role_id: int) -> int:
        return sum(1 for roles in self.assigned_roles.values() if role_id in roles)

    def list_permissions(self) -> list[PermissionDefinition]:
        built_in = [
            PermissionDefinition(id=index + 1, name=name, description=name)
            for index, name in enumerate(PERMISSION_VALUES)
        ]
        return built_in + list(self.custom_permissions)

    def find_permission_by_id(self, permission_id: int) -> PermissionDefinition | None:
        return next((p for p in self.list_permissions() if p.id == permission_id), None)

    def create_permission(self, name: str, description: str) -> PermissionDefinition:
        if any(item.name == name for item in self.list_permissions()):
            raise ValueError("Permission name already exists")
        permission = PermissionDefinition(
            id=self.next_permission_id, name=name, description=description
        )
        self.next_permission_id += 1
        self.custom_permissions.append(permission)
        super_admin = next(role for role in self.roles if role.name == "super_admin")
        if name not in super_admin.permissions:
            super_admin.permissions.append(name)
        return permission

    def update_permission(
        self, permission_id: int, name: str, description: str
    ) -> PermissionDefinition:
        permission = next(
            (item for item in self.custom_permissions if item.id == permission_id), None
        )
        if permission is None:
            raise ValueError("Permission not found")
        if any(item.id != permission_id and item.name == name for item in self.list_permissions()):
            raise ValueError("Permission name already exists")
        permission.name = name
        permission.description = description
        return permission

    def delete_permission(self, permission_id: int) -> bool:
        index = next(
            (i for i, item in enumerate(self.custom_permissions) if item.id == permission_id), -1
        )
        if index < 0:
            return False
        self.custom_permissions.pop(index)
        return True

    def set_role_permission_by_id(self, role_id: int, permission_id: int, enabled: bool) -> None:
        role = self.find_role_by_id(role_id)
        permission = self.find_permission_by_id(permission_id)
        if role is None or permission is None:
            raise ValueError("Role or permission not found")
        if role.name in ("super_admin", "users"):
            raise ValueError(f"The {role.name} role permissions cannot be changed")
        if enabled and permission.name == PERMISSIONS.ROLES_MANAGE:
            raise ValueError("Role management is restricted to the configured super administrator.")
        if enabled:
            role.permissions = list({*role.permissions, permission.name})
        else:
            role.permissions = [item for item in role.permissions if item != permission.name]

    def list_user_roles(self, telegram_id: int) -> list[int]:
        return list(self.assigned_roles.get(telegram_id, set()))

    def set_user_role(self, telegram_id: int, role_id: int, enabled: bool) -> None:
        roles = self.assigned_roles.get(telegram_id, set())
        role = self.find_role_by_id(role_id)
        if role is None:
            raise ValueError("Role not found.")
        if enabled:
            if role.name == "super_admin":
                raise ValueError(
                    "The super_admin role is assigned only through configured bootstrap."
                )
            if role.name == "users":
                raise ValueError(
                    "The default users role is assigned automatically during registration."
                )
            user = self.users.get(telegram_id)
            if user is None or user.status != "verified":
                raise ValueError("Only verified accounts can receive a role.")
            if any(
                (assigned_role := self.find_role_by_id(role_item)) is not None
                and assigned_role.name == "super_admin"
                for role_item in roles
            ):
                raise ValueError("The configured super administrator role cannot be changed.")
            self.assigned_roles[telegram_id] = {role_id}
            return
        if role.name == "users":
            raise ValueError("The users role cannot be removed from an account.")
        if role.name == "super_admin":
            raise ValueError(
                "The super_admin role can only be removed through configured bootstrap."
            )
        if any(
            (assigned_role := self.find_role_by_id(role_item)) is not None
            and assigned_role.name == "super_admin"
            for role_item in roles
        ):
            raise ValueError("The configured super administrator role cannot be changed.")
        roles.discard(role_id)
        if not roles:
            roles.add(2)
        self.assigned_roles[telegram_id] = roles

    def get_language(self, telegram_id: int) -> Language:
        return self.languages.get(telegram_id, "id")

    def set_language(self, telegram_id: int, language: Language) -> None:
        self.languages[telegram_id] = language

    def register(
        self,
        telegram_id: int,
        username: str | None,
        first_name: str,
        last_name: str | None,
    ) -> User:
        existing = self.find_by_telegram_id(telegram_id)
        now = datetime.now(UTC).isoformat()
        if existing is not None:
            user = User(
                telegram_id=telegram_id,
                username=username,
                first_name=first_name,
                last_name=last_name,
                status="pending" if existing.status == "rejected" else existing.status,
                created_at=existing.created_at,
                updated_at=now,
            )
        else:
            user = User(
                telegram_id=telegram_id,
                username=username,
                first_name=first_name,
                last_name=last_name,
                status="pending",
                created_at=now,
                updated_at=now,
            )
        self.users[telegram_id] = user
        if telegram_id not in self.assigned_roles:
            self.assigned_roles[telegram_id] = {2}
        if user.status == "pending":
            self.pending_requests.add(telegram_id)
        return user

    def bootstrap_super_admin(
        self,
        telegram_id: int,
        username: str | None,
        first_name: str,
        last_name: str | None,
    ) -> User:
        now = datetime.now(UTC).isoformat()
        user = User(
            telegram_id=telegram_id,
            username=username,
            first_name=first_name,
            last_name=last_name,
            status="verified",
            created_at=now,
            updated_at=now,
        )
        self.users[telegram_id] = user
        self.assigned_roles[telegram_id] = {1}
        return user

    def set_status(self, telegram_id: int, status: UserStatus) -> User | None:
        user = self.find_by_telegram_id(telegram_id)
        if user is None:
            return None
        updated = User(
            telegram_id=user.telegram_id,
            username=user.username,
            first_name=user.first_name,
            last_name=user.last_name,
            status=status,
            created_at=user.created_at,
            updated_at=datetime.now(UTC).isoformat(),
        )
        self.users[telegram_id] = updated
        if status == "pending":
            self.pending_requests.add(telegram_id)
        else:
            self.pending_requests.discard(telegram_id)
        return updated

    def list_users(self, status: UserStatus, offset: int, limit: int) -> list[User]:
        return [user for user in self.users.values() if user.status == status][
            offset : offset + limit
        ]

    def count_users(self, status: UserStatus) -> int:
        return sum(1 for user in self.users.values() if user.status == status)

    def list_pending_requests(self, offset: int, limit: int) -> list[PendingRequest]:
        requests: list[PendingRequest] = []
        for telegram_id in self.pending_requests:
            user = self.find_by_telegram_id(telegram_id)
            if user is not None:
                requests.append(
                    PendingRequest(
                        telegram_id=user.telegram_id,
                        username=user.username,
                        first_name=user.first_name,
                        last_name=user.last_name,
                        status=user.status,
                        created_at=user.created_at,
                        updated_at=user.updated_at,
                        requested_at=user.created_at,
                    )
                )
        return requests[offset : offset + limit]

    def has_pending_verification_request(self, telegram_id: int) -> bool:
        return telegram_id in self.pending_requests

    def delete_pending_verification_request(self, telegram_id: int) -> bool:
        if telegram_id in self.pending_requests:
            self.pending_requests.discard(telegram_id)
            return True
        return False

    def count_pending_requests(self) -> int:
        return len(self.pending_requests)

    def get_time_zone(self, telegram_id: int) -> str:
        return self.time_zones.get(telegram_id, "Asia/Jakarta")

    def set_time_zone(self, telegram_id: int, time_zone: str) -> None:
        self.time_zones[telegram_id] = time_zone

    def add_role_audit_entry(
        self,
        actor_telegram_id: int,
        target_telegram_id: int,
        action: str,
        role_name: str,
    ) -> None:
        self.audit.append(f"{action}:{target_telegram_id}:{role_name}:{actor_telegram_id}")

    def add_audit_entry(self, actor_telegram_id: int, target_telegram_id: int, action: str) -> None:
        self.audit.append(f"{action}:{target_telegram_id}")


def register(service: UserService, telegram_id: int, first_name: str | None = None) -> User:
    return service.register(telegram_id, None, first_name or f"User {telegram_id}", None)


def permission_by_name(service: UserService, name: str) -> PermissionDefinition:
    permission = next(
        item for item in service.list_permissions(100, PERMISSIONS.MENU_USERS) if item.name == name
    )
    return permission


def test_assigns_default_users_role_without_access_before_verification() -> None:
    service = UserService(MemoryUserRepository(), 100)
    first_user = register(service, 200, "First")
    administrator = register(service, 100, "Administrator")

    assert first_user.status == "pending"
    assert administrator.status == "verified"
    assert service.count_pending_requests(100) == 1
    assert service.is_trusted_admin(100) is True
    assert service.is_trusted_admin(200) is False
    assert all(service.has_permission(100, permission) for permission in PERMISSION_VALUES)
    assert service.can_access_settings_menu(100) is True
    assert service.can_access_time_zone_menu(100) is True
    assert service.can_access_language_menu(100) is True
    assert service.can_access_bot_menu(100) is True
    assert service.can_restart_bot(100) is True
    assert service.can_shutdown_bot(100) is True
    assert service.can_access_admin_panel(100) is True
    assert service.can_access_user_menu(100) is True
    assert service.can_access_role_menu(100) is True
    assert service.can_access_permission_menu(100) is True
    assert service.can_access_role_detail(100) is True
    assert service.can_access_permission_detail(100) is True
    assert service.can_access_user_list(100, "verified") is True
    assert service.can_access_user_list(100, "pending") is True
    assert service.can_access_user_list(100, "rejected") is True
    assert service.can_access_user_list(100, "blocked") is True
    assert service.can_access_user_detail(100) is True
    assert service.can_assign_user_roles(100) is True
    assert service.list_assigned_roles(100, 100) == [1]
    assert service.list_assigned_roles(100, 200) == [2]
    assert service.has_permission(200, PERMISSIONS.VERIFICATION_READ) is False
    assert next(role for role in service.list_roles(100) if role.id == 2).name == "users"
    assert service.can_access_settings_menu(200) is False
    assert service.can_access_time_zone_menu(200) is False
    assert service.can_access_language_menu(200) is False
    assert service.can_access_admin_panel(200) is False
    service.moderate(100, 200, "verify")
    assert service.can_access_settings_menu(200) is True
    assert service.can_access_time_zone_menu(200) is True
    assert service.can_access_language_menu(200) is True
    assert service.can_access_admin_panel(200) is False
    assert service.can_access_user_menu(200) is False
    assert service.can_access_user_list(200, "verified") is False
    assert service.can_access_user_detail(200) is False
    assert service.can_assign_user_roles(200) is False
    assert service.can_access_role_menu(200) is False
    assert service.can_access_permission_menu(200) is False
    assert service.can_access_bot_menu(200) is False
    assert service.can_restart_bot(200) is False
    assert service.can_shutdown_bot(200) is False
    assert service.set_language(200, "en") == "en"
    assert service.set_time_zone(200, "America/New_York") == "America/New_York"
    assert service.has_permission(200, PERMISSIONS.VERIFICATION_READ) is False
    assert service.has_permission(200, PERMISSIONS.VERIFICATION_VERIFY) is False
    assert service.list_assigned_roles(100, 200) == [2]


def test_authorized_admin_approves_pending_account_and_audits() -> None:
    repository = MemoryUserRepository()
    service = UserService(repository, 100)
    register(service, 100, "Administrator")
    register(service, 200, "Member")

    approved = service.moderate(100, 200, "verify")
    assert approved is not None and approved.status == "verified"
    assert service.count_pending_requests(100) == 0
    assert repository.audit == ["verify:200"]


def test_denies_unprivileged_moderation_and_protects_super_admin() -> None:
    service = UserService(MemoryUserRepository(), 100)
    register(service, 100, "Administrator")
    register(service, 200, "Member")
    register(service, 300, "Other")

    with pytest.raises(PermissionError, match="(?i)permission"):
        service.moderate(200, 300, "verify")
    with pytest.raises(ValueError, match="(?i)cannot moderate"):
        service.moderate(100, 100, "block")
    result = service.moderate(100, 200, "verify")
    assert result is not None and result.status == "verified"
    with pytest.raises(ValueError, match="(?i)status verified"):
        service.moderate(100, 200, "verify")


def test_reopens_rejected_requests_on_subsequent_registration() -> None:
    service = UserService(MemoryUserRepository(), 100)
    register(service, 100, "Administrator")
    register(service, 200, "Member")

    service.moderate(100, 200, "reject")
    assert service.find_by_telegram_id(200).status == "rejected"  # type: ignore[union-attr]
    assert register(service, 200, "Member again").status == "pending"
    assert service.count_pending_requests(100) == 1


def test_deletes_only_pending_verification_request_and_allows_reapply() -> None:
    repository = MemoryUserRepository()
    service = UserService(repository, 100)
    register(service, 100, "Administrator")
    register(service, 200, "Member")

    result = service.moderate(100, 200, "delete_request")
    assert result is not None and result.status == "pending"
    assert service.find_by_telegram_id(200).status == "pending"  # type: ignore[union-attr]
    assert service.has_pending_verification_request(200) is False
    assert service.count_pending_requests(100) == 0
    assert repository.audit == ["delete_request:200"]

    register(service, 200, "Member again")
    assert service.find_by_telegram_id(200).status == "pending"  # type: ignore[union-attr]
    assert service.has_pending_verification_request(200) is True
    assert service.count_pending_requests(100) == 1


def test_assigns_dynamic_role_and_audits_its_name() -> None:
    repository = MemoryUserRepository()
    service = UserService(repository, 100)
    register(service, 100, "Administrator")
    register(service, 200, "Member")
    register(service, 300, "Pending")
    service.moderate(100, 200, "verify")

    account_approver = service.create_role(100, "account_approver", "Review user accounts")
    verify_permission = permission_by_name(service, PERMISSIONS.VERIFICATION_VERIFY)
    read_permission = permission_by_name(service, PERMISSIONS.VERIFICATION_READ)
    service.set_role_permission_by_id(100, account_approver.id, verify_permission.id, True)
    service.set_role_permission_by_id(100, account_approver.id, read_permission.id, True)
    service.assign_role(100, 200, account_approver.id)
    assert service.has_permission(200, PERMISSIONS.VERIFICATION_VERIFY) is True
    assert service.list_assigned_roles(100, 200) == [account_approver.id]
    assert repository.audit == ["verify:200", "role_grant:200:account_approver:100"]
    with pytest.raises(PermissionError, match="(?i)permission"):
        service.assign_role(200, 300, account_approver.id)
    with pytest.raises(ValueError, match="(?i)verified accounts"):
        service.assign_role(100, 300, account_approver.id)
    service.assign_role(100, 200, account_approver.id)
    assert service.list_assigned_roles(100, 200) == [2]
    assert service.has_permission(200, PERMISSIONS.VERIFICATION_VERIFY) is False
    assert repository.audit[-1] == "role_revoke:200:account_approver:100"


def test_blocks_pending_requests_and_returns_unblocked_accounts_to_pending() -> None:
    repository = MemoryUserRepository()
    service = UserService(repository, 100)
    register(service, 100, "Administrator")
    register(service, 200, "Member")

    blocked = service.moderate(100, 200, "block")
    assert blocked is not None and blocked.status == "blocked"
    assert service.count_pending_requests(100) == 0
    assert register(service, 200, "Still blocked").status == "blocked"

    register(service, 300, "Verified member")
    service.moderate(100, 300, "verify")
    blocked_verified = service.moderate(100, 300, "block")
    assert blocked_verified is not None and blocked_verified.status == "blocked"
    unblocked = service.moderate(100, 300, "unblock")
    assert unblocked is not None and unblocked.status == "pending"
    assert service.count_pending_requests(100) == 1
    assert register(service, 300, "Pending again").status == "pending"


def test_lists_only_verified_users_with_review_permissions_assigned() -> None:
    service = UserService(MemoryUserRepository(), 100)
    register(service, 100, "Administrator")
    register(service, 200, "Approval admin")
    register(service, 300, "Pending user")
    service.moderate(100, 200, "verify")
    register(service, 400, "Read-only admin")
    service.moderate(100, 400, "verify")
    account_approver = service.create_role(100, "account_approver", "Review requests")
    reader = service.create_role(100, "reader", "Read requests")
    users_menu_permission = next(
        item
        for item in service.list_permissions(100, PERMISSIONS.MENU_ROLES)
        if item.name == PERMISSIONS.MENU_USERS
    )
    panel_permission = next(
        item
        for item in service.list_permissions(100, PERMISSIONS.MENU_ROLES)
        if item.name == PERMISSIONS.MENU_ADMIN_PANEL
    )
    read_permission = permission_by_name(service, PERMISSIONS.VERIFICATION_READ)
    verify_permission = permission_by_name(service, PERMISSIONS.VERIFICATION_VERIFY)
    reject_permission = permission_by_name(service, PERMISSIONS.VERIFICATION_REJECT)
    pending_list_permission = permission_by_name(service, PERMISSIONS.MENU_USERS_PENDING)
    detail_permission = permission_by_name(service, PERMISSIONS.MENU_USER_DETAIL)
    for permission in (
        users_menu_permission,
        panel_permission,
        read_permission,
        verify_permission,
        reject_permission,
        pending_list_permission,
        detail_permission,
    ):
        service.set_role_permission_by_id(100, account_approver.id, permission.id, True)
    service.set_role_permission_by_id(100, reader.id, read_permission.id, True)
    service.assign_role(100, 200, account_approver.id)
    service.assign_role(100, 400, reader.id)

    assert service.list_verification_reviewers() == [100, 200]


def test_requires_bot_menu_and_independent_action_permissions() -> None:
    repository = MemoryUserRepository()
    service = UserService(repository, 100)
    register(service, 100, "Administrator")

    repository.remove_role_permission("super_admin", PERMISSIONS.MENU_BOT_SETTINGS)
    assert service.can_access_bot_menu(100) is False
    assert service.can_restart_bot(100) is False
    assert service.can_shutdown_bot(100) is False
    with pytest.raises(PermissionError, match="(?i)permission"):
        service.require_bot_action(100, "restart")
    with pytest.raises(PermissionError, match="(?i)permission"):
        service.require_bot_action(100, "shutdown")

    fresh_repository = MemoryUserRepository()
    fresh_service = UserService(fresh_repository, 100)
    register(fresh_service, 100, "Administrator")
    fresh_repository.remove_role_permission("super_admin", PERMISSIONS.BOT_RESTART)
    assert fresh_service.can_restart_bot(100) is False
    assert fresh_service.can_shutdown_bot(100) is True
    with pytest.raises(PermissionError, match="(?i)permission"):
        fresh_service.require_bot_action(100, "restart")
    fresh_service.require_bot_action(100, "shutdown")


def test_enforces_list_categories_details_and_role_assignment_separately() -> None:
    repository = MemoryUserRepository()
    service = UserService(repository, 100)
    register(service, 100, "Administrator")
    register(service, 200, "Member")

    repository.remove_role_permission("super_admin", PERMISSIONS.MENU_USERS_ACTIVE)
    with pytest.raises(PermissionError, match="(?i)permission"):
        service.list_users(100, "verified", 0, 5)
    service.list_pending_requests(100, 0, 5)
    repository.remove_role_permission("super_admin", PERMISSIONS.MENU_USER_DETAIL)
    assert service.can_access_user_detail(100) is False
    with pytest.raises(PermissionError, match="(?i)permission"):
        service.moderate(100, 200, "verify")
    with pytest.raises(PermissionError, match="(?i)permission"):
        service.assign_role(100, 200, 3)


def test_enforces_role_and_permission_detail_and_input_permissions() -> None:
    repository = MemoryUserRepository()
    service = UserService(repository, 100)
    register(service, 100, "Administrator")

    repository.remove_role_permission("super_admin", PERMISSIONS.MENU_ROLE_DETAIL)
    assert service.can_access_role_detail(100) is False
    with pytest.raises(PermissionError, match="(?i)permission"):
        service.find_role(100, 1, PERMISSIONS.MENU_ROLE_DETAIL)
    with pytest.raises(PermissionError, match="(?i)permission"):
        service.set_role_permission_by_id(100, 3, 1, True)
    with pytest.raises(PermissionError, match="(?i)permission"):
        service.count_role_members(100, 1, PERMISSIONS.MENU_ROLE_DETAIL)

    repository.remove_role_permission("super_admin", PERMISSIONS.MENU_PERMISSION_DETAIL)
    assert service.can_access_permission_detail(100) is False
    with pytest.raises(PermissionError, match="(?i)permission"):
        service.find_permission(100, 1, PERMISSIONS.MENU_PERMISSION_DETAIL)
    with pytest.raises(PermissionError, match="(?i)permission"):
        service.list_permissions(100, PERMISSIONS.MENU_PERMISSION_DETAIL)

    editable_role = service.create_role(100, "editable_role", "Editable role")
    editable_permission = service.create_permission(100, "content:view", "View content")
    repository.remove_role_permission("super_admin", PERMISSIONS.MENU_ROLE_INPUT)
    repository.remove_role_permission("super_admin", PERMISSIONS.MENU_PERMISSION_INPUT)
    with pytest.raises(PermissionError, match="(?i)permission"):
        service.create_role(100, "support_agent", "Support")
    with pytest.raises(PermissionError, match="(?i)permission"):
        service.create_permission(100, "content:edit", "Edit content")
    with pytest.raises(PermissionError, match="(?i)permission"):
        service.update_role(100, editable_role.id, "renamed_role", "Updated")
    with pytest.raises(PermissionError, match="(?i)permission"):
        service.delete_role(100, editable_role.id)
    with pytest.raises(PermissionError, match="(?i)permission"):
        service.update_permission(100, editable_permission.id, "content:read", "Read")
    with pytest.raises(PermissionError, match="(?i)permission"):
        service.delete_permission(100, editable_permission.id)


def test_lists_roles_and_permissions_and_controls_role_permissions_by_id() -> None:
    service = UserService(MemoryUserRepository(), 100)
    register(service, 100, "Administrator")
    assert len(service.list_roles(100)) == 2
    assert len(service.list_permissions(100, PERMISSIONS.MENU_ROLES)) == len(PERMISSION_VALUES)
    assert len(service.list_permissions(100)) == len(PERMISSION_VALUES)
    support_agent = service.create_role(100, "support_agent", "Review requests")
    block_permission = next(
        item
        for item in service.list_permissions(100, PERMISSIONS.MENU_ROLES)
        if item.name == PERMISSIONS.USERS_BLOCK
    )
    manage_permission = next(
        item
        for item in service.list_permissions(100, PERMISSIONS.MENU_ROLES)
        if item.name == PERMISSIONS.ROLES_MANAGE
    )
    service.set_role_permission_by_id(100, support_agent.id, block_permission.id, True)
    role = service.find_role(100, support_agent.id)
    assert role is not None and PERMISSIONS.USERS_BLOCK in role.permissions
    with pytest.raises(ValueError, match="(?i)cannot be changed"):
        service.set_role_permission_by_id(100, 1, block_permission.id, False)
    with pytest.raises(ValueError, match="(?i)restricted"):
        service.set_role_permission_by_id(100, support_agent.id, manage_permission.id, True)
    member = register(service, 200, "Member")
    with pytest.raises(PermissionError, match="(?i)permission"):
        service.list_roles(member.telegram_id)
    with pytest.raises(PermissionError, match="(?i)permission"):
        service.set_role_permission_by_id(
            member.telegram_id, support_agent.id, block_permission.id, True
        )


def test_supports_dynamic_catalog_crud_while_protecting_built_in_roles() -> None:
    repository = MemoryUserRepository()
    service = UserService(repository, 100)
    register(service, 100, "Administrator")
    member = register(service, 200, "Member")
    service.moderate(100, member.telegram_id, "verify")
    role = service.create_role(100, "content_editor", "Manage editorial content")
    permission = service.create_permission(100, "content:edit", "Edit content")
    assert service.has_permission(100, permission.name) is True
    panel_permission = permission_by_name(service, PERMISSIONS.VERIFICATION_READ)
    assert role.name == "content_editor"
    assert permission.name == "content:edit"
    service.set_role_permission_by_id(100, role.id, permission.id, True)
    service.set_role_permission_by_id(100, role.id, panel_permission.id, True)
    updated_role = service.find_role(100, role.id)
    assert updated_role is not None and permission.name in updated_role.permissions
    service.assign_role(100, member.telegram_id, role.id)
    assert service.list_assigned_roles(100, member.telegram_id) == [role.id]
    with pytest.raises(ValueError, match="(?i)remove this role"):
        service.delete_role(100, role.id)
    with pytest.raises(ValueError, match="(?i)assigned roles"):
        service.update_role(100, role.id, "renamed_role", "Description")

    service.set_role_permission_by_id(100, role.id, permission.id, False)
    service.set_role_permission_by_id(100, role.id, panel_permission.id, False)
    service.assign_role(100, member.telegram_id, role.id)
    service.delete_role(100, role.id)
    service.update_permission(100, permission.id, "content:publish", "Publish content")
    published = service.find_permission(100, permission.id)
    assert published is not None and published.name == "content:publish"
    service.delete_permission(100, permission.id)
    assert service.find_permission(100, permission.id) is None

    users_role = service.find_role(100, 2)
    assert users_role is not None
    with pytest.raises(ValueError, match="(?i)super_admin"):
        service.delete_role(100, 1)
    with pytest.raises(ValueError, match="(?i)super_admin"):
        service.update_role(100, 1, "custom_role", "Description")
    with pytest.raises(ValueError, match="(?i)users"):
        service.delete_role(100, users_role.id)
    with pytest.raises(ValueError, match="(?i)users"):
        service.update_role(100, users_role.id, "members", "Description")
    with pytest.raises(ValueError, match="(?i)users"):
        service.set_role_permission_by_id(100, users_role.id, panel_permission.id, True)
    with pytest.raises(ValueError, match="(?i)built-in"):
        service.delete_permission(100, 1)
    with pytest.raises(ValueError, match="(?i)automatically"):
        service.assign_role(100, member.telegram_id, users_role.id)
    with pytest.raises(PermissionError, match="(?i)permission"):
        service.create_role(200, "unauthorized", "Role")
    with pytest.raises(ValueError, match="(?i)Invalid role name"):
        service.create_role(100, "Invalid Role", "Role")
    with pytest.raises(ValueError, match="(?i)description"):
        service.create_permission(100, "bad", " ")


def test_revokes_custom_roles_when_user_loses_verified_status() -> None:
    repository = MemoryUserRepository()
    service = UserService(repository, 100)
    register(service, 100, "Administrator")
    member = register(service, 200, "Member")
    service.moderate(100, member.telegram_id, "verify")
    role = service.create_role(100, "support_agent", "Support account")
    read_permission = next(
        item for item in repository.list_permissions() if item.name == PERMISSIONS.VERIFICATION_READ
    )
    service.set_role_permission_by_id(100, role.id, read_permission.id, True)
    service.assign_role(100, member.telegram_id, role.id)
    service.moderate(100, member.telegram_id, "unverify")
    assert service.list_assigned_roles(100, member.telegram_id) == [2]
    assert any("role_revoke:200:support_agent" in entry for entry in repository.audit)


def test_only_grants_custom_roles_to_verified_users_and_prevents_escalation() -> None:
    repository = MemoryUserRepository()
    service = UserService(repository, 100)
    register(service, 100, "Administrator")
    register(service, 200, "Pending")
    support_agent = service.create_role(100, "support_agent", "Support users")
    with pytest.raises(ValueError, match="(?i)verified"):
        service.assign_role(100, 200, support_agent.id)
    with pytest.raises(ValueError, match="(?i)cannot change"):
        service.assign_role(100, 100, 3)
    with pytest.raises(ValueError, match="(?i)super_admin"):
        service.assign_role(100, 200, 1)


def test_stores_language_per_verified_account_and_checks_menu_permission() -> None:
    repository = MemoryUserRepository()
    service = UserService(repository, 100)
    register(service, 100, "Administrator")
    register(service, 200, "Member")
    assert service.get_language(100) == "id"
    assert service.set_language(100, "en") == "en"
    assert service.get_language(100) == "en"
    assert service.get_language(200) == "id"
    with pytest.raises(PermissionError, match="(?i)verified"):
        service.set_language(200, "en")
    language_permission = next(
        item
        for item in service.list_permissions(100, PERMISSIONS.MENU_ROLES)
        if item.name == PERMISSIONS.MENU_LANGUAGE
    )
    time_zone_permission = next(
        item
        for item in service.list_permissions(100, PERMISSIONS.MENU_ROLES)
        if item.name == PERMISSIONS.MENU_TIMEZONE
    )
    settings_menu_permission = next(
        item
        for item in service.list_permissions(100, PERMISSIONS.MENU_ROLES)
        if item.name == PERMISSIONS.MENU_SETTINGS_PANEL
    )
    panel_permission = next(
        item
        for item in service.list_permissions(100, PERMISSIONS.MENU_ROLES)
        if item.name == PERMISSIONS.VERIFICATION_READ
    )
    language_role = service.create_role(100, "language_manager", "Manage language settings")
    service.set_role_permission_by_id(100, language_role.id, language_permission.id, True)
    service.set_role_permission_by_id(100, language_role.id, time_zone_permission.id, True)
    service.set_role_permission_by_id(100, language_role.id, settings_menu_permission.id, True)
    service.set_role_permission_by_id(100, language_role.id, panel_permission.id, True)
    service.moderate(100, 200, "verify")
    service.assign_role(100, 200, language_role.id)
    assert service.can_access_settings_menu(200) is True
    assert service.can_access_language_menu(200) is True
    assert service.can_access_time_zone_menu(200) is True
    assert service.can_access_admin_panel(200) is False
    assert service.has_permission(200, PERMISSIONS.MENU_TIMEZONE) is True
    assert service.set_time_zone(200, "America/New_York") == "America/New_York"
    assert service.set_language(200, "en") == "en"

    settings_only_role = service.create_role(100, "settings_panel", "Open settings")
    service.set_role_permission_by_id(100, settings_only_role.id, settings_menu_permission.id, True)
    register(service, 300, "Settings user")
    service.moderate(100, 300, "verify")
    service.set_role_permission_by_id(100, settings_only_role.id, language_permission.id, True)
    service.assign_role(100, 300, settings_only_role.id)
    assert service.can_access_settings_menu(300) is True
    assert service.can_access_time_zone_menu(300) is False
    assert service.can_access_language_menu(300) is True
    assert service.set_language(300, "en") == "en"

    repository.set_role_permission_by_id(settings_only_role.id, language_permission.id, True)
    assert service.can_access_language_menu(300) is True


def test_validates_and_stores_time_zone_per_verified_user() -> None:
    service = UserService(MemoryUserRepository(), 100)
    register(service, 100, "Administrator")
    register(service, 200, "Member")
    assert service.set_time_zone(100, "America/New_York") == "America/New_York"
    assert service.get_time_zone(100) == "America/New_York"
    with pytest.raises(ValueError, match="(?i)invalid"):
        service.set_time_zone(100, "GMT+8")
    assert service.get_time_zone(200) == "Asia/Jakarta"
    with pytest.raises(PermissionError, match="(?i)verified"):
        service.set_time_zone(200, "Mars/Olympus")
    with pytest.raises(ValueError, match="(?i)invalid"):
        service.set_time_zone(100, "Mars/Olympus")
