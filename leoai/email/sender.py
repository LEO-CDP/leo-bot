from __future__ import annotations

import html
import logging
import mimetypes
import os
import re
from collections.abc import Mapping, Sequence
from email.message import EmailMessage
from pathlib import Path
from typing import Any, Literal, TypeVar

import aiosmtplib
from dotenv import load_dotenv
from pydantic import BaseModel, TypeAdapter
from pydantic_handlebars import (
    CompiledTemplate,
    HandlebarsEnvironment,
    HandlebarsError,
    HelperOptions,
    typed_compiler,
)

load_dotenv()

T = TypeVar("T")
TLSMode = Literal["starttls", "tls", "none"]
logger = logging.getLogger(__name__)


class EmailTemplateError(RuntimeError):
    """Raised when an email template cannot be loaded or rendered."""


class EmailDeliveryError(RuntimeError):
    """Raised when an email cannot be delivered by the SMTP transport."""


def _environment_bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _format_number(*args: object, options: HelperOptions) -> str:
    del options
    if not args:
        return ""
    value = args[0]
    places = args[1] if len(args) > 1 else 2
    try:
        return f"{float(str(value)):.{int(str(places))}f}"
    except (TypeError, ValueError):
        return ""


def _html_to_text(value: str) -> str:
    without_scripts = re.sub(
        r"<(script|style)\b[^>]*>.*?</\1>",
        "",
        value,
        flags=re.IGNORECASE | re.DOTALL,
    )
    without_tags = re.sub(r"<br\s*/?>|</(?:p|div|h[1-6]|li)>", "\n", without_scripts)
    without_tags = re.sub(r"<[^>]+>", "", without_tags)
    return re.sub(r"\n{3,}", "\n\n", html.unescape(without_tags)).strip()


class EmailSender:
    """Render Handlebars email templates and send them through asynchronous SMTP."""

    def __init__(
        self,
        smtp_host: str | None = None,
        smtp_port: int | None = None,
        smtp_user: str | None = None,
        smtp_password: str | None = None,
        use_tls: bool | None = None,
        template_dir: str | Path | None = None,
        *,
        tls_mode: TLSMode | None = None,
        timeout: float = 60,
        strict_templates: bool = False,
    ) -> None:
        self.smtp_host = smtp_host or os.getenv("SMTP_HOST", "smtp.gmail.com")
        self.smtp_port = smtp_port or int(os.getenv("SMTP_PORT", "587"))
        self.smtp_user = smtp_user if smtp_user is not None else os.getenv("SMTP_USER", "")
        self.smtp_password = (
            smtp_password if smtp_password is not None else os.getenv("SMTP_PASSWORD", "")
        )
        self.timeout = timeout
        should_use_tls = (
            _environment_bool("USE_TLS", True) if use_tls is None else use_tls
        )
        self.tls_mode = tls_mode or ("starttls" if should_use_tls else "tls")
        self.template_dir = (
            Path(template_dir).resolve()
            if template_dir is not None
            else Path(__file__).resolve().parents[2] / "resources" / "templates" / "email_templates"
        )
        self.environment = HandlebarsEnvironment(
            extra_helpers=True,
            auto_escape=True,
            strict=strict_templates,
        )
        self.environment.register_helper("format_number", _format_number)
        self._compiled_templates: dict[tuple[Path, int], CompiledTemplate] = {}

    def _template_path(self, template_name: str) -> Path:
        # Resolve the path before checking it so templates cannot escape the
        # configured template directory through ".." or symlinks.
        if not template_name:
            raise EmailTemplateError("Template name cannot be empty")

        template_path = (self.template_dir / template_name).resolve()
        if not template_path.is_relative_to(self.template_dir):
            raise EmailTemplateError(f"Template is outside the configured directory: {template_name}")
        if not template_path.is_file():
            raise EmailTemplateError(f"Email template not found: {template_name}")
        return template_path

    def _compile(self, template_name: str) -> CompiledTemplate:
        template_path = self._template_path(template_name)
        try:
            modified = template_path.stat().st_mtime_ns
            cache_key = (template_path, modified)
            if cache_key not in self._compiled_templates:
                logger.debug("Compiling email template %s", template_path)
                self._compiled_templates[cache_key] = self.environment.compile(
                    template_path.read_text(encoding="utf-8")
                )
            else:
                logger.debug("Using cached email template %s", template_path)
            return self._compiled_templates[cache_key]
        except (OSError, UnicodeError, HandlebarsError) as exc:
            raise EmailTemplateError(
                f"Could not compile email template {template_name}: {exc}"
            ) from exc

    @staticmethod
    def _serialize_context(context: Mapping[str, Any] | BaseModel | None) -> dict[str, Any]:
        if context is None:
            return {}
        if isinstance(context, BaseModel):
            return context.model_dump(mode="json")
        if isinstance(context, Mapping):
            return dict(context)
        raise TypeError("Email template context must be a mapping or Pydantic model")

    def render(
        self,
        template_name: str,
        context: Mapping[str, Any] | BaseModel | None = None,
        *,
        context_type: type[T] | None = None,
    ) -> str:
        """Render a template, optionally validating its context with a Pydantic type."""
        template_path = self._template_path(template_name)
        logger.debug(
            "Rendering email template %s with typed context %s",
            template_path,
            context_type.__name__ if context_type is not None else "disabled",
        )
        try:
            if context_type is None:
                rendered = self._compile(template_name).render(
                    self._serialize_context(context)
                )
                logger.debug(
                    "Rendered email template %s (%d characters)",
                    template_path,
                    len(rendered),
                )
                return rendered

            source = template_path.read_text(encoding="utf-8")
            compiler = typed_compiler(context_type, env=self.environment)
            compiled = compiler.compile(source)
            if isinstance(context, context_type):
                rendered = compiled.render(context)
            else:
                validated = TypeAdapter(context_type).validate_python(context)
                rendered = compiled.render(validated)
            logger.debug(
                "Rendered typed email template %s (%d characters)",
                template_path,
                len(rendered),
            )
            return rendered
        except EmailTemplateError:
            raise
        except (OSError, UnicodeError, HandlebarsError, TypeError, ValueError) as exc:
            raise EmailTemplateError(
                f"Could not render email template {template_name}: {exc}"
            ) from exc

    async def send_message(
        self,
        to_email: str | Sequence[str],
        subject: str,
        html_content: str,
        *,
        text_content: str | None = None,
        from_email: str | None = None,
        attachments: Sequence[str | Path] = (),
    ) -> bool:
        """Send pre-rendered content, optionally with file attachments."""
        recipients = [to_email] if isinstance(to_email, str) else list(to_email)
        recipients = [recipient.strip() for recipient in recipients if recipient.strip()]
        if not recipients:
            raise ValueError("At least one recipient email is required")

        sender = from_email or self.smtp_user
        if not sender:
            raise ValueError("A sender email is required")

        message = EmailMessage()
        message["From"] = sender
        message["To"] = ", ".join(recipients)
        message["Subject"] = subject
        message.set_content(text_content or _html_to_text(html_content))
        message.add_alternative(html_content, subtype="html")

        for attachment in attachments:
            attachment_path = Path(attachment).expanduser().resolve()
            # Attach bytes directly from disk; no temporary decoding is needed,
            # and EmailMessage handles MIME encoding for the SMTP transport.
            try:
                attachment_bytes = attachment_path.read_bytes()
            except OSError as exc:
                raise EmailDeliveryError(
                    f"Could not read email attachment {attachment_path}: {exc}"
                ) from exc
            media_type, _ = mimetypes.guess_type(attachment_path.name)
            maintype, subtype = (
                media_type.split("/", 1)
                if media_type and "/" in media_type
                else ("application", "octet-stream")
            )
            message.add_attachment(
                attachment_bytes,
                maintype=maintype,
                subtype=subtype,
                filename=attachment_path.name,
            )

        logger.debug(
            "Sending email to %s via %s:%s using %s with %d attachment(s)",
            ", ".join(recipients),
            self.smtp_host,
            self.smtp_port,
            self.tls_mode,
            len(attachments),
        )
        try:
            response = await aiosmtplib.send(
                message,
                hostname=self.smtp_host,
                port=self.smtp_port,
                username=self.smtp_user or None,
                password=self.smtp_password or None,
                timeout=self.timeout,
                start_tls=self.tls_mode == "starttls",
                use_tls=self.tls_mode == "tls",
            )
        except (aiosmtplib.SMTPException, OSError) as exc:
            logger.debug("SMTP delivery failed for %s", ", ".join(recipients))
            raise EmailDeliveryError(
                f"Could not send email to {', '.join(recipients)}: {exc}"
            ) from exc
        logger.debug(
            "Email delivered to %s; SMTP response: %s",
            ", ".join(recipients),
            response[1],
        )
        return True

    async def send(
        self,
        to_email: str | Sequence[str],
        subject: str,
        template_name: str,
        context: Mapping[str, Any] | BaseModel | None = None,
        from_email: str | None = None,
        *,
        text_content: str | None = None,
        context_type: type[Any] | None = None,
        attachments: Sequence[str | Path] = (),
    ) -> bool:
        """Render a Handlebars template and send it, optionally with attachments."""
        html_content = self.render(
            template_name,
            context,
            context_type=context_type,
        )
        return await self.send_message(
            to_email,
            subject,
            html_content,
            text_content=text_content,
            from_email=from_email,
            attachments=attachments,
        )
