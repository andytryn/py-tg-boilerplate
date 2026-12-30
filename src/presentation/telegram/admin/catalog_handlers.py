from typing import Any

from src.presentation.telegram.admin.permission_handlers import register_permission_handlers
from src.presentation.telegram.admin.role_assignment_handlers import (
    register_role_assignment_handlers,
)
from src.presentation.telegram.admin.role_handlers import register_role_handlers
from src.presentation.telegram.admin.role_permission_handlers import (
    register_role_permission_handlers,
)


def register_catalog_handlers(application: Any, users: Any) -> None:
    register_role_handlers(application, users)
    register_permission_handlers(application, users)
    register_role_assignment_handlers(application, users)
    register_role_permission_handlers(application, users)
