# Copyright (c) 2025-2026 Huawei Technologies Co., Ltd. All rights reserved.

"""Knowledge ingestion submission and upstream error compatibility."""

import logging
import os
from datetime import datetime
from typing import List

import httpx
from contracts.constants.environment import DATA_PROCESS_SERVICE
from contracts.constants.constants import CONFIG_SERVICE_NAME
from contracts.knowledge import ProcessParams
from management.db.knowledge_base.repository import get_knowledge_record
from management.db.knowledge_base.file_lifecycle import (
    create_file_record,
    transition_file_record,
)
from management.services.knowledge_base.storage import resolve_storage_context
from contracts.errors.ingestion import (
    classify_ingestion_exception,
    ingestion_error_fields,
)
from infrastructure.trace.knowledge import (
    inject_trace_context,
    set_span_attributes,
    trace_knowledge_operation,
)

logger = logging.getLogger(__name__)


def _data_process_error_result(
    error: object,
    stage: str = "TASK_SUBMIT",
    legacy_code: object = None,
) -> dict:
    """Keep an upstream stable code when data-process rejects a request."""
    classified = classify_ingestion_exception(error, stage)
    if legacy_code is not None:
        compatibility_code = legacy_code
    elif isinstance(error, httpx.RequestError):
        # Preserve the pre-lifecycle response contract for callers that still
        # branch on CONNECTION_ERROR while exposing the new error_code too.
        compatibility_code = "CONNECTION_ERROR"
    else:
        compatibility_code = "INTERNAL_ERROR"
    return {
        "status": "error",
        "code": compatibility_code,
        "error_code": classified.error_code,
        "message": classified.error_message or "Data process service failed",
    }


@trace_knowledge_operation("knowledge.process.submit", "process.submit")
async def trigger_data_process(files: List[dict], process_params: ProcessParams, tenant_id: str):
    """Trigger data processing service to handle uploaded files"""
    try:
        if not files:
            return None

        if not tenant_id:
            raise ValueError("Authenticated tenant is required")

        # Resolve embedding model from the knowledge base record (not request model_id)
        embedding_model_id = None
        try:
            knowledge_record = get_knowledge_record(
                {
                    "index_name": process_params.index_name,
                    "tenant_id": tenant_id,
                }
            )
            embedding_model_id = (
                knowledge_record.get("embedding_model_id") if knowledge_record else None
            )
        except Exception as e:
            logger.warning(
                "Failed to resolve embedding_model_id from knowledge_record: %s", e
            )

        # Build headers with authorization
        headers = {"Authorization": process_params.authorization}
        telemetry_context = inject_trace_context()
        headers.update(telemetry_context)

        # Build source data list
        if len(files) == 1:
            # Single file request
            file_details = files[0]
            payload = {
                "source": file_details.get("path_or_url"),
                "source_type": process_params.source_type,
                "chunking_strategy": process_params.chunking_strategy,
                "parse_strategy": process_params.parse_strategy,
                "mineru_chunk_mode": process_params.mineru_chunk_mode,
                "index_name": process_params.index_name,
                "original_filename": file_details.get("filename"),
                "file_id": file_details.get("file_id"),
                "embedding_model_id": embedding_model_id,
                "tenant_id": tenant_id,
            }
            payload["telemetry_context"] = telemetry_context

            try:
                async with httpx.AsyncClient() as client:
                    response = await client.post(
                        f"{DATA_PROCESS_SERVICE}/tasks",
                        headers=headers,
                        json=payload,
                        timeout=30.0,
                    )

                if response.status_code == 201:
                    return response.json()
                else:
                    logger.error(
                        "Error from data process service: %s - %s",
                        response,
                        response.text
                        if hasattr(response, "text")
                        else "No response text",
                    )
                    try:
                        error_payload = response.json()
                    except ValueError:
                        error_payload = (
                            response.text
                            or f"Data process service error: {response.status_code}"
                        )
                    return _data_process_error_result(
                        error_payload, legacy_code=response.status_code
                    )
            except httpx.RequestError as e:
                logger.error("Failed to connect to data process service: %s", str(e))
                return _data_process_error_result(e)

        else:
            # Batch file request
            sources = []
            for file_details in files:
                source = {
                    "source": file_details.get("path_or_url"),
                    "source_type": process_params.source_type,
                    "chunking_strategy": process_params.chunking_strategy,
                    "parse_strategy": process_params.parse_strategy,
                    "mineru_chunk_mode": process_params.mineru_chunk_mode,
                    "index_name": process_params.index_name,
                    "original_filename": file_details.get("filename"),
                    "file_id": file_details.get("file_id"),
                    "embedding_model_id": embedding_model_id,
                    "tenant_id": tenant_id,
                }
                source["telemetry_context"] = telemetry_context
                sources.append(source)

            payload = {"sources": sources}

            try:
                async with httpx.AsyncClient() as client:
                    response = await client.post(
                        f"{DATA_PROCESS_SERVICE}/tasks/batch",
                        headers=headers,
                        json=payload,
                        timeout=30.0,
                    )

                if response.status_code == 201:
                    set_span_attributes(stage="process.submitted")
                    return response.json()
                else:
                    logger.error(
                        "Error from data process service: %s - %s",
                        response,
                        response.text
                        if hasattr(response, "text")
                        else "No response text",
                    )
                    try:
                        error_payload = response.json()
                    except ValueError:
                        error_payload = (
                            response.text
                            or f"Data process service error: {response.status_code}"
                        )
                    return _data_process_error_result(
                        error_payload, legacy_code=response.status_code
                    )
            except httpx.RequestError as e:
                logger.error("Failed to connect to data process service: %s", str(e))
                return _data_process_error_result(e)
    except Exception as e:
        logger.error("Error triggering data process: %s", str(e))
        return _data_process_error_result(e)


@trace_knowledge_operation("knowledge.ingest.existing", "ingest.existing")
async def ingest_existing_objects(
    files: List[dict],
    process_params: ProcessParams,
    tenant_id: str,
    user_id: str,
) -> dict:
    """Attach already-uploaded MinIO objects to a KB and trigger native ingestion."""
    if not files:
        raise ValueError("files must not be empty")

    context = resolve_storage_context(process_params.index_name, tenant_id)
    if context is None:
        raise ValueError("Knowledge base not found for the current tenant")

    from management.services.file.service import check_file_access
    from management.db.file.attachment import (
        copy_file,
        generate_object_name,
        get_file_size_from_minio_strict,
    )

    validated: List[dict] = []
    for item in files:
        object_name = str(item.get("object_name") or "").strip().lstrip("/")
        if not object_name.startswith("attachments/"):
            raise ValueError("object_name must reference an uploaded attachment")
        if not check_file_access(
            object_name, user_id, caller_tenant_id=tenant_id
        ):
            raise ValueError("attachment is not accessible to the current user")
        file_size = get_file_size_from_minio_strict(
            object_name, bucket=context.bucket_name
        )
        if file_size is None:
            raise ValueError("attachment object does not exist")
        filename = os.path.basename(
            str(item.get("filename") or object_name)
        ) or "attachment"
        target_object_name = (
            object_name
            if object_name.startswith("knowledge_base/")
            else generate_object_name(filename, prefix="knowledge_base")
        )
        validated.append(
            {
                "source_object_name": object_name,
                "object_name": target_object_name,
                "filename": filename,
                "file_size": file_size,
            }
        )

    from management.db.knowledge_base.storage_object import commit_storage_object

    prepared: List[dict] = []
    created: List[dict] = []
    for item in validated:
        object_name = item["object_name"]
        source_object_name = item["source_object_name"]
        filename = item["filename"]
        file_size = item["file_size"]
        if source_object_name != object_name:
            copied = copy_file(
                source_object_name,
                object_name,
                bucket=context.bucket_name,
            )
            if not copied.get("success"):
                raise ValueError(
                    copied.get("error") or "Failed to copy attachment into knowledge base storage"
                )
        record = create_file_record(
            file_id=None,
            tenant_id=tenant_id,
            knowledge_id=context.knowledge_id,
            index_name=process_params.index_name,
            original_filename=filename,
            bucket_name=context.bucket_name,
            object_name=object_name,
            file_size=file_size,
            upload_owner_service=CONFIG_SERVICE_NAME,
            status="UPLOADED",
            stage="UPLOAD",
            created_by=user_id,
        )
        transition_file_record(
            record["file_id"],
            status="UPLOADED",
            stage="UPLOAD",
            uploaded_at=datetime.utcnow(),
            updated_by=user_id,
        )
        commit_storage_object(
            tenant_id=tenant_id,
            knowledge_id=context.knowledge_id,
            index_name=process_params.index_name,
            bucket_name=context.bucket_name,
            object_name=object_name,
            raw_bytes=file_size,
            created_by=user_id,
            updated_by=user_id,
        )
        created.append(record)
        prepared.append(
            {
                "path_or_url": object_name,
                "filename": filename,
                "file_id": record["file_id"],
            }
        )

    result = await trigger_data_process(prepared, process_params, tenant_id)
    failed = result is None or (
        isinstance(result, dict) and result.get("status") == "error"
    )
    if failed:
        message = (
            result.get("message")
            if isinstance(result, dict)
            else "Data process service failed"
        )
        for record in created:
            transition_file_record(
                record["file_id"],
                status="FAILED",
                stage="TASK_SUBMIT",
                **ingestion_error_fields(result or message, "TASK_SUBMIT"),
                error_stage="TASK_SUBMIT",
                failed_at=datetime.utcnow(),
                updated_by=user_id,
            )
        raise ValueError(message or "Data process service failed")

    # Persist parent task IDs and per-file submit failures without changing the
    # existing native ingestion semantics.
    by_file_id = {row["file_id"]: row for row in created}
    by_source = {row["path_or_url"]: row for row in prepared}
    if isinstance(result, dict) and isinstance(result.get("results"), list):
        for item in result["results"]:
            if not isinstance(item, dict):
                continue
            record = by_file_id.get(item.get("file_id"))
            if record is None:
                record = by_source.get(item.get("source"))
            if record is None:
                continue
            if item.get("status") == "SUBMITTED" and item.get("task_id"):
                transition_file_record(
                    record["file_id"],
                    parent_task_id=item["task_id"],
                    updated_by=user_id,
                )
            elif item.get("status") == "FAILED":
                transition_file_record(
                    record["file_id"],
                    status="FAILED",
                    stage="TASK_SUBMIT",
                    **ingestion_error_fields(item, "TASK_SUBMIT"),
                    error_stage="TASK_SUBMIT",
                    failed_at=datetime.utcnow(),
                    updated_by=user_id,
                )
    elif (
        isinstance(result, dict)
        and result.get("task_id")
        and len(created) == 1
    ):
        transition_file_record(
            created[0]["file_id"],
            parent_task_id=result["task_id"],
            updated_by=user_id,
        )

    return {
        "files": prepared,
        "file_ids": [row["file_id"] for row in created],
        "process_tasks": result,
    }
