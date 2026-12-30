from pathlib import Path

import pytest

from src.domain.user import PERMISSION_VALUES
from src.infrastructure.sqlite.connection import open_connection
from src.infrastructure.sqlite.migration_runner import apply_migration_file, apply_migrations
from src.infrastructure.sqlite.user_repository import SqliteUserRepository

MIGRATIONS = Path(__file__).resolve().parents[3] / "db" / "migrations"


def test_removes_legacy_roles_and_seeds_protected_roles_and_permissions() -> None:
    database = open_connection(":memory:")
    database.executescript(
        """
        CREATE TABLE schema_migrations (
          version TEXT PRIMARY KEY,
          applied_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
        );
        CREATE TABLE users (telegram_id INTEGER PRIMARY KEY, status TEXT NOT NULL);
        CREATE TABLE roles (
          id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, description TEXT NOT NULL
        );
        CREATE TABLE permissions (
          id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, description TEXT NOT NULL
        );
        CREATE TABLE user_roles (
          telegram_id INTEGER NOT NULL REFERENCES users (telegram_id),
          role_id INTEGER NOT NULL REFERENCES roles (id) ON DELETE CASCADE,
          PRIMARY KEY (telegram_id, role_id)
        );
        CREATE TABLE role_permissions (
          role_id INTEGER NOT NULL REFERENCES roles (id) ON DELETE CASCADE,
          permission_id INTEGER NOT NULL REFERENCES permissions (id) ON DELETE CASCADE,
          PRIMARY KEY (role_id, permission_id)
        );
        INSERT INTO users VALUES (200, 'verified');
        INSERT INTO roles VALUES
          (1, 'super_admin', 'Full access'),
          (2, 'moderator', 'Review users'),
          (3, 'reviewer', 'Review users');
        INSERT INTO permissions VALUES
          (1, 'verification:read', 'View requests'),
          (2, 'verification:verify', 'Verify accounts'),
          (3, 'verification:reject', 'Reject accounts'),
          (4, 'settings:panel', 'Open settings'),
          (5, 'settings:timezone', 'Change time zone'),
          (6, 'settings:language', 'Change language');
        INSERT INTO user_roles VALUES (200, 2), (200, 3);
        INSERT INTO role_permissions VALUES (2, 1), (2, 2), (2, 3), (3, 1), (3, 2), (3, 3);
        INSERT INTO schema_migrations (version) VALUES
          ('20261202000003_create_roles:001-create-table'),
          ('20261202000003_create_roles:002-seed-default-roles'),
          ('20261202000003_create_roles:003-rename-moderator-to-reviewer');
        """
    )
    apply_migration_file(database, MIGRATIONS / "20261202000003_create_roles.sql")
    apply_migration_file(database, MIGRATIONS / "20261202000006_create_role_permissions.sql")
    apply_migration_file(database, MIGRATIONS / "20261202000005_create_user_roles.sql")
    repository = SqliteUserRepository(database)

    assert all(role.name not in ("moderator", "reviewer") for role in repository.list_roles())
    users_role = next(role for role in repository.list_roles() if role.name == "users")
    assert repository.list_user_roles(200) == [users_role.id]
    assert users_role.permissions == [
        "settings:language",
        "settings:panel",
        "settings:timezone",
    ]
    assert [role.name for role in repository.list_roles()] == ["super_admin", "users"]
    read_permission = next(
        item for item in repository.list_permissions() if item.name == "verification:read"
    )
    panel_permission = next(
        item for item in repository.list_permissions() if item.name == "settings:panel"
    )
    with pytest.raises(Exception, match="(?i)users role cannot receive this permission"):
        database.execute(
            "INSERT INTO role_permissions (role_id, permission_id) VALUES (?, ?)",
            (users_role.id, read_permission.id),
        )
    with pytest.raises(Exception, match="(?i)users role permissions cannot be changed"):
        database.execute(
            "DELETE FROM role_permissions WHERE role_id = ? AND permission_id = ?",
            (users_role.id, panel_permission.id),
        )
    with pytest.raises(Exception, match="(?i)users role cannot be changed"):
        database.execute(
            "UPDATE roles SET description = ? WHERE id = ?", ("changed", users_role.id)
        )
    with pytest.raises(Exception, match="(?i)users role cannot be deleted"):
        database.execute("DELETE FROM roles WHERE id = ?", (users_role.id,))
    count = database.execute(
        """SELECT COUNT(*) AS count FROM role_permissions
           JOIN roles ON roles.id = role_permissions.role_id
           WHERE roles.name = 'users'"""
    ).fetchone()
    assert count["count"] == 3
    database.close()


def test_upgrades_legacy_database_through_table_own_migration_file() -> None:
    database = open_connection(":memory:")
    database.executescript(
        """
        CREATE TABLE users (telegram_id INTEGER PRIMARY KEY);
        CREATE TABLE audit_logs (
          id INTEGER PRIMARY KEY,
          actor_telegram_id INTEGER NOT NULL REFERENCES users (telegram_id),
          target_telegram_id INTEGER NOT NULL REFERENCES users (telegram_id),
          action TEXT NOT NULL CHECK (
            action IN (
              'verify', 'reject', 'unverify', 'block', 'unblock', 'role_grant', 'role_revoke'
            )
          ),
          created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
        );
        CREATE INDEX audit_logs_target_created_at_idx
          ON audit_logs (target_telegram_id, created_at);
        INSERT INTO users (telegram_id) VALUES (100), (200);
        INSERT INTO audit_logs (actor_telegram_id, target_telegram_id, action)
        VALUES (100, 200, 'verify');
        CREATE TABLE schema_migrations (
          version TEXT PRIMARY KEY,
          applied_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
        );
        INSERT INTO schema_migrations (version) VALUES
          ('20261202000008_create_audit_logs:001-create-table'),
          ('20261202000008_create_audit_logs:002-index-target-created');
        """
    )
    apply_migration_file(database, MIGRATIONS / "20261202000008_create_audit_logs.sql")
    database.executescript(
        """
        CREATE TABLE role_audit_logs (
          id INTEGER PRIMARY KEY,
          actor_telegram_id INTEGER NOT NULL REFERENCES users (telegram_id),
          target_telegram_id INTEGER NOT NULL REFERENCES users (telegram_id),
          action TEXT NOT NULL CHECK (action IN ('role_grant', 'role_revoke')),
          created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
        );
        CREATE INDEX role_audit_logs_target_created_at_idx
          ON role_audit_logs (target_telegram_id, created_at);
        INSERT INTO role_audit_logs (actor_telegram_id, target_telegram_id, action)
        VALUES (100, 200, 'role_grant');
        INSERT INTO schema_migrations (version) VALUES
          ('20261202000009_create_role_audit_logs:001-create-table'),
          ('20261202000009_create_role_audit_logs:002-index-target-created');
        """
    )
    apply_migration_file(database, MIGRATIONS / "20261202000009_create_role_audit_logs.sql")
    role_row = database.execute("SELECT role_name FROM role_audit_logs").fetchone()
    assert role_row["role_name"] == ""

    database.execute(
        "INSERT INTO audit_logs (actor_telegram_id, target_telegram_id, action) VALUES (?, ?, ?)",
        (100, 200, "delete_request"),
    )
    actions = [
        row["action"] for row in database.execute("SELECT action FROM audit_logs ORDER BY id")
    ]
    assert actions == ["verify", "delete_request"]
    database.close()


def test_persists_dynamic_catalog_assignments_cascades_and_audit() -> None:
    database = open_connection(":memory:")
    apply_migrations(database, MIGRATIONS)
    repository = SqliteUserRepository(database)
    repository.bootstrap_super_admin(100, None, "Admin", None)
    repository.register(200, None, "User", None)
    users_role = next(role for role in repository.list_roles() if role.name == "users")
    repository.set_status(200, "verified")

    role = repository.create_role("content_editor", "Edit content")
    permission = repository.create_permission("content:edit", "Edit published content")
    panel_permission = next(
        item for item in repository.list_permissions() if item.name == "verification:read"
    )
    verify_permission = next(
        item for item in repository.list_permissions() if item.name == "verification:verify"
    )
    super_admin_role = next(item for item in repository.list_roles() if item.name == "super_admin")
    assert permission.name in super_admin_role.permissions
    repository.set_role_permission_by_id(role.id, permission.id, True)
    repository.set_role_permission_by_id(role.id, panel_permission.id, True)
    repository.set_role_permission_by_id(role.id, verify_permission.id, True)
    repository.set_user_role(200, role.id, True)
    repository.add_role_audit_entry(100, 200, "role_grant", role.name)
    found_role = repository.find_role_by_id(role.id)
    assert found_role is not None and permission.name in found_role.permissions
    super_admin_role = next(item for item in repository.list_roles() if item.name == "super_admin")
    assert permission.name in super_admin_role.permissions
    assert repository.list_user_roles(200) == [role.id]
    assert repository.count_role_assignments(role.id) == 1
    with pytest.raises(ValueError, match="(?i)remove this role from all users"):
        repository.delete_role(role.id)
    with pytest.raises(ValueError, match="(?i)retain permission"):
        repository.set_role_permission_by_id(role.id, panel_permission.id, False)
    repository.set_status(200, "pending")
    repository.set_user_role(200, role.id, False)
    assert repository.list_user_roles(200) == [users_role.id]
    repository.set_user_role(200, role.id, False)
    assert repository.list_user_roles(200) == [users_role.id]
    audit_row = database.execute(
        "SELECT role_name FROM role_audit_logs WHERE target_telegram_id = 200"
    ).fetchone()
    assert audit_row["role_name"] == "content_editor"

    repository.set_role_permission_by_id(role.id, panel_permission.id, False)
    repository.set_user_role(200, role.id, False)
    with pytest.raises(ValueError, match="(?i)users role cannot be removed"):
        repository.set_user_role(200, users_role.id, False)
    repository.update_role(role.id, "editor_team", "Updated role")
    repository.update_permission(permission.id, "content:publish", "Publish content")
    updated = repository.find_permission_by_id(permission.id)
    assert updated is not None and updated.name == "content:publish"
    assert repository.delete_permission(permission.id) is True
    future_permission = repository.create_permission("future:menu", "Open a future menu")
    super_admin_role = next(item for item in repository.list_roles() if item.name == "super_admin")
    assert future_permission.name in super_admin_role.permissions
    assert repository.delete_permission(future_permission.id) is True
    assert repository.delete_role(role.id) is True
    assert repository.find_role_by_id(role.id) is None
    database.close()


def test_applies_initial_schema_and_persists_registration_permissions_settings_audit() -> None:
    database = open_connection(":memory:")
    apply_migrations(database, MIGRATIONS)
    applied_count = database.execute("SELECT COUNT(*) AS count FROM schema_migrations").fetchone()[
        "count"
    ]
    apply_migrations(database, MIGRATIONS)
    assert (
        database.execute("SELECT COUNT(*) AS count FROM schema_migrations").fetchone()["count"]
        == applied_count
    )
    repository = SqliteUserRepository(database)

    admin = repository.bootstrap_super_admin(100, "root", "Root", None)
    member = repository.register(200, "member", "Member", "Account")
    assert admin.status == "verified"
    assert member.status == "pending"
    users_role = next(role for role in repository.list_roles() if role.name == "users")
    assert repository.list_user_roles(200) == [users_role.id]
    assert repository.has_permission(100, "verification:read") is True
    assert repository.has_permission(200, "verification:read") is False
    assert repository.has_permission(200, "verification:verify") is False
    assert repository.has_permission(200, "settings:panel") is True
    repository.set_status(200, "verified")
    assert repository.has_permission(200, "settings:panel") is True
    assert repository.has_permission(200, "settings:timezone") is True
    assert repository.has_permission(200, "settings:language") is True
    assert repository.has_permission(200, "admin:panel") is False
    assert repository.has_permission(200, "admin:users") is False
    repository.set_status(200, "pending")
    panel_permission = next(
        item for item in repository.list_permissions() if item.name == "verification:read"
    )
    super_admin_role = next(item for item in repository.list_roles() if item.name == "super_admin")
    assert len(super_admin_role.permissions) == len(PERMISSION_VALUES)
    with pytest.raises(ValueError, match="(?i)super_admin role permissions cannot be changed"):
        repository.set_role_permission_by_id(super_admin_role.id, panel_permission.id, False)
    with pytest.raises(ValueError, match="(?i)users role cannot be deleted"):
        repository.delete_role(users_role.id)
    with pytest.raises(ValueError, match="(?i)users role permissions cannot be changed"):
        repository.set_role_permission_by_id(users_role.id, panel_permission.id, True)
    with pytest.raises(ValueError, match="(?i)users role cannot be renamed"):
        repository.update_role(users_role.id, "members", "Other")
    assert repository.list_users_with_permissions(
        ["verification:verify", "verification:reject"]
    ) == [admin]
    assert repository.count_pending_requests() == 1
    assert repository.list_pending_requests(0, 5)[0].telegram_id == 200
    assert repository.has_pending_verification_request(200) is True
    assert repository.delete_pending_verification_request(200) is True
    found = repository.find_by_telegram_id(200)
    assert found is not None and found.status == "pending"
    assert repository.count_pending_requests() == 0
    repository.register(200, "member", "Member", "Account")
    assert repository.list_user_roles(200) == [users_role.id]
    assert repository.has_pending_verification_request(200) is True
    assert repository.count_pending_requests() == 1

    repository.set_time_zone(200, "Europe/London")
    assert repository.get_time_zone(200) == "Europe/London"
    assert repository.get_language(200) == "id"
    repository.set_language(200, "en")
    assert repository.get_language(200) == "en"
    assert len(repository.list_roles()) == 2
    approval_role = repository.create_role("account_approver", "Review requests")
    block_permission = next(
        item for item in repository.list_permissions() if item.name == "users:block"
    )
    verify_permission = next(
        item for item in repository.list_permissions() if item.name == "verification:verify"
    )
    assert repository.count_role_members(super_admin_role.id) == 1
    assert len(repository.list_permissions()) == len(PERMISSION_VALUES)
    assert repository.list_user_roles(200) == [users_role.id]
    assert repository.has_permission(200, "verification:read") is False
    repository.set_role_permission_by_id(approval_role.id, block_permission.id, True)
    repository.set_role_permission_by_id(approval_role.id, verify_permission.id, True)
    approval_found = repository.find_role_by_id(approval_role.id)
    assert approval_found is not None and "users:block" in approval_found.permissions
    repository.set_role_permission_by_id(approval_role.id, block_permission.id, False)
    repository.set_status(200, "verified")
    repository.set_user_role(200, approval_role.id, True)
    with pytest.raises(ValueError, match="(?i)retain permission"):
        repository.set_role_permission_by_id(approval_role.id, panel_permission.id, False)
    assert repository.get_time_zone(100) == "Asia/Jakarta"
    assert repository.has_permission(200, "verification:verify") is True
    repository.add_audit_entry(100, 200, "role_grant")
    repository.add_audit_entry(100, 200, "verify")
    repository.add_audit_entry(100, 200, "delete_request")
    assert (
        database.execute(
            "SELECT COUNT(*) AS count FROM audit_logs WHERE action = 'verify'"
        ).fetchone()["count"]
        == 1
    )
    assert (
        database.execute(
            "SELECT COUNT(*) AS count FROM audit_logs WHERE action = 'delete_request'"
        ).fetchone()["count"]
        == 1
    )
    repository.set_status(200, "pending")
    repository.set_user_role(200, approval_role.id, False)
    assert repository.has_permission(200, "verification:verify") is False
    repository.set_status(200, "verified")
    repository.set_user_role(200, approval_role.id, True)

    repository.set_status(200, "verified")
    assert repository.count_pending_requests() == 0
    found = repository.find_by_telegram_id(200)
    assert found is not None and found.status == "verified"
    repository.set_status(200, "blocked")
    repository.register(200, "member-new", "Still blocked", None)
    found = repository.find_by_telegram_id(200)
    assert found is not None and found.status == "blocked"
    assert repository.count_pending_requests() == 0
    assert (
        database.execute("SELECT COUNT(*) AS count FROM role_audit_logs").fetchone()["count"] == 1
    )
    assert database.execute("SELECT COUNT(*) AS count FROM audit_logs").fetchone()["count"] == 2
    database.close()
