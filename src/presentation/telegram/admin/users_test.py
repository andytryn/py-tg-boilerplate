from pathlib import Path
from types import SimpleNamespace
from typing import Any

from src.application.user_service import UserService as ApplicationUserService
from src.domain.user import RoleDefinition, User
from src.infrastructure.sqlite.connection import open_connection
from src.infrastructure.sqlite.migration_runner import apply_migrations
from src.infrastructure.sqlite.user_repository import SqliteUserRepository
from src.presentation.telegram.admin.users import show_user_roles

MIGRATIONS = Path(__file__).resolve().parents[4] / "db" / "migrations"


class FakeQuery:
    def __init__(self, result: dict[str, Any]) -> None:
        self.result = result

    async def answer(self, text: str | None = None, show_alert: bool = False) -> None:
        self.result["answers"].append({"text": text, "show_alert": show_alert})

    async def edit_message_text(
        self,
        text: str,
        parse_mode: str | None = None,
        reply_markup: Any = None,
    ) -> None:
        self.result["text"] = text
        rows = [
            [(button.text, button.callback_data) for button in row]
            for row in (reply_markup.inline_keyboard if reply_markup is not None else [])
        ]
        self.result["rows"] = rows
        self.result["buttons"] = [button for row in rows for button in row]


def create_context() -> tuple[Any, dict[str, Any]]:
    result: dict[str, Any] = {"text": "", "buttons": [], "rows": [], "answers": []}
    query = FakeQuery(result)
    update = SimpleNamespace(
        effective_user=SimpleNamespace(id=100),
        effective_chat=SimpleNamespace(type="private"),
        callback_query=query,
    )
    return update, result


def create_users(roles: list[dict[str, Any]]) -> Any:
    target = User(
        telegram_id=200,
        username=None,
        first_name="Johnny",
        last_name=None,
        status="verified",
        created_at="2026-01-01T00:00:00.000Z",
        updated_at="2026-01-01T00:00:00.000Z",
    )

    class FakeUsers:
        def can_assign_user_roles(self, telegram_id: int) -> bool:
            return True

        def get_language(self, telegram_id: int) -> str:
            return "id"

        def find_by_telegram_id(self, telegram_id: int) -> User:
            return target

        def list_assigned_roles(self, actor_id: int, telegram_id: int) -> list[int]:
            return [4]

        def list_roles(self, actor_id: int, menu_permission: str) -> list[RoleDefinition]:
            return [
                RoleDefinition(id=role["id"], name=role["name"], description="", permissions=[])
                for role in roles
            ]

    return FakeUsers()


async def test_shows_assignable_custom_roles_and_current_assignment_state() -> None:
    update, result = create_context()
    await show_user_roles(
        update,
        create_users(
            [
                {"id": 1, "name": "super_admin"},
                {"id": 2, "name": "users"},
                {"id": 3, "name": "support_agent"},
                {"id": 4, "name": "content_editor"},
            ]
        ),
        200,
        0,
    )

    assert result["text"] == "🎭 Atur Peran\n\nPilih peran untuk Johnny."
    assert result["buttons"] == [
        ("➕ support_agent", "admin:userrole:3:200:0"),
        ("✅ content_editor", "admin:userrole:4:200:0"),
        ("⬅️ Kembali", "admin:user:200:verified:0"),
        ("🏠 Menu Utama", "menu:home"),
    ]
    assert result["rows"][-1] == [
        ("⬅️ Kembali", "admin:user:200:verified:0"),
        ("🏠 Menu Utama", "menu:home"),
    ]


async def test_explains_when_no_assignable_custom_roles_exist() -> None:
    update, result = create_context()
    await show_user_roles(
        update,
        create_users([{"id": 1, "name": "super_admin"}, {"id": 2, "name": "users"}]),
        200,
        0,
    )

    assert result["text"] == (
        "🎭 Atur Peran\n\nPilih peran untuk Johnny.\n\n"
        "Belum ada peran kustom yang dapat diberikan kepada pengguna ini."
    )
    assert result["buttons"] == [
        ("⬅️ Kembali", "admin:user:200:verified:0"),
        ("🏠 Menu Utama", "menu:home"),
    ]
    assert result["rows"] == [
        [("⬅️ Kembali", "admin:user:200:verified:0"), ("🏠 Menu Utama", "menu:home")]
    ]


async def test_lists_and_assigns_custom_role_through_real_application_and_sqlite() -> None:
    database = open_connection(":memory:")
    apply_migrations(database, MIGRATIONS)
    users = ApplicationUserService(SqliteUserRepository(database), 100)
    users.register(100, None, "Admin", None)
    users.register(200, None, "Johnny", None)
    users.moderate(100, 200, "verify")
    moderator = users.create_role(100, "moderator", "Moderate account activity")
    update, result = create_context()

    await show_user_roles(update, users, 200, 0)
    button = next(
        (item for item in result["buttons"] if item[1] == f"admin:userrole:{moderator.id}:200:0"),
        None,
    )
    assert button == ("➕ moderator", f"admin:userrole:{moderator.id}:200:0")

    users.assign_role(100, 200, moderator.id)
    await show_user_roles(update, users, 200, 0)
    button = next(
        (item for item in result["buttons"] if item[1] == f"admin:userrole:{moderator.id}:200:0"),
        None,
    )
    assert button == ("✅ moderator", f"admin:userrole:{moderator.id}:200:0")
    assert users.list_assigned_roles(100, 200) == [moderator.id]
    database.close()
