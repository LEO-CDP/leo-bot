import os
import subprocess
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "database_ops.sh"
RECOVERY_SCRIPT = ROOT / "scripts" / "verify_database_restore.sh"


@pytest.fixture
def database_tools(tmp_path):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log = tmp_path / "commands.log"

    psql = bin_dir / "psql"
    psql.write_text(
        """#!/usr/bin/env python3
import sys

args = sys.argv[1:]
query = args[args.index("-c") + 1] if "-c" in args else ""
if "WITH required(table_name)" in query or "WITH required(extname)" in query:
    print("")
elif "server_version_num" in query:
    print("180001")
elif "SHOW server_version" in query:
    print("18.1")
elif "current_database();" in query:
    print("leo360")
elif "pg_database_size" in query:
    print("32 MB")
elif "pg_stat_activity" in query:
    print("0")
elif "pg_total_relation_size" in query:
    print("chat_messages\\t12\\t16 MB")
elif query.strip() == "SELECT 1;":
    print("1")
else:
    print("")
"""
    )

    pg_dump = bin_dir / "pg_dump"
    pg_dump.write_text(
        """#!/usr/bin/env python3
import os
import sys

if "--version" in sys.argv:
    print("pg_dump (PostgreSQL) 18.1")
    raise SystemExit
with open(os.environ["MOCK_DB_COMMAND_LOG"], "a", encoding="utf-8") as log:
    log.write("pg_dump " + " ".join(sys.argv[1:]) + "\\n")
output = next(
    (arg.split("=", 1)[1] for arg in sys.argv if arg.startswith("--file=")),
    None,
)
if output:
    with open(output, "wb") as stream:
        stream.write(b"PGDMP-test")
else:
    sys.stdout.buffer.write(b"PGDMP-test")
"""
    )

    pg_restore = bin_dir / "pg_restore"
    pg_restore.write_text(
        """#!/usr/bin/env python3
import os
import sys

with open(os.environ["MOCK_DB_COMMAND_LOG"], "a", encoding="utf-8") as log:
    log.write("pg_restore " + " ".join(sys.argv[1:]) + "\\n")
if "--list" not in sys.argv and not sys.stdin.isatty():
    sys.stdin.buffer.read()
"""
    )

    for executable in (psql, pg_dump, pg_restore):
        executable.chmod(0o755)

    backup_dir = tmp_path / "backups"
    env_file = tmp_path / ".env"
    env_file.write_text(
        "\n".join(
            (
                "PGSQL_DB_URL=postgresql://postgres:secret@localhost:5433/leo360",
                "PGSQL_DB_NAME=leo360",
                "PGSQL_DB_HOST=localhost",
                "LEOBOT_DB_TRANSPORT=host",
                f"LEOBOT_BACKUP_DIR={backup_dir}",
                "LEOBOT_BACKUP_RETENTION=2",
            )
        )
        + "\n"
    )
    environment = {
        **os.environ,
        "PATH": f"{bin_dir}:{os.environ['PATH']}",
        "LEO_ENV_FILE": str(env_file),
        "MOCK_DB_COMMAND_LOG": str(log),
    }
    return backup_dir, environment, log


def run_script(arguments, environment):
    return subprocess.run(
        ["bash", str(SCRIPT), *arguments],
        cwd=ROOT,
        env=environment,
        capture_output=True,
        text=True,
        timeout=20,
    )


def test_database_health_reports_schema_and_size(database_tools):
    _, environment, _ = database_tools

    result = run_script(["--check"], environment)

    assert result.returncode == 0, result.stderr
    assert "Database health: OK" in result.stdout
    assert "Schema: 48 required tables present" in result.stdout
    assert "Search indexes: 3 required indexes present" in result.stdout
    assert "Database size: 32 MB" in result.stdout
    assert "chat_messages" in result.stdout


def test_backup_creates_verified_dump_and_checksum(database_tools):
    backup_dir, environment, command_log = database_tools

    result = run_script(["--backup"], environment)

    assert result.returncode == 0, result.stderr
    dumps = list(backup_dir.glob("leobot-leo360-*.dump"))
    assert len(dumps) == 1
    assert dumps[0].stat().st_size > 0
    checksum = Path(f"{dumps[0]}.sha256")
    assert checksum.is_file()
    assert checksum.stat().st_mode & 0o777 == 0o600
    assert "--list" in command_log.read_text()


def test_restore_requires_exact_confirmation_and_is_single_transaction(
    database_tools,
):
    backup_dir, environment, command_log = database_tools
    result = run_script(["--backup"], environment)
    assert result.returncode == 0, result.stderr
    backup = next(backup_dir.glob("leobot-leo360-*.dump"))

    result = run_script(
        ["--restore", str(backup), "--confirm", "wrong_database"], environment
    )
    assert result.returncode != 0
    assert "does not match connected database 'leo360'" in result.stderr

    result = run_script(
        ["--restore", str(backup), "--confirm", "leo360"], environment
    )

    assert result.returncode == 0, result.stderr
    commands = command_log.read_text()
    assert "--clean --if-exists --single-transaction" in commands
    assert "--exit-on-error" in commands
    assert list((backup_dir / "pre-restore").glob("pre-restore-*.dump"))
    assert result.stdout.count("Database health: OK") == 1


def test_docker_transport_uses_seekable_in_container_archive(database_tools):
    backup_dir, environment, command_log = database_tools
    bin_dir = Path(environment["PATH"].split(":", 1)[0])
    docker = bin_dir / "docker"
    docker.write_text(
        """#!/usr/bin/env python3
import os
import subprocess
import sys

args = sys.argv[1:]
with open(os.environ["MOCK_DB_COMMAND_LOG"], "a", encoding="utf-8") as log:
    log.write("docker " + " ".join(args) + "\\n")
if args[:1] == ["ps"]:
    print("pgsql18_vector")
elif args[:1] == ["cp"]:
    pass
elif args[:1] == ["exec"]:
    if "psql" in args:
        query = args[args.index("-c") + 1] if "-c" in args else ""
        if "WITH required(table_name)" in query or "WITH required(extname)" in query:
            print("")
        elif "server_version_num" in query:
            print("180001")
        elif "SHOW server_version" in query:
            print("18.1")
        elif "current_database();" in query:
            print("leo360")
        elif "pg_database_size" in query:
            print("32 MB")
        elif "pg_stat_activity" in query:
            print("0")
        elif "pg_total_relation_size" in query:
            print("chat_messages\\t12\\t16 MB")
        elif query.strip() == "SELECT 1;":
            print("1")
    elif "pg_dump" in args:
        sys.stdout.buffer.write(b"PGDMP-test")
    elif "pg_restore" in args:
        if args[-1] == "-":
            print("stdin archive is not seekable", file=sys.stderr)
            raise SystemExit(1)
        if not args[-1].startswith("/tmp/leobot-database-ops-"):
            raise SystemExit(2)
"""
    )
    docker.chmod(0o755)
    env_file = Path(environment["LEO_ENV_FILE"])
    env_file.write_text(
        env_file.read_text().replace(
            "LEOBOT_DB_TRANSPORT=host", "LEOBOT_DB_TRANSPORT=docker"
        )
    )

    result = run_script(["--backup"], environment)
    assert result.returncode == 0, result.stderr
    backup = next(backup_dir.glob("leobot-leo360-*.dump"))

    result = run_script(
        ["--restore", str(backup), "--confirm", "leo360"], environment
    )
    assert result.returncode == 0, result.stderr
    commands = command_log.read_text()
    assert "docker cp " in commands
    assert "pg_restore --list /tmp/leobot-database-ops-" in commands
    assert "pg_restore --exit-on-error --clean --if-exists --single-transaction" in commands
    assert "pg_restore --exit-on-error" in commands
    assert "pg_restore --list -" not in commands


def test_isolated_recovery_verifier_restores_and_drops_temporary_database(
    database_tools, tmp_path
):
    backup_dir, environment, command_log = database_tools
    result = run_script(["--backup"], environment)
    assert result.returncode == 0
    backup = next(backup_dir.glob("leobot-leo360-*.dump"))
    bin_dir = Path(environment["PATH"].split(":", 1)[0])

    for name in ("createdb", "dropdb"):
        executable = bin_dir / name
        executable.write_text(
            f"""#!/usr/bin/env python3
import os
import sys
with open(os.environ["MOCK_DB_COMMAND_LOG"], "a") as log:
    log.write("{name} " + " ".join(sys.argv[1:]) + "\\n")
"""
        )
        executable.chmod(0o755)

    psql = bin_dir / "psql"
    psql.write_text(
        """#!/usr/bin/env python3
import sys
if "-Atc" in sys.argv:
    print("leobot_verify_test|t|t|t|t|t")
"""
    )
    psql.chmod(0o755)

    environment["LEOBOT_RECOVERY_ADMIN_URL"] = (
        "postgresql://postgres:secret@localhost:5433/leo360"
    )
    environment["LEOBOT_RECOVERY_TRANSPORT"] = "host"
    result = subprocess.run(
        [
            "bash",
            str(RECOVERY_SCRIPT),
            str(backup),
            "leobot_verify_test",
        ],
        cwd=ROOT,
        env=environment,
        capture_output=True,
        text=True,
        timeout=20,
    )

    assert result.returncode == 0, result.stderr
    commands = command_log.read_text()
    assert "createdb " in commands
    assert "pg_restore " in commands
    assert "dropdb " in commands
    assert '"rto_seconds":' in result.stdout
