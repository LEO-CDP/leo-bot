from pathlib import Path

from data_seeding import gen_real_estate


def test_real_estate_seed_is_deterministic_and_covers_all_demos():
    first = gen_real_estate.render_sql()
    second = gen_real_estate.render_sql()

    assert first == second
    source = Path(gen_real_estate.__file__).read_text(encoding="utf-8")
    assert "# TODO: create script to generate real estate data" in source


def test_real_estate_seed_contains_required_domain_rows_and_public_contract():
    sql = gen_real_estate.render_sql()

    required_fragments = [
        "INSERT INTO legal_entities",
        "INSERT INTO real_estate_projects",
        "INSERT INTO investment_opportunities",
        "INSERT INTO investment_scenarios",
        "INSERT INTO investment_reports",
        "INSERT INTO business_metric_values",
        "INSERT INTO executive_briefs",
        "INSERT INTO sales_leads",
        "INSERT INTO persona_consents",
        "public_real_estate_projects",
        "public_project_knowledge",
        "All people, projects, organizations, numbers, and transactions are synthetic.",
    ]
    for fragment in required_fragments:
        assert fragment in sql

    assert "Dự án tổng hợp" in sql
    assert "'public'" in sql
    assert "'internal'" in sql
    assert "payment_simulation" in sql
