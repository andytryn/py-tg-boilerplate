from aiogram import Router

from src.application.user_service import UserService
from src.presentation.telegram.admin.permission_handlers import register_permission_handlers
from src.presentation.telegram.admin.role_assignment_handlers import (
    register_role_assignment_handlers,
)
from src.presentation.telegram.admin.role_handlers import register_role_handlers
from src.presentation.telegram.admin.role_permission_handlers import (
    register_role_permission_handlers,
)


def register_catalog_handlers(router: Router, users: UserService) -> None:
    register_role_handlers(router, users)
    register_permission_handlers(router, users)
    register_role_assignment_handlers(router, users)
    register_role_permission_handlers(router, users)
