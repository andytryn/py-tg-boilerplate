import sqlite3
from datetime import UTC, datetime

from src.domain.user import (
    AuditAction,
    Language,
    PendingRequest,
    Permission,
    PermissionDefinition,
    RoleDefinition,
    User,
    UserStatus,
)
from src.infrastructure.sqlite.connection import transaction
from src.infrastructure.sqlite.role_repository import SqliteRoleRepository
from src.infrastructure.sqlite.user_settings_repository import SqliteUserSettingsRepository


def utc_now_iso() -> str:
    now = datetime.now(UTC)
    return f"{now.strftime('%Y-%m-%dT%H:%M:%S')}.{now.microsecond // 1000:03d}Z"


def to_user(row: sqlite3.Row | None) -> User | None:
    if row is None:
        return None
    return User(
        telegram_id=row["telegram_id"],
        username=row["username"],
        first_name=row["first_name"],
        last_name=row["last_name"],
        status=row["status"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


class SqliteUserRepository:
    def __init__(self, database: sqlite3.Connection) -> None:
        self.database = database
        self.roles = SqliteRoleRepository(database)
        self.settings = SqliteUserSettingsRepository(database)

    def find_by_telegram_id(self, telegram_id: int) -> User | None:
        row = self.database.execute(
            "SELECT * FROM users WHERE telegram_id = ?", (telegram_id,)
        ).fetchone()
        return to_user(row)

    def list_users_with_permissions(self, permissions: list[Permission]) -> list[User]:
        if not permissions:
            return []
        placeholders = ", ".join("?" for _ in permissions)
        rows = self.database.execute(
            f"""SELECT DISTINCT users.* FROM users
                JOIN user_roles USING (telegram_id)
                JOIN role_permissions USING (role_id)
                JOIN permissions ON permissions.id = role_permissions.permission_id
                WHERE users.status = 'verified' AND permissions.name IN ({placeholders})
                ORDER BY users.telegram_id""",
            tuple(permissions),
        ).fetchall()
        return [user for row in rows if (user := to_user(row)) is not None]

    def has_permission(self, telegram_id: int, permission: str) -> bool:
        row = self.database.execute(
            """SELECT 1 FROM user_roles
               JOIN role_permissions USING (role_id)
               JOIN permissions ON permissions.id = role_permissions.permission_id
               WHERE user_roles.telegram_id = ? AND permissions.name = ? LIMIT 1""",
            (telegram_id, permission),
        ).fetchone()
        return row is not None

    def list_roles(self) -> list[RoleDefinition]:
        return self.roles.list_roles()

    def find_role_by_id(self, role_id: int) -> RoleDefinition | None:
        return self.roles.find_role_by_id(role_id)

    def create_role(self, name: str, description: str) -> RoleDefinition:
        return self.roles.create_role(name, description)

    def update_role(self, role_id: int, name: str, description: str) -> RoleDefinition:
        return self.roles.update_role(role_id, name, description)

    def delete_role(self, role_id: int) -> bool:
        return self.roles.delete_role(role_id)

    def count_role_members(self, role_id: int) -> int:
        return self.roles.count_role_members(role_id)

    def count_role_assignments(self, role_id: int) -> int:
        return self.roles.count_role_assignments(role_id)

    def list_permissions(self) -> list[PermissionDefinition]:
        return self.roles.list_permissions()

    def find_permission_by_id(self, permission_id: int) -> PermissionDefinition | None:
        return self.roles.find_permission_by_id(permission_id)

    def create_permission(self, name: str, description: str) -> PermissionDefinition:
        return self.roles.create_permission(name, description)

    def update_permission(
        self, permission_id: int, name: str, description: str
    ) -> PermissionDefinition:
        return self.roles.update_permission(permission_id, name, description)

    def delete_permission(self, permission_id: int) -> bool:
        return self.roles.delete_permission(permission_id)

    def set_role_permission_by_id(self, role_id: int, permission_id: int, enabled: bool) -> None:
        self.roles.set_role_permission_by_id(role_id, permission_id, enabled)

    def set_user_role(self, telegram_id: int, role_id: int, enabled: bool) -> None:
        self.roles.set_user_role(telegram_id, role_id, enabled)

    def list_user_roles(self, telegram_id: int) -> list[int]:
        return self.roles.list_user_roles(telegram_id)

    def has_pending_verification_request(self, telegram_id: int) -> bool:
        row = self.database.execute(
            "SELECT 1 FROM verification_requests WHERE telegram_id = ? AND status = 'pending'",
            (telegram_id,),
        ).fetchone()
        return row is not None

    def delete_pending_verification_request(self, telegram_id: int) -> bool:
        cursor = self.database.execute(
            "DELETE FROM verification_requests WHERE telegram_id = ? AND status = 'pending'",
            (telegram_id,),
        )
        return cursor.rowcount > 0

    def get_language(self, telegram_id: int) -> Language:
        return self.settings.get_language(telegram_id)

    def set_language(self, telegram_id: int, language: Language) -> None:
        self.settings.set_language(telegram_id, language)

    def register(
        self,
        telegram_id: int,
        username: str | None,
        first_name: str,
        last_name: str | None,
    ) -> User:
        now = utc_now_iso()
        with transaction(self.database):
            existing = self.find_by_telegram_id(telegram_id)
            if existing is None:
                self.database.execute(
                    """INSERT INTO users
                       (telegram_id, username, first_name, last_name, status,
                        created_at, updated_at)
                       VALUES (?, ?, ?, ?, 'pending', ?, ?)""",
                    (telegram_id, username, first_name, last_name, now, now),
                )
                self.database.execute(
                    "INSERT OR IGNORE INTO verification_requests (telegram_id) VALUES (?)",
                    (telegram_id,),
                )
            else:
                self.database.execute(
                    """UPDATE users SET username = ?, first_name = ?, last_name = ?, updated_at = ?
                       WHERE telegram_id = ?""",
                    (username, first_name, last_name, now, telegram_id),
                )
                if existing.status == "rejected":
                    self.database.execute(
                        "UPDATE users SET status = 'pending', updated_at = ? WHERE telegram_id = ?",
                        (now, telegram_id),
                    )
                    self.database.execute(
                        "INSERT OR IGNORE INTO verification_requests (telegram_id) VALUES (?)",
                        (telegram_id,),
                    )
                if existing.status == "pending":
                    self.database.execute(
                        "INSERT OR IGNORE INTO verification_requests (telegram_id) VALUES (?)",
                        (telegram_id,),
                    )
                if existing.status == "blocked":
                    return self.find_by_telegram_id(telegram_id)  # type: ignore[return-value]
            default_role = self.database.execute(
                "SELECT id FROM roles WHERE name = 'users'"
            ).fetchone()
            if default_role is None:
                raise ValueError("The default users role is missing from the initial schema.")
            has_assigned_role = self.database.execute(
                "SELECT 1 FROM user_roles WHERE telegram_id = ? LIMIT 1", (telegram_id,)
            ).fetchone()
            if has_assigned_role is None:
                self.database.execute(
                    "INSERT OR IGNORE INTO user_roles (telegram_id, role_id) VALUES (?, ?)",
                    (telegram_id, default_role["id"]),
                )
        user = self.find_by_telegram_id(telegram_id)
        if user is None:
            raise ValueError("Failed to load registered user.")
        return user

    def bootstrap_super_admin(
        self,
        telegram_id: int,
        username: str | None,
        first_name: str,
        last_name: str | None,
    ) -> User:
        now = utc_now_iso()
        with transaction(self.database):
            self.database.execute(
                """INSERT INTO users
                   (telegram_id, username, first_name, last_name, status, created_at, updated_at)
                   VALUES (?, ?, ?, ?, 'verified', ?, ?)
                   ON CONFLICT(telegram_id) DO UPDATE SET
                     username = excluded.username,
                     first_name = excluded.first_name,
                     last_name = excluded.last_name,
                     status = 'verified',
                     updated_at = excluded.updated_at""",
                (telegram_id, username, first_name, last_name, now, now),
            )
            role = self.database.execute(
                "SELECT id FROM roles WHERE name = 'super_admin'"
            ).fetchone()
            if role is None:
                raise ValueError("The super_admin role is missing from the initial schema.")
            self.database.execute("DELETE FROM user_roles WHERE telegram_id = ?", (telegram_id,))
            self.database.execute(
                "INSERT OR IGNORE INTO user_roles (telegram_id, role_id) VALUES (?, ?)",
                (telegram_id, role["id"]),
            )
        user = self.find_by_telegram_id(telegram_id)
        if user is None:
            raise ValueError("Failed to load bootstrapped administrator.")
        return user

    def set_status(self, telegram_id: int, status: UserStatus) -> User | None:
        now = utc_now_iso()
        with transaction(self.database):
            self.database.execute(
                "UPDATE users SET status = ?, updated_at = ? WHERE telegram_id = ?",
                (status, now, telegram_id),
            )
            if status != "pending":
                self.database.execute(
                    """UPDATE verification_requests
                       SET status = ?, reviewed_at = ?
                       WHERE telegram_id = ? AND status = 'pending'""",
                    (status, now, telegram_id),
                )
            else:
                self.database.execute(
                    "INSERT OR IGNORE INTO verification_requests (telegram_id) VALUES (?)",
                    (telegram_id,),
                )
        return self.find_by_telegram_id(telegram_id)

    def list_users(self, status: UserStatus, offset: int, limit: int) -> list[User]:
        rows = self.database.execute(
            """SELECT * FROM users WHERE status = ?
               ORDER BY created_at DESC, telegram_id ASC LIMIT ? OFFSET ?""",
            (status, limit, offset),
        ).fetchall()
        return [user for row in rows if (user := to_user(row)) is not None]

    def count_users(self, status: UserStatus) -> int:
        row = self.database.execute(
            "SELECT COUNT(*) AS count FROM users WHERE status = ?", (status,)
        ).fetchone()
        return int(row["count"])

    def list_pending_requests(self, offset: int, limit: int) -> list[PendingRequest]:
        rows = self.database.execute(
            """SELECT users.*, verification_requests.requested_at
               FROM verification_requests JOIN users USING (telegram_id)
               WHERE verification_requests.status = 'pending' AND users.status = 'pending'
               ORDER BY verification_requests.requested_at, users.telegram_id
               LIMIT ? OFFSET ?""",
            (limit, offset),
        ).fetchall()
        requests: list[PendingRequest] = []
        for row in rows:
            user = to_user(row)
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
                        requested_at=row["requested_at"],
                    )
                )
        return requests

    def count_pending_requests(self) -> int:
        row = self.database.execute(
            """SELECT COUNT(*) AS count FROM verification_requests
               JOIN users USING (telegram_id)
               WHERE verification_requests.status = 'pending' AND users.status = 'pending'"""
        ).fetchone()
        return int(row["count"])

    def get_time_zone(self, telegram_id: int) -> str:
        return self.settings.get_time_zone(telegram_id)

    def set_time_zone(self, telegram_id: int, time_zone: str) -> None:
        self.settings.set_time_zone(telegram_id, time_zone)

    def add_role_audit_entry(
        self,
        actor_telegram_id: int,
        target_telegram_id: int,
        action: str,
        role_name: str,
    ) -> None:
        self.database.execute(
            """INSERT INTO role_audit_logs
                 (actor_telegram_id, target_telegram_id, action, role_name)
               VALUES (?, ?, ?, ?)""",
            (actor_telegram_id, target_telegram_id, action, role_name),
        )

    def add_audit_entry(
        self, actor_telegram_id: int, target_telegram_id: int, action: AuditAction
    ) -> None:
        if action in ("role_grant", "role_revoke"):
            self.database.execute(
                """INSERT INTO role_audit_logs (actor_telegram_id, target_telegram_id, action)
                   VALUES (?, ?, ?)""",
                (actor_telegram_id, target_telegram_id, action),
            )
            return
        self.database.execute(
            """INSERT INTO audit_logs (actor_telegram_id, target_telegram_id, action)
               VALUES (?, ?, ?)""",
            (actor_telegram_id, target_telegram_id, action),
        )
