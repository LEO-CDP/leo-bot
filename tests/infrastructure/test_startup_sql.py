import json
import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def mock_docker(tmp_path):
    executable = tmp_path / "docker"
    executable.write_text("""#!/usr/bin/env python3
import json
import os
import sys
from pathlib import Path

args = sys.argv[1:]
if args[0] == "ps":
    print("pgsql18_vector")
elif args[:2] == ["volume", "inspect"]:
    sys.exit(1)
elif args[0] == "exec":
    if "-i" in args:
        sql = sys.stdin.read()
        kind = "indexes" if "CREATE INDEX CONCURRENTLY" in sql else "schema"
        with Path(os.environ["MOCK_DOCKER_LOG"]).open("a") as log:
            log.write(json.dumps({"kind": kind, "args": args, "sql": sql}) + "\\n")
        if os.environ.get("MOCK_SQL_FAILURE") == kind:
            sys.exit(1)
    elif "psql" in args:
        print("18.0" if "SHOW server_version;" in args else "1")
""")
    executable.chmod(0o755)
    log = tmp_path / "docker.jsonl"
    environment = {
        **os.environ,
        "PATH": f"{tmp_path}:{os.environ['PATH']}",
        "MOCK_DOCKER_LOG": str(log),
        "TARGET_DB": "test_leo360",
    }
    return log, environment


@pytest.mark.parametrize("failure", [None, "schema", "indexes"])
def test_shared_initializer_applies_sql_in_order_and_stops_on_failure(
    mock_docker, tmp_path, failure,
):
    log, environment = mock_docker
    if failure:
        environment["MOCK_SQL_FAILURE"] = failure
    result = subprocess.run(
        ["bash", str(ROOT / "dockers/pgsql/start_pgsql_pgvector.sh")],
        cwd=tmp_path, env=environment, capture_output=True, text=True,
        timeout=20,
    )
    calls = [json.loads(line) for line in log.read_text().splitlines()]
    assert [call["kind"] for call in calls] == (
        ["schema"] if failure == "schema" else ["schema", "indexes"]
    )
    for call in calls:
        assert "-X" in call["args"]
        assert "ON_ERROR_STOP=1" in call["args"]
        assert call["args"][-2:] == ["-d", "test_leo360"]
        assert "--single-transaction" not in call["args"]
        assert "-1" not in call["args"]
    assert calls[0]["sql"] == (ROOT / "sql_scripts/leo360_schema.sql").read_text()
    if failure:
        assert result.returncode != 0
        assert "Failed to apply SQL" in result.stderr
        assert "+ PostGIS + pgvector is ready." not in result.stdout
    else:
        assert result.returncode == 0, result.stderr
        assert calls[1]["sql"] == (
            ROOT / "sql_scripts/geo_places_search_indexes.sql"
        ).read_text()


def test_initializer_bootstraps_app_role_without_secret_command_arguments(
    mock_docker,
):
    log, environment = mock_docker
    password = "generated-application-role-secret"
    environment.update({
        "LEOBOT_DEV_MODE": "false",
        "PGSQL_DB_URL": (
            f"postgresql://leo_app:{password}@localhost:5433/test_leo360"
        ),
        "LEOBOT_DB_APP_ROLE": "leo_app",
        "LEOBOT_DB_APP_PASSWORD": password,
    })
    result = subprocess.run(
        ["bash", str(ROOT / "dockers/pgsql/start_pgsql_pgvector.sh")],
        cwd=ROOT,
        env=environment,
        capture_output=True,
        text=True,
        timeout=20,
    )

    assert result.returncode == 0, result.stderr
    calls = [json.loads(line) for line in log.read_text().splitlines()]
    assert calls[-1]["sql"] == (
        ROOT / "sql_scripts/leo360_app_role.sql"
    ).read_text()
    assert all(password not in " ".join(call["args"]) for call in calls)
    assert "-e" in calls[-1]["args"]
    assert password not in result.stdout
    assert password not in result.stderr


@pytest.mark.parametrize(
    "missing",
    [
        "leo360_schema.sql",
        "geo_places_search_indexes.sql",
        "leo360_app_role.sql",
    ],
)
def test_initializer_checks_both_sql_files_before_touching_docker(tmp_path, missing):
    script_dir = tmp_path / "dockers" / "pgsql"
    script_dir.mkdir(parents=True)
    script = script_dir / "start_pgsql_pgvector.sh"
    script.write_text((ROOT / "dockers/pgsql/start_pgsql_pgvector.sh").read_text())
    sql_dir = tmp_path / "sql_scripts"
    sql_dir.mkdir()
    for name in (
        "leo360_schema.sql",
        "geo_places_search_indexes.sql",
        "leo360_app_role.sql",
    ):
        if name != missing:
            (sql_dir / name).write_text("")
    result = subprocess.run(
        ["bash", str(script)], capture_output=True, text=True, timeout=5,
    )
    assert result.returncode != 0
    assert f"Required SQL file not found: {sql_dir / missing}" in result.stderr


def test_both_startup_paths_initialize_sql_before_application_launch():
    production = (ROOT / "start_app.sh").read_text()
    development = (ROOT / "dev_start.sh").read_text()
    requirements = (ROOT / "requirements.txt").read_text()
    development_requirements = (ROOT / "requirements-dev.txt").read_text()
    assert "sqlalchemy[asyncio]==2.1.10" in requirements
    assert "greenlet>=3.2,<4" in requirements
    assert "pytest>=7.4,<9" not in requirements
    assert "-r requirements.txt" in development_requirements
    assert "pytest>=7.4,<9" in development_requirements
    assert 'env/bin/python -m pip install -r "$SCRIPT_DIR/requirements-dev.txt"' in development
    assert 'requirements-dev.txt' not in production
    assert 'requirements.txt' in production
    assert 'APP_STARTUP_TIMEOUT="${LEOBOT_STARTUP_TIMEOUT:-60}"' in production
    assert 'from sqlalchemy.ext.asyncio import create_async_engine' in production
    assert "Installing missing SQLAlchemy asyncio/runtime dependencies..." in production
    assert 'find "$LOG_DIR" -mindepth 1 -maxdepth 1 -type f -delete' in production
    assert production.index("source env/bin/activate") < production.index(
        'echo "Using Python $PYTHON_MINOR."'
    )
    assert production.index(
        'bash "$SCRIPT_DIR/dockers/pgsql/start_pgsql_pgvector.sh"'
    ) < production.index('echo "Starting Dagster cluster')
    assert "set -euo pipefail" in production
    assert "set -euo pipefail" in development
    execution = development.split("# EXECUTION FLOW", 1)[1]
    assert execution.index("git pull --quiet") < execution.index("wait_for_postgres")
    assert execution.index("wait_for_postgres") < execution.index('uvicorn "${UVICORN_ARGS[@]}"')
    assert execution.index("Precompiling admin dashboard templates.") < execution.index(
        'uvicorn "${UVICORN_ARGS[@]}"'
    )
    assert "scripts/precompile_admin_templates.py" in development
    assert development.count("bash ./dockers/pgsql/start_pgsql_pgvector.sh") == 2


def test_schema_backfills_knowledge_summaries_after_chunks_table():
    schema = (ROOT / "sql_scripts" / "leo360_schema.sql").read_text()

    chunks_table = schema.index("CREATE TABLE IF NOT EXISTS knowledge_chunks")
    summary_backfill = schema.index("UPDATE knowledge_sources AS source")

    assert summary_backfill > chunks_table
    assert "FROM knowledge_chunks AS chunk" in schema[summary_backfill:]
    assert "coalesce(summary, '')" in schema


def test_dagster_uses_one_persistent_home_for_dev_and_cluster_modes():
    dagster = (ROOT / "start_dagster.sh").read_text()
    production = (ROOT / "start_app.sh").read_text()
    development = (ROOT / "dev_start.sh").read_text()
    stop = (ROOT / "stop_app.sh").read_text()

    expected_home = '$SCRIPT_DIR/data_dagster'
    for script in (dagster, production, development, stop):
        assert expected_home in script

    dev_execution = dagster.index(
        'exec "$DAGSTER_BIN" dev -m dags_pipelines'
    )
    assert dagster.index('export DAGSTER_HOME=') < dev_execution
    assert 'DAGSTER_PID_DIR:-$DAGSTER_HOME/pids' in dagster
    assert 'DAGSTER_PID_DIR:-$DAGSTER_HOME/pids' in production
    assert 'DAGSTER_PID_DIR:-$DAGSTER_HOME/pids' in development
    assert 'DAGSTER_PID_DIR:-$DAGSTER_HOME/pids' in stop
    assert 'printf \'%s\\n\' "$$" >"$DEV_PID_FILE"' in dagster
    assert '$DAGSTER_PID_DIR/dev.pid' in stop


def test_shell_scripts_use_packaged_application_entrypoint():
    assert 'APP_MODULE="leobot_apps.main_app:leobot"' in (
        ROOT / "start_app.sh"
    ).read_text()
    assert 'FASTAPI_APP="leobot_apps.main_app:leobot"' in (
        ROOT / "dev_start.sh"
    ).read_text()
    assert 'APP_MODULE="leobot_apps.main_app:leobot"' in (
        ROOT / "stop_app.sh"
    ).read_text()


def test_production_startup_supports_multiple_uvicorn_workers():
    production = (ROOT / "start_app.sh").read_text()
    restart = (ROOT / "restart_app.sh").read_text()

    assert 'UVICORN_WORKERS:-auto' in production
    assert 'UVICORN_MAX_WORKERS:-8' in production
    assert 'WORKERS="$(resolve_workers "$WORKERS")"' in production
    assert '--workers "$WORKERS"' in production
    assert '--timeout-graceful-shutdown "$GRACEFUL_SHUTDOWN_TIMEOUT"' in production
    assert "ACTIVE_WORKERS" in production
    assert 'flock -n 9' in restart
    assert 'bash "$START_SCRIPT" "$@"' in restart
    assert 'bash "$STOP_SCRIPT"' not in restart


def test_python_shell_entrypoints_activate_repo_virtual_environment():
    activation_scripts = (
        "start_app.sh",
        "dev_start.sh",
        "start-seeding-data.sh",
        "start_dagster.sh",
        "run_unit_tests.sh",
    )

    for script_name in activation_scripts:
        script = (ROOT / script_name).read_text()
        assert "source " in script and "bin/activate" in script

    assert 'PYTHON="$(command -v python3 || true)"' not in (
        ROOT / "run_unit_tests.sh"
    ).read_text()
    seeding = (ROOT / "start-seeding-data.sh").read_text()
    assert "SEED_PYTHON=\"python3\"" not in seeding
    assert "\n  python3 " not in seeding
    dagster = (ROOT / "start_dagster.sh").read_text()
    assert "command -v dagster" not in dagster
    assert "command -v dagster-webserver" not in dagster
    assert "command -v dagster-daemon" not in dagster


def test_real_estate_seed_contains_twelve_role_specific_demo_users():
    seed = (ROOT / "data_seeding/real_estate_seed_all_tables.sql").read_text()
    seeding = (ROOT / "start-seeding-data.sh").read_text()
    expected = {
        "superadmin": ("Super Admin", 1000),
        "ceo": ("CEO / Executive", 900),
        "director": ("Business Director", 700),
        "sales": ("Sales", 600),
        "marketing": ("PR, Branding & Marketing", 550),
        "hr": ("HR", 500),
        "security": ("IT & Security", 450),
        "finance": ("Finance", 400),
        "accounting": ("Accounting", 350),
        "legal": ("Legal & Compliance", 300),
        "office": ("Office Administration", 250),
        "partner": ("Business Partner", 200),
    }

    for username, (role, role_code) in expected.items():
        assert f"'local:{username}'" in seed
        assert role in seed
        assert f", {role_code}, 200," in seed
    assert "SELECT (count(*) = 12)::int" in seeding
    assert "APP_ROLE_SQL_FILE" in seeding
    assert 'LEOBOT_DB_APP_ROLE' in seeding
    assert '-v DBNAME="$DATABASE_NAME"' in seeding


def test_keycloak_startup_rejects_missing_secret_file_and_placeholders(tmp_path):
    script_dir = tmp_path / "dockers" / "keycloak"
    script_dir.mkdir(parents=True)
    script = script_dir / "start_keycloak.sh"
    script.write_text(
        (ROOT / "dockers/keycloak/start_keycloak.sh").read_text()
    )
    script.chmod(0o755)

    missing = subprocess.run(
        ["bash", str(script)],
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert missing.returncode != 0
    assert "copy keycloak.env.example" in missing.stderr

    (script_dir / "keycloak.env").write_text(
        "KC_BOOTSTRAP_ADMIN_USERNAME=admin\n"
        "KC_BOOTSTRAP_ADMIN_PASSWORD=change-me\n"
        "PG_USERNAME=postgres\n"
        "PG_PASSWORD=change-me\n"
    )
    placeholder = subprocess.run(
        ["bash", str(script)],
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert placeholder.returncode != 0
    assert "placeholder" in placeholder.stderr


def test_real_estate_seed_grants_scoped_chat_roles_explicit_tenant_scope():
    seed = (ROOT / "data_seeding/real_estate_seed_all_tables.sql").read_text()
    expected_roles = (
        "Sales",
        "PR, Branding & Marketing",
        "HR",
        "Finance",
        "Accounting",
        "Legal & Compliance",
        "Office Administration",
        "Business Partner",
    )

    for role in expected_roles:
        assert f"'role:{role}'" in seed
    assert "Approved role-group resource scopes" in seed
    assert "principal_type, principal_subject" in seed


def test_schema_preserves_tenant_to_source_chunk_retrieval_contract():
    schema = (ROOT / "sql_scripts/leo360_schema.sql").read_text()

    assert "CONSTRAINT knowledge_chunks_tenant_id_id_key" in schema
    assert "CONSTRAINT knowledge_chunks_source_sequence_key" in schema
    assert (
        "FOREIGN KEY (tenant_id, source_id)\n"
        "        REFERENCES knowledge_sources (tenant_id, id)"
    ) in schema
    assert "SELECT enable_tenant_rls('knowledge_sources', TRUE);" in schema
    assert "public_slug VARCHAR(120)" in schema
    assert "idx_knowledge_sources_public_slug" in schema
    assert "idx_customer_surveys_public_slug" in schema
    assert "SELECT enable_tenant_rls('knowledge_chunks', TRUE);" in schema

    public_view = schema.split(
        "CREATE OR REPLACE VIEW public_project_knowledge", 1
    )[1].split("-- ==", 1)[0]
    assert "kc.embedding" in public_view
    assert "kc.id AS chunk_id" in public_view
    assert "ks.id AS source_id" in public_view
    assert "ks.visibility_scope = 'public'" in public_view
    assert "ks.approval_status = 'approved'" in public_view
    assert "ks.status = 'active'" in public_view


def test_schema_scales_knowledge_and_connector_tables():
    from leoai.enterprise.models import (
        connector_resources,
        connector_resource_revisions,
        connector_sync_batches,
        knowledge_chunks,
        knowledge_sources,
    )
    from leoai.enterprise.repository import RETRIEVE_ENTERPRISE_CHUNKS_SQL

    schema = (ROOT / "sql_scripts" / "leo360_schema.sql").read_text()

    assert "PARTITION BY HASH (tenant_id)" in schema
    assert "knowledge_chunks_p15" in schema or "partition_number IN 0..15" in schema
    assert "USING hnsw (embedding vector_cosine_ops)" in schema
    assert "WHERE retrievable" in schema
    assert "logical_source_id UUID NOT NULL" in schema
    assert "supersedes_source_id UUID" in schema
    assert "is_current       BOOLEAN NOT NULL" in schema

    connector_tables = (
        "data_connectors",
        "connector_resources",
        "connector_resource_revisions",
        "connector_schedules",
        "connector_sync_runs",
        "connector_sync_batches",
        "connector_sync_checkpoints",
    )
    for table in connector_tables:
        assert f"CREATE TABLE IF NOT EXISTS connector_metadata.{table}" in schema
        assert (
            f"'connector_metadata.{table}'" in schema
        ), f"{table} is not enabled for tenant RLS"

    assert {
        "logical_source_id",
        "supersedes_source_id",
        "is_current",
        "chunk_count",
    } <= set(knowledge_sources.columns.keys())
    assert {
        "retrievable",
        "tenant_id",
        "source_id",
        "chunk_sequence",
    } <= set(knowledge_chunks.columns.keys())
    assert set(knowledge_chunks.primary_key.columns.keys()) == {
        "tenant_id",
        "id",
    }
    assert connector_resources.schema == "connector_metadata"
    assert connector_resource_revisions.schema == "connector_metadata"
    assert connector_sync_batches.schema == "connector_metadata"
    assert "idx_knowledge_sources_overview" in schema
    assert "idx_domain_audit_events_recent" in schema
    assert "idx_knowledge_sources_checksum_unique" in schema
    assert "sync_knowledge_chunk_count_insert" in schema
    assert "sync_knowledge_chunk_count_delete" in schema
    assert "sync_knowledge_chunk_count_update" in schema
    assert "tenant_id IN (:tenant_id, 'global')" in str(
        RETRIEVE_ENTERPRISE_CHUNKS_SQL
    )
    assert "GROUPING SETS" in (
        ROOT / "leoai" / "enterprise" / "repository.py"
    ).read_text()
    retrievability_function = schema.split(
        "CREATE OR REPLACE FUNCTION sync_knowledge_chunk_retrievability",
        1,
    )[1].split("DROP TRIGGER", 1)[0]
    assert "effective_from" not in retrievability_function
    assert "effective_until" not in retrievability_function
    repository_source = (
        ROOT / "leoai" / "enterprise" / "repository.py"
    ).read_text()
    assert repository_source
    vector_cte = repository_source.split(
        "WITH vector_candidates AS", 1
    )[1].split("lexical_chunk_candidates AS", 1)[0]
    assert "JOIN knowledge_sources" in vector_cte
    assert "effective_from <= NOW()" in vector_cte


def test_demo_real_estate_option_applies_all_seed_files_in_order(tmp_path):
    project = tmp_path / "leo-bot"
    (project / "sql_scripts").mkdir(parents=True)
    (project / "data_seeding").mkdir()
    (project / "env/bin").mkdir(parents=True)
    (project / "env/bin/activate").write_text("")
    fake_python = project / "env/bin/python"
    fake_python.write_text("#!/bin/sh\nexit 0\n")
    fake_python.chmod(0o755)
    script = project / "start-seeding-data.sh"
    script.write_text((ROOT / "start-seeding-data.sh").read_text())
    script.chmod(0o755)
    (project / ".env").write_text(
        "LEOBOT_DEV_MODE=true\n"
        "PGSQL_DB_NAME=leo360\n"
        "PGSQL_DB_URL=postgresql://postgres:password@localhost:5433/leo360\n"
    )
    for relative in (
        "sql_scripts/leo360_schema.sql",
        "sql_scripts/clear_all_data.sql",
        "sql_scripts/sample_places.sql",
        "data_seeding/real_estate_seed_all_tables.sql",
    ):
        content = "-- test\n"
        if relative == "data_seeding/real_estate_seed_all_tables.sql":
            content = "-- Tenant: enterprise_demo\n-- test\n"
        (project / relative).write_text(content)

    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    psql = bin_dir / "psql"
    psql.write_text(
        """#!/usr/bin/env python3
import os
import sys
from pathlib import Path

args = sys.argv[1:]
if "-f" in args:
    with Path(os.environ["MOCK_PSQL_LOG"]).open("a") as log:
        log.write(args[args.index("-f") + 1] + "\\n")
    raise SystemExit(0)
query = next((arg for arg in args if "SELECT" in arg or "SET app." in arg), "")
if "current_database" in query:
    print("leo360")
elif "to_regclass" in query:
    print("legal_entities" if "legal_entities" in query else "geo_places")
elif "investment_opportunities" in query:
    print("t")
else:
    print("1")
"""
    )
    psql.chmod(0o755)
    log = tmp_path / "psql.log"
    environment = {
        **os.environ,
        "PATH": f"{bin_dir}:{os.environ['PATH']}",
        "MOCK_PSQL_LOG": str(log),
    }

    result = subprocess.run(
        ["bash", str(script), "--demo-real-estate"],
        cwd=project,
        env=environment,
        capture_output=True,
        text=True,
        timeout=10,
    )

    assert result.returncode == 0, result.stderr
    assert log.read_text().splitlines() == [
        str(project / "sql_scripts/leo360_schema.sql"),
        str(project / "sql_scripts/sample_places.sql"),
        str(project / "data_seeding/real_estate_seed_all_tables.sql"),
    ]
    assert "Real-estate demo seed applied and validated." in result.stdout


def test_seeding_rejects_database_name_mismatch_before_reset(tmp_path):
    project = tmp_path / "leo-bot"
    (project / "sql_scripts").mkdir(parents=True)
    (project / "data_seeding").mkdir()
    (project / "env/bin").mkdir(parents=True)
    (project / "env/bin/activate").write_text("")
    fake_python = project / "env/bin/python"
    fake_python.write_text("#!/bin/sh\nexit 0\n")
    fake_python.chmod(0o755)
    script = project / "start-seeding-data.sh"
    script.write_text((ROOT / "start-seeding-data.sh").read_text())
    script.chmod(0o755)
    (project / ".env").write_text(
        "LEOBOT_DEV_MODE=true\n"
        "PGSQL_DB_NAME=leo360\n"
        "PGSQL_DB_URL=postgresql://postgres:password@localhost:5433/another_db\n"
    )
    for relative in (
        "sql_scripts/leo360_schema.sql",
        "sql_scripts/sample_places.sql",
        "data_seeding/real_estate_seed_all_tables.sql",
    ):
        (project / relative).write_text("-- test\n")

    result = subprocess.run(
        ["bash", str(script), "--drop-db-and-start-new", "yes", "--demo-real-estate"],
        cwd=project,
        capture_output=True,
        text=True,
        timeout=10,
    )

    assert result.returncode != 0
    assert "does not match the database in PGSQL_DB_URL" in result.stderr
