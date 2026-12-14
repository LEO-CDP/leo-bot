from __future__ import annotations

import json
import re
from pathlib import Path

from data_seeding import gen_real_estate


def test_seed_covers_every_enterprise_agent_data_entity():
    catalog = json.loads(
        Path("leoai/enterprise/data/entity_sql_queries.json").read_text(
            encoding="utf-8"
        )
    )
    sql = gen_real_estate.render_sql()

    for entity in catalog["entity_defaults"]:
        assert f"INSERT INTO {entity}" in sql
    assert set(catalog["queries"]) == set(catalog["query_entities"])


def test_knowledge_seed_uses_ai_client_only_when_requested():
    documents = gen_real_estate._knowledge_documents()

    class Client:
        def __init__(self):
            self.prompts = []

        def generate_content(self, prompt, **kwargs):
            self.prompts.append((prompt, kwargs))
            return (
                "## Nội dung demo đã rà soát\n\n"
                "Tài liệu này dùng dữ liệu tổng hợp để trình diễn. "
                "Mọi thông tin phải được đối chiếu với nguồn được phê duyệt. "
                "Danh sách kiểm tra: mã dự án, ngày hiệu lực, bảng hàng, consent "
                "và người có thẩm quyền. "
                * 3
            )

    client = Client()
    enriched = gen_real_estate._enrich_knowledge_documents(documents, client)

    assert len(client.prompts) == len(documents)
    assert all(
        item["generation_method"] == "AIClient.generate_content"
        for item in enriched
    )
    assert all(
        kwargs["temperature"] == 0.2
        and kwargs["on_error"] == document["content"]
        for (prompt, kwargs), document in zip(client.prompts, documents)
    )
    assert all(len(gen_real_estate.content_summary(item["content"])) <= 500 for item in enriched)


def test_knowledge_seed_falls_back_when_ai_omits_demo_guardrail():
    original = gen_real_estate._knowledge_documents()

    class Client:
        def generate_content(self, prompt, **kwargs):
            return "A" * 600

    enriched = gen_real_estate._enrich_knowledge_documents(original, Client())

    assert all(
        document["content"] == expected["content"]
        and document["generation_method"] == "curated_fallback"
        for document, expected in zip(enriched, original)
    )


def test_seed_covers_lifecycle_quality_and_profile_states():
    portfolio = gen_real_estate.portfolio_sql()
    profiles = gen_real_estate.customer_project_profiles_sql()

    for profile_kind in ("customer", "lead", "partner", "employee", "anonymous"):
        assert f"'{profile_kind}'" in profiles
    for project_status in (
        "selling", "planning", "under_review", "completed", "draft"
    ):
        assert f"'{project_status}'" in portfolio
    for unit_status in (
        "available", "hold", "reserved", "booking", "blocked", "sold",
        "contracted", "withdrawn", "draft",
    ):
        assert f"'{unit_status}'" in portfolio
    for quality_status in ("fresh", "stale", "partial", "conflict", "failed"):
        assert f"'{quality_status}'" in portfolio
    for lead_status in (
        "new", "contacted", "qualified", "assigned", "meeting", "viewing",
        "proposal", "won", "lost", "closed",
    ):
        assert f"'{lead_status}'" in portfolio
    assert "UNIT-PORTFOLIO-01-120" in portfolio
    assert portfolio.count("ON CONFLICT DO NOTHING") > 20


def test_seed_requires_more_than_one_thousand_units():
    sql = gen_real_estate.render_sql()

    assert gen_real_estate.PORTFOLIO_UNITS_PER_PROJECT == 120
    assert "Real-estate seed expected more than 1000 units" in sql
    assert (
        "Each portfolio project must have at least % seeded units."
        in sql
    )


def test_seed_profiles_use_faker_personas_and_link_to_units_and_leads():
    sql = gen_real_estate.customer_project_profiles_sql()

    assert '"person_region"' in sql
    assert '"person_city"' in sql
    assert '"occupation"' in sql
    assert '"income_level"' in sql
    assert '"unit_id"' in sql
    assert '"unit_code"' in sql
    assert '"employee_role"' in sql
    assert '"partner_company"' in sql
    assert "INSERT INTO sales_leads" in sql
    assert "PROFILE-LEAD-1000" in sql
    assert "example.invalid" in sql
    sales_leads_block = sql.split("INSERT INTO sales_leads", 1)[1].split(
        "ON CONFLICT (id) DO NOTHING;", 1
    )[0]
    assert not re.search(
        r"'real-estate-profile-(\d{4})', 'real-estate-profile-\1', NULL",
        sales_leads_block,
    )


def test_seed_includes_survey_lifecycle_and_answer_variants():
    sql = gen_real_estate.customer_surveys_sql()

    assert "INSERT INTO customer_surveys" in sql
    assert "INSERT INTO customer_survey_versions" in sql
    assert "INSERT INTO customer_survey_responses" in sql
    assert "'ai_housing_needs_2026'" in sql
    assert "public-project-" in gen_real_estate.render_sql()
    assert "KHẢO SÁT NHU CẦU AI TRONG LĨNH VỰC NHÀ Ở" in sql
    assert "### C2. Thông tin liên hệ" in sql
    assert "- maps_to: respondent_name" in sql
    assert "- maps_to: respondent_email" in sql
    assert "- maps_to: respondent_phone" in sql
    assert "'published'" in sql
    assert "'archived'" in sql
    assert "'draft'" in sql
    assert "'submitted'" in sql
    assert "'in_progress'" in sql
    assert "'abandoned'" in sql
    assert "'{}'::jsonb" in sql


def test_seed_housing_ai_survey_uses_canonical_parser_schema():
    sql = gen_real_estate.customer_surveys_sql()
    markdown_start = sql.find("# KHẢO SÁT NHU CẦU AI TRONG LĨNH VỰC NHÀ Ở")
    assert markdown_start >= 0
    assert "### A1. Loại hình nhà ở quan tâm?" in sql
    assert "### B1. Bạn mong muốn AI hỗ trợ những công việc nào?" in sql
    assert "### C1. Ngân sách mua hoặc thuê nhà dự kiến?" in sql
    assert "### C2. Thông tin liên hệ" in sql
    assert "- ID:" not in sql
    assert "- Type:" not in sql
    survey_leads_block = sql.split("INSERT INTO sales_leads", 1)[1].split(
        "ON CONFLICT (id) DO NOTHING;", 1
    )[0]
    assert not re.search(
        r"('survey-profile-\d+-\d+'), \1, NULL",
        survey_leads_block,
    )


def test_all_seed_surveys_are_loaded_from_external_markdown_files():
    expected = {
        "ai-housing-needs.md",
        "viewing-feedback.md",
        "partner-pulse.md",
        "employee-service.md",
    }
    files = gen_real_estate.SURVEY_SEED_DIR.glob("*.md")

    assert {path.name for path in files} == expected
    for filename in expected:
        markdown, schema = gen_real_estate._load_seed_survey(filename)
        assert markdown.strip()
        assert schema["title"]
        assert schema["sections"]


def test_seed_catalog_is_deterministic_and_validates_agent_coverage():
    first = gen_real_estate.render_sql()
    second = gen_real_estate.render_sql()

    assert first == second
    assert "Real-estate seed must cover all five profile kinds." in first
    assert "Real-estate seed sales funnel coverage is incomplete." in first
    assert "Real-estate seed survey response coverage is incomplete." in first
    assert "profiles with invalid project/unit links" in first
    assert "project/unit-linked leads" in first


def test_insert_rejects_rows_with_wrong_column_count():
    try:
        gen_real_estate.insert("example", ("id", "name"), [["'1'"]])
    except ValueError as error:
        assert "expected 2, got 1" in str(error)
    else:
        raise AssertionError("Expected inconsistent row width to fail.")
