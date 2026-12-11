import logging

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from leoai.email import EmailDeliveryError, EmailSender, EmailTemplateError
from leoai.chat.context_utils import get_base_context
from leobot_apps.main_config import get_current_user

logger = logging.getLogger("leobot-email")
router = APIRouter()


class EmailAgentRequest(BaseModel):
    model_config = ConfigDict(extra="allow")

    to_email: str | None = None
    subject: str = "AI Agent Email"
    template_name: str = "welcome_email.html"
    context: dict[str, object] = Field(default_factory=dict)


@router.post("/_leoai/email-agent", response_class=JSONResponse)
async def email_agent(
    request: EmailAgentRequest,
    _user: str = Depends(get_current_user),
):
    """Render and send a user-requested Handlebars email template."""
    del _user
    data = request.model_dump(exclude_none=True)
    to_email = request.to_email
    subject = request.subject
    template_name = request.template_name
    context_data = data.pop("context", {})
    for routing_field in ("to_email", "subject", "template_name"):
        data.pop(routing_field, None)
    context_data = {**data, **context_data}
    context = get_base_context(context_data)
    to_email = to_email or context.get("user_profile", {}).get("primary_email")

    if not to_email or not to_email.strip():
        return JSONResponse(
            status_code=400,
            content={"error": "Recipient email not provided"},
        )

    try:
        await EmailSender().send(
            to_email.strip(),
            subject,
            template_name,
            context,
        )
    except EmailTemplateError:
        logger.exception("Email template error")
        return JSONResponse(status_code=400, content={"error": "Invalid email template"})
    except EmailDeliveryError:
        logger.exception("Email delivery error")
        return JSONResponse(status_code=502, content={"error": "Failed to send email"})

    logger.info("Email successfully sent to %s", to_email)
    return {"ok": True, "message": "Email sent successfully"}
