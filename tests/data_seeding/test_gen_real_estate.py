from __future__ import annotations

import json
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


def test_seed_includes_survey_lifecycle_and_answer_variants():
    sql = gen_real_estate.customer_surveys_sql()

    assert "INSERT INTO customer_surveys" in sql
    assert "INSERT INTO customer_survey_versions" in sql
    assert "INSERT INTO customer_survey_responses" in sql
    assert "'published'" in sql
    assert "'archived'" in sql
    assert "'draft'" in sql
    assert "'submitted'" in sql
    assert "'in_progress'" in sql
    assert "'abandoned'" in sql
    assert "'{}'::jsonb" in sql


def test_seed_catalog_is_deterministic_and_validates_agent_coverage():
    first = gen_real_estate.render_sql()
    second = gen_real_estate.render_sql()

    assert first == second
    assert "Real-estate seed must cover all five profile kinds." in first
    assert "Real-estate seed sales funnel coverage is incomplete." in first
    assert "Real-estate seed survey response coverage is incomplete." in first
    assert "profiles with invalid project/unit links" in first
    assert "project/unit-linked leads" in first
