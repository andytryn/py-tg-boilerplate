from telegram.error import BadRequest, NetworkError

from src.presentation.telegram.telegram_error import safe_telegram_error_details


def test_does_not_expose_telegram_error_messages_or_payloads() -> None:
    error = BadRequest("Call failed with private message body")
    details = safe_telegram_error_details(error)
    assert details == {"errorName": "TelegramError"}
    assert "private message body" not in str(details)


def test_does_not_expose_wrapped_network_error_or_handle_unknown_values() -> None:
    assert safe_telegram_error_details(NetworkError("secret")) == {"errorName": "TelegramError"}
    assert safe_telegram_error_details("private message body") == {"errorName": "UnknownError"}
