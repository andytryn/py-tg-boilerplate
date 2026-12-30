from pathlib import Path

import pytest

from src.infrastructure.sqlite.connection import open_connection
from src.infrastructure.sqlite.migration_runner import apply_migration_file, apply_migrations
from src.infrastructure.sqlite.role_repository import SqliteRoleRepository
from src.infrastructure.sqlite.user_repository import SqliteUserRepository

MIGRATIONS = Path(__file__).resolve().parents[3] / "db" / "migrations"


def test_persists_protected_roles_and_verified_user_assignments() -> None:
    database = open_connection(":memory:")
    apply_migrations(database, MIGRATIONS)
    users = SqliteUserRepository(database)
    roles = SqliteRoleRepository(database)
    users.bootstrap_super_admin(100, None, "Admin", None)
    users.register(200, None, "Verified", None)
    users.set_status(200, "verified")
    users.register(300, None, "Pending", None)

    role = roles.create_role("content_editor", "Edit content")
    replacement = roles.create_role("support_agent", "Support verified users")
    permission = roles.create_permission("content:edit", "Edit content")
    super_admin_role = roles.find_role_by_id(1)
    assert super_admin_role is not None and permission.name in super_admin_role.permissions
    roles.set_role_permission_by_id(role.id, permission.id, True)
    edited_role = roles.find_role_by_id(role.id)
    assert edited_role is not None and permission.name in edited_role.permissions

    roles.set_user_role(200, role.id, True)
    assert roles.list_user_roles(200) == [role.id]
    users.register(200, None, "Updated", None)
    assert roles.list_user_roles(200) == [role.id]
    roles.set_user_role(200, replacement.id, True)
    assert roles.list_user_roles(200) == [replacement.id]
    assert roles.count_role_assignments(role.id) == 0
    roles.set_user_role(200, role.id, True)
    assert roles.list_user_roles(200) == [role.id]
    assert roles.count_role_assignments(role.id) == 1
    assert roles.count_role_members(role.id) == 1
    with pytest.raises(ValueError, match="(?i)verified accounts"):
        roles.set_user_role(300, role.id, True)

    with pytest.raises(ValueError, match="(?i)super_admin role cannot be deleted"):
        roles.delete_role(1)
    with pytest.raises(ValueError, match="(?i)users role cannot be renamed"):
        roles.update_role(2, "members", "Changed")
    with pytest.raises(ValueError, match="(?i)users role"):
        roles.set_role_permission_by_id(2, permission.id, True)
    with pytest.raises(ValueError, match="(?i)remove this role from all users"):
        roles.delete_role(role.id)

    roles.set_user_role(200, role.id, False)
    assert roles.list_user_roles(200) == [2]
    assert roles.delete_role(replacement.id) is True
    assert roles.delete_role(role.id) is True
    assert roles.delete_permission(permission.id) is True
    database.close()


def test_normalizes_legacy_assignments_to_one_role_per_user() -> None:
    database = open_connection(":memory:")
    database.executescript(
        """
        CREATE TABLE schema_migrations (version TEXT PRIMARY KEY);
        CREATE TABLE users (telegram_id INTEGER PRIMARY KEY);
        CREATE TABLE roles (id INTEGER PRIMARY KEY, name TEXT NOT NULL);
        CREATE TABLE user_roles (
          telegram_id INTEGER NOT NULL,
          role_id INTEGER NOT NULL,
          PRIMARY KEY (telegram_id, role_id)
        );
        INSERT INTO schema_migrations (version) VALUES
          ('20261202000005_create_user_roles:001-create-table'),
          ('20261202000005_create_user_roles:002-assign-default-users-role');
        INSERT INTO users VALUES (100), (200);
        INSERT INTO roles VALUES (1, 'super_admin'), (2, 'users'), (3, 'moderator'), (4, 'support');
        INSERT INTO user_roles VALUES (100, 1), (100, 2), (200, 2), (200, 3), (200, 4);
        """
    )
    try:
        apply_migration_file(database, MIGRATIONS / "20261202000005_create_user_roles.sql")
        rows = database.execute(
            "SELECT telegram_id, role_id FROM user_roles ORDER BY telegram_id"
        ).fetchall()
        assert [dict(row) for row in rows] == [
            {"telegram_id": 100, "role_id": 1},
            {"telegram_id": 200, "role_id": 3},
        ]
        with pytest.raises(Exception, match="(?i)UNIQUE constraint failed"):
            database.execute("INSERT INTO user_roles VALUES (200, 4)")
    finally:
        database.close()
