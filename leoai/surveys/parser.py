import re
from dataclasses import dataclass
from typing import Any


QUESTION_TYPES = {
    "text",
    "email",
    "tel",
    "number",
    "textarea",
    "radio",
    "checkbox",
    "select",
}
SELECTION_TYPES = {"radio", "checkbox", "select"}
PROFILE_FIELDS = {
    "respondent_name",
    "respondent_email",
    "respondent_phone",
    "company_name",
}
QUESTION_ID_PATTERN = re.compile(r"^[A-Za-z][A-Za-z0-9_-]*$")
HTML_PATTERN = re.compile(r"<(?:script|iframe|object|embed|style|form)\b|</?[A-Za-z][^>]*>")


class SurveyParseError(ValueError):
    """A line-addressable survey Markdown validation error."""

    def __init__(self, message: str, line: int | None = None):
        self.message = message
        self.line = line
        location = f"Line {line}: " if line is not None else ""
        super().__init__(f"{location}{message}")


@dataclass
class ParseState:
    section: dict[str, Any] | None = None
    question: dict[str, Any] | None = None
    collecting_options: bool = False


def _strip_inline(value: str) -> str:
    return value.strip().removeprefix("**").removesuffix("**").strip()


def _question_id(heading: str, fallback: int, line: int) -> str:
    match = re.match(r"^([A-Za-z][A-Za-z0-9_-]*)[\.\):\-]\s+(.+)$", heading)
    if match:
        question_id = match.group(1)
        label = match.group(2).strip()
    else:
        question_id = re.sub(r"[^A-Za-z0-9_-]+", "_", heading).strip("_").lower()
        label = heading.strip()
        if not question_id:
            question_id = f"question_{fallback}"
    if QUESTION_ID_PATTERN.fullmatch(question_id) is None:
        raise SurveyParseError(f"Invalid question ID '{question_id}'.", line)
    return question_id, label


def parse_survey_markdown(markdown: str) -> dict[str, Any]:
    if not isinstance(markdown, str) or not markdown.strip():
        raise SurveyParseError("Survey Markdown cannot be empty.")
    if len(markdown) > 500_000:
        raise SurveyParseError("Survey Markdown exceeds the 500 KB limit.")

    schema: dict[str, Any] = {
        "title": "",
        "description": "",
        "sections": [],
    }
    state = ParseState()
    question_ids: set[str] = set()
    question_count = 0

    lines = markdown.splitlines()
    for line_number, raw_line in enumerate(lines, start=1):
        line = raw_line.rstrip()
        stripped = line.strip()
        if not stripped or stripped == "---":
            continue
        if HTML_PATTERN.search(stripped):
            raise SurveyParseError("Raw HTML is not allowed in survey definitions.", line_number)

        if stripped.startswith("# "):
            schema["title"] = stripped[2:].strip()
            continue
        if stripped.startswith("> "):
            if not schema["description"]:
                schema["description"] = stripped[2:].strip()
            continue
        if (
            state.section is None
            and schema["title"]
            and not schema["description"]
            and not stripped.startswith(("#", "-", "*", "|", "```"))
        ):
            schema["description"] = _strip_inline(stripped)
            continue
        if (
            stripped.startswith("**")
            and state.section is None
            and schema["title"]
        ):
            schema["description"] = stripped.replace("**", "", 2).strip()
            continue
        if stripped.startswith("## ") and not stripped.startswith("### "):
            title = stripped[3:].strip()
            if not title:
                raise SurveyParseError("Section title cannot be empty.", line_number)
            state.section = {
                "id": re.sub(r"[^A-Za-z0-9_-]+", "_", title).strip("_").lower(),
                "title": title,
                "questions": [],
            }
            schema["sections"].append(state.section)
            state.question = None
            state.collecting_options = False
            continue
        if stripped.startswith("### "):
            if state.section is None:
                raise SurveyParseError("Questions must belong to a section.", line_number)
            question_count += 1
            question_id, label = _question_id(
                stripped[4:].strip(), question_count, line_number
            )
            if question_id in question_ids:
                raise SurveyParseError(
                    f"Duplicate question ID '{question_id}'.", line_number
                )
            question_ids.add(question_id)
            state.question = {
                "id": question_id,
                "label": label,
                "type": "text",
                "required": False,
                "placeholder": "",
                "help_text": "",
                "options": [],
                "maps_to": None,
                "validation": {},
            }
            state.section["questions"].append(state.question)
            state.collecting_options = False
            continue

        option_match = re.match(r"^\s{2,}-\s+(.+)$", line)
        if option_match and state.question and state.collecting_options:
            value = option_match.group(1).strip()
            if not value:
                raise SurveyParseError("Option values cannot be empty.", line_number)
            if value in state.question["options"]:
                raise SurveyParseError(
                    f"Duplicate option '{value}' in question {state.question['id']}.",
                    line_number,
                )
            state.question["options"].append(value)
            continue

        metadata_match = re.match(r"^-\s+([A-Za-z_][A-Za-z0-9_-]*)\s*:\s*(.*)$", stripped)
        if metadata_match and state.question:
            key = metadata_match.group(1).lower().replace("-", "_")
            value = metadata_match.group(2).strip()
            state.collecting_options = False
            if key == "type":
                normalized = value.lower()
                if normalized not in QUESTION_TYPES:
                    raise SurveyParseError(
                        f"Unsupported question type '{value}'.", line_number
                    )
                state.question["type"] = normalized
            elif key == "required":
                if value.lower() not in {"true", "false"}:
                    raise SurveyParseError(
                        "required must be either true or false.", line_number
                    )
                state.question["required"] = value.lower() == "true"
            elif key == "options":
                if value:
                    state.question["options"] = [
                        item.strip() for item in value.split("|") if item.strip()
                    ]
                state.collecting_options = True
            elif key == "placeholder":
                state.question["placeholder"] = value
            elif key in {"help", "help_text"}:
                state.question["help_text"] = value
            elif key in {"min", "max"}:
                try:
                    state.question["validation"][key] = float(value)
                except ValueError as exc:
                    raise SurveyParseError(
                        f"{key} must be numeric.", line_number
                    ) from exc
            elif key == "pattern":
                if not value:
                    raise SurveyParseError("pattern cannot be empty.", line_number)
                try:
                    re.compile(value)
                except re.error as exc:
                    raise SurveyParseError(
                        f"Invalid validation pattern: {exc}.", line_number
                    ) from exc
                state.question["validation"]["pattern"] = value
            elif key == "maps_to":
                if value and value not in PROFILE_FIELDS:
                    raise SurveyParseError(
                        f"Unsupported maps_to value '{value}'.", line_number
                    )
                state.question["maps_to"] = value or None
            else:
                raise SurveyParseError(
                    f"Unknown question metadata '{key}'.", line_number
                )
            continue

        if (
            stripped.startswith(("-", "*"))
            or stripped.startswith("|")
            or stripped.startswith("```")
        ):
            raise SurveyParseError("Unsupported Markdown content in survey.", line_number)

    if not schema["title"]:
        raise SurveyParseError("Survey must define one H1 title.")
    if not schema["sections"]:
        raise SurveyParseError("Survey must define at least one section.")
    if question_count == 0:
        raise SurveyParseError("Survey must define at least one question.")

    for section in schema["sections"]:
        if not section["questions"]:
            raise SurveyParseError(
                f"Section '{section['title']}' must contain at least one question."
            )
        for question in section["questions"]:
            if question["type"] in SELECTION_TYPES and len(question["options"]) < 2:
                raise SurveyParseError(
                    f"Question '{question['id']}' must define at least two options."
                )
            if question["type"] not in SELECTION_TYPES and question["options"]:
                raise SurveyParseError(
                    f"Question '{question['id']}' cannot define options."
                )
            if (
                question["type"] == "number"
                and "min" in question["validation"]
                and "max" in question["validation"]
                and question["validation"]["min"] > question["validation"]["max"]
            ):
                raise SurveyParseError(
                    f"Question '{question['id']}' min cannot exceed max."
                )
    return schema


def normalize_answers(
    schema: dict[str, Any],
    answers: dict[str, Any],
) -> dict[str, Any]:
    questions = {
        question["id"]: question
        for section in schema.get("sections", [])
        for question in section.get("questions", [])
    }
    unknown = sorted(set(answers) - set(questions))
    if unknown:
        raise SurveyParseError(f"Unknown answer field(s): {', '.join(unknown)}.")

    normalized: dict[str, Any] = {}
    for question_id, question in questions.items():
        present = question_id in answers
        value = answers.get(question_id)
        question_type = question["type"]

        if question_type == "checkbox":
            if value is None:
                normalized_value = []
            elif not isinstance(value, list):
                raise SurveyParseError(f"{question_id} must be a list.")
            else:
                normalized_value = value
            if any(option not in question["options"] for option in normalized_value):
                raise SurveyParseError(f"{question_id} contains an invalid option.")
            if len(normalized_value) != len(set(normalized_value)):
                raise SurveyParseError(f"{question_id} contains duplicate options.")
        elif question_type in {"radio", "select"}:
            if value not in question["options"] and value not in (None, ""):
                raise SurveyParseError(f"{question_id} contains an invalid option.")
            normalized_value = value or None
        elif question_type == "number":
            if value in (None, ""):
                normalized_value = None
            else:
                if isinstance(value, bool):
                    raise SurveyParseError(f"{question_id} must be numeric.")
                try:
                    normalized_value = float(value)
                except (TypeError, ValueError) as exc:
                    raise SurveyParseError(
                        f"{question_id} must be numeric."
                    ) from exc
                minimum = question["validation"].get("min")
                maximum = question["validation"].get("max")
                if minimum is not None and normalized_value < minimum:
                    raise SurveyParseError(
                        f"{question_id} must be at least {minimum}."
                    )
                if maximum is not None and normalized_value > maximum:
                    raise SurveyParseError(
                        f"{question_id} must be at most {maximum}."
                    )
        else:
            if value is not None and not isinstance(value, str):
                raise SurveyParseError(f"{question_id} must be text.")
            normalized_value = "" if value is None else value.strip()
            pattern = question["validation"].get("pattern")
            if pattern and normalized_value and not re.fullmatch(
                pattern, normalized_value
            ):
                raise SurveyParseError(
                    f"{question_id} does not match the required format."
                )
            if question_type == "email" and normalized_value:
                if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", normalized_value):
                    raise SurveyParseError(f"{question_id} is not a valid email.")

        if question["required"] and (
            not present
            or normalized_value is None
            or normalized_value == ""
            or normalized_value == []
        ):
            raise SurveyParseError(f"{question_id} is required.")
        normalized[question_id] = normalized_value
    return normalized
