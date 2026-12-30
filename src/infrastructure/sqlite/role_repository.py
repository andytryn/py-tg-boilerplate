import sqlite3

from src.domain.user import PermissionDefinition, RoleDefinition
from src.infrastructure.sqlite.connection import transaction


class SqliteRoleRepository:
    def __init__(self, database: sqlite3.Connection) -> None:
        self.database = database

    def list_roles(self) -> list[RoleDefinition]:
        rows = self.database.execute(
            """SELECT roles.id, roles.name, roles.description, permissions.name AS permission
               FROM roles LEFT JOIN role_permissions ON role_permissions.role_id = roles.id
               LEFT JOIN permissions ON permissions.id = role_permissions.permission_id
               ORDER BY roles.name, permissions.name"""
        ).fetchall()
        roles: dict[int, RoleDefinition] = {}
        for row in rows:
            role = roles.get(row["id"])
            if role is None:
                role = RoleDefinition(
                    id=row["id"],
                    name=row["name"],
                    description=row["description"],
                    permissions=[],
                )
                roles[role.id] = role
            if row["permission"]:
                role.permissions.append(row["permission"])
        return list(roles.values())

    def find_role_by_id(self, role_id: int) -> RoleDefinition | None:
        return next((role for role in self.list_roles() if role.id == role_id), None)

    def create_role(self, name: str, description: str) -> RoleDefinition:
        cursor = self.database.execute(
            "INSERT INTO roles (name, description) VALUES (?, ?)", (name, description)
        )
        role = self.find_role_by_id(int(cursor.lastrowid or 0))
        if role is None:
            raise ValueError("Failed to load created role.")
        return role

    def update_role(self, role_id: int, name: str, description: str) -> RoleDefinition:
        existing = self.database.execute(
            "SELECT name FROM roles WHERE id = ?", (role_id,)
        ).fetchone()
        if existing is None:
            raise ValueError("Role not found.")
        if existing["name"] in ("super_admin", "users"):
            raise ValueError(f"The {existing['name']} role cannot be renamed or edited.")
        self.database.execute(
            "UPDATE roles SET name = ?, description = ? WHERE id = ?",
            (name, description, role_id),
        )
        role = self.find_role_by_id(role_id)
        if role is None:
            raise ValueError("Role not found.")
        return role

    def delete_role(self, role_id: int) -> bool:
        with transaction(self.database):
            role = self.database.execute(
                "SELECT name FROM roles WHERE id = ?", (role_id,)
            ).fetchone()
            if role is None:
                return False
            if role["name"] in ("super_admin", "users"):
                raise ValueError(f"The {role['name']} role cannot be deleted.")
            assignment = self.database.execute(
                "SELECT 1 FROM user_roles WHERE role_id = ? LIMIT 1", (role_id,)
            ).fetchone()
            if assignment is not None:
                raise ValueError("Remove this role from all users before deleting it.")
            cursor = self.database.execute("DELETE FROM roles WHERE id = ?", (role_id,))
            return cursor.rowcount > 0

    def count_role_members(self, role_id: int) -> int:
        row = self.database.execute(
            """SELECT COUNT(*) AS count FROM user_roles
               JOIN users ON users.telegram_id = user_roles.telegram_id
               WHERE user_roles.role_id = ? AND users.status = 'verified'""",
            (role_id,),
        ).fetchone()
        return int(row["count"])

    def count_role_assignments(self, role_id: int) -> int:
        row = self.database.execute(
            "SELECT COUNT(*) AS count FROM user_roles WHERE role_id = ?", (role_id,)
        ).fetchone()
        return int(row["count"])

    def list_permissions(self) -> list[PermissionDefinition]:
        rows = self.database.execute(
            "SELECT id, name, description FROM permissions ORDER BY name"
        ).fetchall()
        return [
            PermissionDefinition(id=row["id"], name=row["name"], description=row["description"])
            for row in rows
        ]

    def find_permission_by_id(self, permission_id: int) -> PermissionDefinition | None:
        row = self.database.execute(
            "SELECT id, name, description FROM permissions WHERE id = ?", (permission_id,)
        ).fetchone()
        if row is None:
            return None
        return PermissionDefinition(id=row["id"], name=row["name"], description=row["description"])

    def create_permission(self, name: str, description: str) -> PermissionDefinition:
        with transaction(self.database):
            cursor = self.database.execute(
                "INSERT INTO permissions (name, description) VALUES (?, ?)", (name, description)
            )
            permission_id = int(cursor.lastrowid or 0)
            self.database.execute(
                """INSERT OR IGNORE INTO role_permissions (role_id, permission_id)
                   SELECT roles.id, ? FROM roles WHERE roles.name = 'super_admin'""",
                (permission_id,),
            )
            permission = self.find_permission_by_id(permission_id)
            if permission is None:
                raise ValueError("Failed to load created permission.")
            return permission

    def update_permission(
        self, permission_id: int, name: str, description: str
    ) -> PermissionDefinition:
        self.database.execute(
            "UPDATE permissions SET name = ?, description = ? WHERE id = ?",
            (name, description, permission_id),
        )
        permission = self.find_permission_by_id(permission_id)
        if permission is None:
            raise ValueError("Permission not found.")
        return permission

    def delete_permission(self, permission_id: int) -> bool:
        cursor = self.database.execute("DELETE FROM permissions WHERE id = ?", (permission_id,))
        return cursor.rowcount > 0

    def set_role_permission_by_id(self, role_id: int, permission_id: int, enabled: bool) -> None:
        with transaction(self.database):
            role = self.database.execute(
                "SELECT id, name FROM roles WHERE id = ?", (role_id,)
            ).fetchone()
            permission = self.database.execute(
                "SELECT name FROM permissions WHERE id = ?", (permission_id,)
            ).fetchone()
            if role is None or permission is None:
                raise ValueError("Role or permission was not found.")
            if role["name"] in ("super_admin", "users"):
                raise ValueError(f"The {role['name']} role permissions cannot be changed.")
            if enabled and permission["name"] == "roles:manage":
                raise ValueError(
                    "Role management is restricted to the configured super administrator."
                )
            if not enabled and permission["name"] == "verification:read":
                assigned_verified_user = self.database.execute(
                    """SELECT 1 FROM user_roles
                       JOIN users USING (telegram_id)
                       WHERE user_roles.role_id = ? AND users.status = 'verified' LIMIT 1""",
                    (role_id,),
                ).fetchone()
                if assigned_verified_user is not None:
                    raise ValueError("Assigned users must retain permission to view Admin Panel.")
            if enabled:
                self.database.execute(
                    "INSERT OR IGNORE INTO role_permissions (role_id, permission_id) VALUES (?, ?)",
                    (role_id, permission_id),
                )
            else:
                self.database.execute(
                    "DELETE FROM role_permissions WHERE role_id = ? AND permission_id = ?",
                    (role_id, permission_id),
                )

    def set_user_role(self, telegram_id: int, role_id: int, enabled: bool) -> None:
        if enabled:
            role = self.database.execute(
                "SELECT name FROM roles WHERE id = ?", (role_id,)
            ).fetchone()
            if role is None:
                raise ValueError("Role not found.")
            if role["name"] == "super_admin":
                raise ValueError(
                    "The super_admin role is assigned only through configured bootstrap."
                )
            if role["name"] == "users":
                raise ValueError(
                    "The default users role is assigned automatically during registration."
                )
            with transaction(self.database):
                user = self.database.execute(
                    """SELECT users.status,
                              EXISTS (
                                SELECT 1 FROM user_roles
                                JOIN roles ON roles.id = user_roles.role_id
                                WHERE user_roles.telegram_id = users.telegram_id
                                  AND roles.name = 'super_admin'
                              ) AS is_super_admin
                       FROM users WHERE users.telegram_id = ?""",
                    (telegram_id,),
                ).fetchone()
                if user is None or user["status"] != "verified":
                    raise ValueError("Only verified accounts can receive a role.")
                if user["is_super_admin"]:
                    raise ValueError("The configured super administrator role cannot be changed.")
                self.database.execute(
                    "DELETE FROM user_roles WHERE telegram_id = ?", (telegram_id,)
                )
                self.database.execute(
                    "INSERT INTO user_roles (telegram_id, role_id) VALUES (?, ?)",
                    (telegram_id, role_id),
                )
            return

        with transaction(self.database):
            role = self.database.execute(
                "SELECT name FROM roles WHERE id = ?", (role_id,)
            ).fetchone()
            if role is None:
                raise ValueError("Role not found.")
            if role["name"] == "users":
                raise ValueError("The users role cannot be removed from an account.")
            if role["name"] == "super_admin":
                raise ValueError(
                    "The super_admin role can only be removed through configured bootstrap."
                )
            user = self.database.execute(
                """SELECT EXISTS (
                     SELECT 1 FROM user_roles
                     JOIN roles ON roles.id = user_roles.role_id
                     WHERE user_roles.telegram_id = users.telegram_id
                       AND roles.name = 'super_admin'
                   ) AS is_super_admin
                   FROM users WHERE users.telegram_id = ?""",
                (telegram_id,),
            ).fetchone()
            if user is None:
                raise ValueError("User not found.")
            if user["is_super_admin"]:
                raise ValueError("The configured super administrator role cannot be changed.")
            self.database.execute(
                "DELETE FROM user_roles WHERE telegram_id = ? AND role_id = ?",
                (telegram_id, role_id),
            )
            remaining = self.database.execute(
                "SELECT 1 FROM user_roles WHERE telegram_id = ? LIMIT 1", (telegram_id,)
            ).fetchone()
            if remaining is None:
                default_role = self.database.execute(
                    "SELECT id FROM roles WHERE name = 'users'"
                ).fetchone()
                if default_role is None:
                    raise ValueError("The default users role is missing from the initial schema.")
                self.database.execute(
                    "INSERT INTO user_roles (telegram_id, role_id) VALUES (?, ?)",
                    (telegram_id, default_role["id"]),
                )

    def list_user_roles(self, telegram_id: int) -> list[int]:
        rows = self.database.execute(
            "SELECT role_id FROM user_roles WHERE telegram_id = ?", (telegram_id,)
        ).fetchall()
        return [int(row["role_id"]) for row in rows]
