import os

RESTART_CHAT_ENV = "BOT_RESTART_CHAT_ID"
RESTART_MESSAGE_ENV = "BOT_RESTART_MESSAGE_ID"


def set_restart_notice(chat_id: int, message_id: int | None = None) -> None:
    os.environ[RESTART_CHAT_ENV] = str(chat_id)
    if message_id is None:
        os.environ.pop(RESTART_MESSAGE_ENV, None)
    else:
        os.environ[RESTART_MESSAGE_ENV] = str(message_id)


def pop_restart_notice() -> tuple[int, int | None] | None:
    chat_raw = os.environ.pop(RESTART_CHAT_ENV, None)
    message_raw = os.environ.pop(RESTART_MESSAGE_ENV, None)
    if chat_raw is None:
        return None
    try:
        chat_id = int(chat_raw)
    except ValueError:
        return None
    if message_raw is None:
        return chat_id, None
    try:
        return chat_id, int(message_raw)
    except ValueError:
        return chat_id, None
