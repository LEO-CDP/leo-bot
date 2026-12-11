from email.message import EmailMessage
from unittest.mock import AsyncMock

import pytest
from pydantic import BaseModel

from leoai.email import EmailSender, EmailTemplateError
from leoai.email import sender as sender_module
from leobot_router import leobot_email_router


class WelcomeContext(BaseModel):
    name: str


def test_render_supports_handlebars_helpers_and_html_escaping(tmp_path):
    (tmp_path / "welcome.hbs").write_text(
        "{{#each people}}Hello {{default name \"Friend\"}}!{{/each}}",
        encoding="utf-8",
    )
    sender = EmailSender(template_dir=tmp_path)

    rendered = sender.render(
        "welcome.hbs",
        {"people": [{"name": "<Alex>"}, {"name": None}]},
    )

    assert rendered == "Hello &lt;Alex&gt;!Hello Friend!"


def test_render_validates_context_with_pydantic_type(tmp_path):
    (tmp_path / "welcome.hbs").write_text("Hello {{name}}!", encoding="utf-8")
    sender = EmailSender(template_dir=tmp_path)

    assert sender.render(
        "welcome.hbs",
        {"name": "Alex"},
        context_type=WelcomeContext,
    ) == "Hello Alex!"

    with pytest.raises(EmailTemplateError):
        sender.render("welcome.hbs", {}, context_type=WelcomeContext)


def test_render_rejects_template_path_traversal(tmp_path):
    sender = EmailSender(template_dir=tmp_path)

    with pytest.raises(EmailTemplateError):
        sender.render("../outside.hbs")


@pytest.mark.asyncio
async def test_send_renders_and_delivers_with_starttls(tmp_path, monkeypatch):
    (tmp_path / "welcome.hbs").write_text(
        "<h1>Hello {{name}}</h1>",
        encoding="utf-8",
    )
    smtp_send = AsyncMock(return_value=({}, "queued"))
    monkeypatch.setattr(sender_module.aiosmtplib, "send", smtp_send)
    sender = EmailSender(
        template_dir=tmp_path,
        smtp_host="smtp.example.com",
        smtp_port=587,
        smtp_user="sender@example.com",
        smtp_password="secret",
    )

    attachment = tmp_path / "report.txt"
    attachment.write_text("report contents", encoding="utf-8")

    assert await sender.send(
        "recipient@example.com",
        "Welcome",
        "welcome.hbs",
        {"name": "Alex"},
        attachments=[attachment],
    )

    await_args = smtp_send.await_args
    assert await_args is not None
    message = await_args.args[0]
    assert isinstance(message, EmailMessage)
    assert message["To"] == "recipient@example.com"
    html_body = message.get_body(("html",))
    assert html_body is not None
    assert html_body.get_content().strip() == "<h1>Hello Alex</h1>"
    files = list(message.iter_attachments())
    assert len(files) == 1
    assert files[0].get_filename() == "report.txt"
    assert files[0].get_content().strip() == "report contents"
    assert await_args.kwargs["start_tls"] is True
    assert await_args.kwargs["use_tls"] is False


@pytest.mark.asyncio
async def test_email_router_uses_context_recipient_and_template_data(monkeypatch):
    smtp_send = AsyncMock(return_value=True)
    monkeypatch.setattr(
        leobot_email_router,
        "EmailSender",
        lambda: type("EmailService", (), {"send": smtp_send})(),
    )
    request = leobot_email_router.EmailAgentRequest(
        template_name="welcome_email.html",
        context={
            "user_profile": {
                "first_name": "Alex",
                "primary_email": "alex@example.com",
            }
        },
    )

    result = await leobot_email_router.email_agent(request, "user-id")

    assert result == {"ok": True, "message": "Email sent successfully"}
    await_args = smtp_send.await_args
    assert await_args is not None
    assert await_args.args[0] == "alex@example.com"
    assert await_args.args[3]["user_profile"]["first_name"] == "Alex"
    assert await_args.args[3]["user_context"]["current_year"]
