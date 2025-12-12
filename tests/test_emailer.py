import builtins
from unittest.mock import MagicMock, patch

from src.emailer import send_email, format_summary_email


def test_format_email_body():
    body = format_summary_email("https://example.com", "A short summary")
    assert "Summary for https://example.com" in body


def test_send_email_success():
    mock_smtp = MagicMock()
    # Mock smtplib.SMTP to return a context manager whose __enter__ returns our mock
    class DummySMTP:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return mock_smtp

        def __exit__(self, exc_type, exc, tb):
            return False

    with patch("smtplib.SMTP", return_value=DummySMTP()):
        # Ensure env config is present by monkeypatching config values
        from src import config

        config.cfg.smtp_host = "smtp.example.com"
        config.cfg.smtp_port = 587
        config.cfg.smtp_user = "u"
        config.cfg.smtp_password = "p"
        config.cfg.smtp_from = "from@example.com"

        ok = send_email("to@example.com", "subj", "body")
        assert ok is True
        mock_smtp.starttls.assert_called()
        mock_smtp.login.assert_called()
        mock_smtp.send_message.assert_called()
