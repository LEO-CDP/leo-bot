import json
import os
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

from data_seeding import gen_real_estate
from leoai.enterprise.models import (
    ai_work_runs,
    business_metric_definitions,
    domain_audit_events,
    investment_opportunities,
    knowledge_sources,
    legal_entities,
    real_estate_projects,
    real_estate_units,
    tenant_metadata,
)


def test_real_estate_seed_is_deterministic_and_covers_all_demos():
    first = gen_real_estate.render_sql()
    second = gen_real_estate.render_sql()

    assert first == second
    source = Path(gen_real_estate.__file__).read_text(encoding="utf-8")
    assert "# TODO: create script to generate real estate data" not in source


def test_real_estate_seed_uses_configured_tenant_consistently():
    environment = {
        **os.environ,
        "LEO_DEFAULT_TENANT_ID": "enterprise_demo",
    }
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "from data_seeding import gen_real_estate as g; "
                "print(g.TENANT_ID); "
                "print(g.render_sql())"
            ),
        ],
        cwd=Path(__file__).resolve().parents[2],
        env=environment,
        check=True,
        capture_output=True,
        text=True,
    )

    assert result.stdout.startswith("enterprise_demo\n")
    assert "SET LOCAL app.tenant_id = 'enterprise_demo';" in result.stdout
    assert "WHERE tenant_id = 'enterprise_demo';" in result.stdout
    assert "USING 'enterprise_demo';" in result.stdout


def test_alternate_tenant_has_distinct_stable_ids(monkeypatch):
    monkeypatch.setattr(gen_real_estate, "TENANT_ID", "alternate_demo")

    alternate_id = gen_real_estate.stable_uuid("project:river-park")

    monkeypatch.setattr(
        gen_real_estate,
        "TENANT_ID",
        gen_real_estate.DEFAULT_DEMO_TENANT_ID,
    )
    default_id = gen_real_estate.stable_uuid("project:river-park")

    assert alternate_id != default_id


def test_dashboard_sqlalchemy_tables_match_generated_seed_columns(monkeypatch):
    generated_columns: dict[str, set[str]] = defaultdict(set)
    original_insert = gen_real_estate.insert

    def record_insert(table, columns, rows, conflict=None):
        generated_columns[table].update(columns)
        return original_insert(table, columns, rows, conflict)

    monkeypatch.setattr(gen_real_estate, "insert", record_insert)
    gen_real_estate.render_sql()

    dashboard_tables = (
        legal_entities,
        real_estate_projects,
        real_estate_units,
        investment_opportunities,
        business_metric_definitions,
        knowledge_sources,
        domain_audit_events,
        ai_work_runs,
    )
    for table in dashboard_tables:
        assert table.name in generated_columns
        assert generated_columns[table.name] <= set(table.columns.keys())
        assert table.name in tenant_metadata.tables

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
    assert '"embedding_seed": "deterministic"' in sql
    assert '"embedding_status": "pending_semantic"' in sql


def test_seed_has_more_than_ten_rows_in_each_generated_table(monkeypatch):
    rows_by_table = defaultdict(list)
    original_insert = gen_real_estate.insert

    def record_insert(table, columns, rows, conflict=None):
        rows_by_table[table].extend(dict(zip(columns, row)) for row in rows)
        return original_insert(table, columns, rows, conflict)

    monkeypatch.setattr(gen_real_estate, "insert", record_insert)
    sql = gen_real_estate.render_sql()

    expected_tables = {
        "legal_entities", "system_users", "customer_profile", "real_estate_projects",
        "real_estate_units", "investment_opportunities", "ai_work_runs",
        "investment_scenarios", "investment_reports", "domain_audit_events",
        "knowledge_sources", "knowledge_chunks", "business_metric_definitions",
        "business_metric_values", "executive_briefs", "management_actions",
        "access_grants", "persona_consents", "persona_contexts", "chat_sessions",
        "chat_messages", "recommendation_items", "recommendation_decisions",
        "recommendation_outcomes", "sales_leads", "customer_surveys",
        "customer_survey_versions", "customer_survey_responses",
    }
    assert set(rows_by_table) == expected_tables
    minimum_rows = {
        "customer_surveys": 4,
        "customer_survey_versions": 4,
    }
    assert {
        table: len(rows)
        for table, rows in rows_by_table.items()
        if len(rows) < minimum_rows.get(table, 11)
    } == {}
    for table in expected_tables - {
        "customer_surveys",
        "customer_survey_versions",
    }:
        assert f"'{table}'" in sql[sql.index("-- 11. Seed completeness checks"):]
    validation_sql = sql[sql.index("-- 11. Seed completeness checks"):]
    assert "FROM customer_surveys" in validation_sql
    assert "FROM customer_survey_versions" in validation_sql

    consents = {row["id"]: row for row in rows_by_table["persona_consents"]}
    assert all(row["user_id"] != "NULL" for row in rows_by_table["persona_consents"])
    for lead in rows_by_table["sales_leads"]:
        consent = consents[lead["consent_id"]]
        if lead["visitor_id"] != "NULL":
            assert consent["user_id"] == lead["visitor_id"]
            assert lead["chat_session_id"] != "NULL"
        else:
            assert lead["chat_session_id"] == "NULL"
            assert consent["cdp_profile_id"] == lead["cdp_profile_id"]
        assert consent["scope_key"] == "'sales_handoff'"
        assert consent["purpose"] == "'Kết nối chuyên viên tư vấn'"


def test_portfolio_financials_and_public_sources_match_inventory(monkeypatch):
    rows_by_table = defaultdict(list)
    original_insert = gen_real_estate.insert

    def record_insert(table, columns, rows, conflict=None):
        rows_by_table[table].extend(dict(zip(columns, row)) for row in rows)
        return original_insert(table, columns, rows, conflict)

    monkeypatch.setattr(gen_real_estate, "insert", record_insert)
    gen_real_estate.portfolio_sql()

    def json_value(value):
        return json.loads(value.removesuffix("::jsonb")[1:-1].replace("''", "'"))

    for scenario in rows_by_table["investment_scenarios"]:
        assumptions = json_value(scenario["assumptions"])
        results = json_value(scenario["results"])
        cost = assumptions["asking_price"] + assumptions["development_cost"]
        assert results["estimated_total_cost"] == cost
        assert results["estimated_nominal_margin"] == assumptions["exit_value"] - cost
        assert results["estimated_margin_pct"] == round(results["estimated_nominal_margin"] / cost * 100, 2)

    units = {row["project_id"]: row for row in rows_by_table["real_estate_units"]}
    sources = {row["id"]: row for row in rows_by_table["knowledge_sources"]}
    for chunk in rows_by_table["knowledge_chunks"]:
        source = sources[chunk["source_id"]]
        unit = units[source["project_id"]]
        assert source["visibility_scope"] == "'public'"
        assert unit["unit_code"][1:-1] in chunk["content"]
        assert f'{int(unit["list_price"]):,}' in chunk["content"]
        assert unit["inventory_status"] == "'available'"

    metrics = {row["id"][1:-1]: row for row in rows_by_table["business_metric_values"]}
    for brief in rows_by_table["executive_briefs"]:
        content = json_value(brief["content"])
        snapshot = json_value(brief["source_snapshot"])
        for change in content["material_changes"]:
            metric = metrics[change["metric_id"]]
            assert change["metric_id"] in snapshot["metric_value_ids"]
            assert change["value"] == int(metric["value"])
            assert change["target"] == int(metric["target_value"])
            assert change["variance"] == change["value"] - change["target"]


def test_portfolio_opportunities_are_linked_to_projects(monkeypatch):
    rows_by_table = defaultdict(list)
    original_insert = gen_real_estate.insert

    def record_insert(table, columns, rows, conflict=None):
        rows_by_table[table].extend(dict(zip(columns, row)) for row in rows)
        return original_insert(table, columns, rows, conflict)

    monkeypatch.setattr(gen_real_estate, "insert", record_insert)
    gen_real_estate.render_sql()

    projects = {
        row["id"].strip("'") for row in rows_by_table["real_estate_projects"]
    }
    portfolio_opportunities = [
        row for row in rows_by_table["investment_opportunities"]
        if row["opportunity_code"].startswith("'LAND-DEMO-")
    ]
    assert len(portfolio_opportunities) == 11
    assert all(
        row["project_id"].strip("'") in projects
        for row in portfolio_opportunities
    )


def test_seed_has_one_thousand_profiles_linked_to_existing_projects(monkeypatch):
    rows_by_table = defaultdict(list)
    original_insert = gen_real_estate.insert

    def record_insert(table, columns, rows, conflict=None):
        rows_by_table[table].extend(dict(zip(columns, row)) for row in rows)
        return original_insert(table, columns, rows, conflict)

    monkeypatch.setattr(gen_real_estate, "insert", record_insert)
    gen_real_estate.render_sql()

    projects = {
        row["id"][1:-1]
        for row in rows_by_table["real_estate_projects"]
    }
    generated_profiles = [
        row
        for row in rows_by_table["customer_profile"]
        if row["cdp_profile_id"].startswith("'real-estate-profile-")
    ]

    assert len(generated_profiles) == 1000
    assert {
        row["profile_kind"].strip("'") for row in generated_profiles
    } == {"lead", "customer", "partner", "employee", "anonymous"}
    metadata_values = [
        json.loads(row["metadata"].removesuffix("::jsonb")[1:-1].replace("''", "'"))
        for row in generated_profiles
    ]
    assert all(item["project_id"] in projects for item in metadata_values)
    assert {item["project_id"] for item in metadata_values} == projects
    assert all(item["project_code"] and item["project_name"] for item in metadata_values)
    customer_profiles = [
        metadata
        for row, metadata in zip(generated_profiles, metadata_values)
        if row["profile_kind"].strip("'") == "customer"
    ]
    assert customer_profiles
    assert all(
        metadata.get("transaction", {}).get("transaction_code")
        and metadata["transaction"].get("status")
        for metadata in customer_profiles
    )
    lead_profiles = [
        metadata
        for row, metadata in zip(generated_profiles, metadata_values)
        if row["profile_kind"].strip("'") == "lead"
    ]
    assert all(metadata.get("source_campaign") and "transaction" not in metadata
               for metadata in lead_profiles)
