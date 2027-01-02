from aiogram.exceptions import TelegramBadRequest, TelegramNetworkError

from src.presentation.telegram.telegram_error import safe_telegram_error_details


def test_does_not_expose_telegram_error_messages_or_payloads() -> None:
    error = TelegramBadRequest(method=None, message="Call failed with private message body")  # type: ignore[arg-type]
    details = safe_telegram_error_details(error)
    assert details == {"errorName": "TelegramError"}
    assert "private message body" not in str(details)


def test_does_not_expose_wrapped_network_error_or_handle_unknown_values() -> None:
    assert safe_telegram_error_details(TelegramNetworkError(method=None, message="secret")) == {  # type: ignore[arg-type]
        "errorName": "TelegramError"
    }
    assert safe_telegram_error_details("private message body") == {"errorName": "UnknownError"}


def test_classifies_known_telegram_error_kinds_without_exposing_message() -> None:
    error = TelegramBadRequest(method=None, message="message is not modified: same content")  # type: ignore[arg-type]
    assert safe_telegram_error_details(error) == {
        "errorName": "TelegramError",
        "errorKind": "messageNotModified",
    }
