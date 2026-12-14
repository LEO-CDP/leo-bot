#!/usr/bin/env python3
"""Run the real governed-knowledge PDF/XLSX UAT against a running LEO stack."""

from __future__ import annotations

import asyncio
import json
import os
import sys
import tempfile
import uuid
from pathlib import Path

try:
    import httpx
except ModuleNotFoundError:
    project_python = (
        Path(__file__).resolve().parents[1] / "env" / "bin" / "python"
    )
    if project_python.exists() and Path(sys.executable) != project_python:
        os.execv(str(project_python), [str(project_python), *sys.argv])
    raise
from openpyxl import Workbook
from reportlab.pdfgen import canvas

API_PREFIX = "/api/v1/tenant-knowledge"


async def login(
    client: httpx.AsyncClient,
    tenant_id: str,
    username: str,
    password: str,
) -> str:
    response = await client.post(
        "/admin/login",
        json={
            "tenant_id": tenant_id,
            "username": username,
            "password": password,
        },
    )
    response.raise_for_status()
    redirect = response.json()["redirect"]
    session = redirect.partition("sid=")[2].partition("&")[0]
    if not session:
        raise RuntimeError("Development login did not return a session ID.")
    return session


def fixtures(root: Path, run_id: str) -> list[tuple[Path, str, str]]:
    pdf_marker = "PDF-ALPHA-42"
    pdf = root / "governed-ver05.pdf"
    document = canvas.Canvas(str(pdf))
    document.drawString(72, 770, "VER-05 Governed Knowledge PDF")
    document.drawString(72, 740, f"Run {run_id}: controlled PDF evidence.")
    document.drawString(
        72,
        710,
        f"The only authoritative sales approval code is {pdf_marker}.",
    )
    document.save()

    xlsx_marker = f"XLSX-BETA-{run_id}"
    xlsx = root / "governed-ver05.xlsx"
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.title = "Verification"
    worksheet.append(["Metric", "Value"])
    worksheet.append(["XLSX verification marker", xlsx_marker])
    worksheet.append(["Approved inventory threshold", "17 units"])
    workbook.save(xlsx)
    return [
        (pdf, "application/pdf", pdf_marker),
        (
            xlsx,
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            xlsx_marker,
        ),
    ]


async def wait_for_ingestion(
    client: httpx.AsyncClient,
    session_id: str,
    source_id: str,
    timeout_seconds: int,
) -> dict:
    deadline = asyncio.get_running_loop().time() + timeout_seconds
    last = {}
    while asyncio.get_running_loop().time() < deadline:
        response = await client.get(
            f"{API_PREFIX}/knowledge-sources/{source_id}/ingestion-status",
            params={"sid": session_id},
        )
        response.raise_for_status()
        last = response.json()
        if last["status"] in {"active", "failed"}:
            return last
        await asyncio.sleep(1)
    raise TimeoutError(
        f"Ingestion did not finish for {source_id}: {last}"
    )


async def verify_source(
    client: httpx.AsyncClient,
    *,
    uploader_session: str,
    approver_session: str,
    denied_session: str,
    source_id: str,
    exact_marker: str,
    timeout_seconds: int,
) -> dict:
    preapproval = await client.post(
        f"{API_PREFIX}/enterprise-chat",
        params={"sid": approver_session},
        json={
            "question": "Summarize the selected controlled document.",
            "language": "en",
            "agent_type": "auto",
            "role": os.getenv(
                "LEOBOT_VER05_APPROVER_ROLE",
                "CEO / Executive",
            ),
            "source_ids": [source_id],
        },
    )
    preapproval.raise_for_status()
    if "no searchable content" not in preapproval.json()["answer"].lower():
        raise AssertionError("Draft knowledge leaked before approval.")

    response = await client.post(
        f"{API_PREFIX}/knowledge-sources/{source_id}/governance",
        params={"sid": uploader_session},
        json={"action": "submit_review", "reason": "VER-05 UAT review"},
    )
    response.raise_for_status()
    response = await client.post(
        f"{API_PREFIX}/knowledge-sources/{source_id}/governance",
        params={"sid": approver_session},
        json={"action": "approve", "reason": "VER-05 UAT approval"},
    )
    response.raise_for_status()

    answer = await client.post(
        f"{API_PREFIX}/enterprise-chat",
        params={"sid": approver_session},
        json={
            "question": (
                "What exact verification marker is stated in the selected "
                "document? Copy the marker exactly."
            ),
            "language": "en",
            "agent_type": "auto",
            "role": os.getenv(
                "LEOBOT_VER05_APPROVER_ROLE",
                "CEO / Executive",
            ),
            "source_ids": [source_id],
        },
    )
    answer.raise_for_status()
    payload = answer.json()
    if exact_marker not in payload["answer"]:
        raise AssertionError(
            f"Answer omitted exact marker {exact_marker}: "
            f"{payload['answer']}"
        )
    if not payload["evidence"]:
        raise AssertionError("Approved answer did not include evidence.")
    if not any(
        exact_marker in item["snippet"] for item in payload["evidence"]
    ):
        raise AssertionError("Evidence did not preserve the source marker.")
    knowledge_lineage = [
        item["lineage"]
        for item in payload["evidence"]
        if item.get("kind") == "knowledge"
    ]
    if (
        not knowledge_lineage
        or knowledge_lineage[0].get("source_id") != source_id
        or not knowledge_lineage[0].get("chunk_id")
        or knowledge_lineage[0].get("content_version") is None
        or "chunk_sequence" not in knowledge_lineage[0]
    ):
        raise AssertionError(
            f"Citation lineage is incomplete: {knowledge_lineage}"
        )

    denied = await client.post(
        f"{API_PREFIX}/enterprise-chat",
        params={"sid": denied_session},
        json={
            "question": "What is the exact marker in the selected document?",
            "language": "en",
            "agent_type": "auto",
            "role": os.getenv(
                "LEOBOT_VER05_DENIED_ROLE",
                "IT & Security",
            ),
            "source_ids": [source_id],
        },
    )
    if denied.status_code not in {403, 422}:
        raise AssertionError(
            f"Denied role unexpectedly accessed source: "
            f"{denied.status_code} {denied.text}"
        )

    audit = await client.get(
        f"{API_PREFIX}/resources/audit-events",
        params={
            "sid": approver_session,
            "entity_type": "knowledge_sources",
        },
    )
    audit.raise_for_status()
    if not any(
        item.get("entity_id") == source_id
        and "approve" in item.get("action", "")
        for item in audit.json()["items"]
    ):
        raise AssertionError("Approval audit event was not found.")
    return {
        "source_id": source_id,
        "marker": exact_marker,
        "answer": payload["answer"],
        "citation_count": len(payload["evidence"]),
        "denied_status": denied.status_code,
    }


async def run() -> None:
    base_url = os.getenv("LEOBOT_VER05_BASE_URL", "http://127.0.0.1:8888")
    tenant_id = os.getenv("LEOBOT_VER05_TENANT", "enterprise_demo")
    timeout_seconds = int(os.getenv("LEOBOT_VER05_TIMEOUT_SECONDS", "120"))
    uploader = os.getenv("LEOBOT_VER05_UPLOADER_USERNAME", "director")
    approver = os.getenv("LEOBOT_VER05_APPROVER_USERNAME", "ceo")
    denied = os.getenv("LEOBOT_VER05_DENIED_USERNAME", "security")
    password = os.getenv("LEOBOT_VER05_DEMO_PASSWORD", "Leo@2026")

    run_id = uuid.uuid4().hex[:8]
    with tempfile.TemporaryDirectory(prefix="ver05-") as temporary:
        generated = fixtures(Path(temporary), run_id)
        async with httpx.AsyncClient(
            base_url=base_url,
            timeout=max(timeout_seconds, 120),
        ) as client:
            uploader_session = await login(
                client, tenant_id, uploader, password
            )
            approver_session = await login(
                client, tenant_id, approver, password
            )
            denied_session = await login(
                client, tenant_id, denied, password
            )
            results = []
            for path, mime_type, marker in generated:
                with path.open("rb") as stream:
                    upload = await client.post(
                        f"{API_PREFIX}/knowledge-sources/upload",
                        params={"sid": uploader_session},
                        files={"file": (path.name, stream, mime_type)},
                        data={"metadata": json.dumps({
                            "name": f"VER05 {path.suffix[1:].upper()} {run_id}",
                            "owner_unit": "Business Director",
                            "visibility_scope": "internal",
                        })},
                    )
                upload.raise_for_status()
                source_id = upload.json()["source"]["id"]
                status = await wait_for_ingestion(
                    client,
                    uploader_session,
                    source_id,
                    timeout_seconds,
                )
                if status["status"] != "active" or status["chunk_count"] < 1:
                    raise AssertionError(
                        f"Ingestion failed for {path.name}: {status}"
                    )
                results.append(await verify_source(
                    client,
                    uploader_session=uploader_session,
                    approver_session=approver_session,
                    denied_session=denied_session,
                    source_id=source_id,
                    exact_marker=marker,
                    timeout_seconds=timeout_seconds,
                ))
            report = {
                "ok": True,
                "run_id": run_id,
                "tenant_id": tenant_id,
                "files": [path.name for path, _, _ in generated],
                "results": results,
            }
            print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    asyncio.run(run())
