"""Shared by the scripts that write invented people to the test project."""

import sys

import structlog

from app.config import get_settings


def prepare() -> None:
    """Stop unless this is a Development project, and keep the output short."""
    settings = get_settings()
    if settings.DATA_BACKEND != "zoho" or (
        settings.CATALYST_ENVIRONMENT != "Development"
    ):
        sys.exit("Set DATA_BACKEND=zoho, and use the Development environment only.")
    settings.SMTP_HOST = ""  # emails are then written to the log, not sent
    import app.main  # noqa: F401  its log settings would replace the next ones

    structlog.configure(wrapper_class=structlog.make_filtering_bound_logger(30))
