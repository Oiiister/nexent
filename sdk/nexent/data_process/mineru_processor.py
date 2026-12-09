# Copyright (c) 2025-2026 Huawei Technologies Co., Ltd. All rights reserved.

"""Structure-aware chunking backed by the SafeTrace MinerU parser."""

from __future__ import annotations

import os
import time
from typing import Any, Dict, List, Optional

import httpx

from .base import FileProcessor


DEFAULT_API_URL = "http://safetrace-document-api:8090"
_SKIP_BLOCK_TYPES = {
    "page_number",
    "page_footnote",
    "header",
    "footer",
}


def _block_text(block: Dict[str, Any]) -> str:
    content = block.get("content")
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts: List[str] = []
        for item in content:
            if isinstance(item, dict):
                text = item.get("content")
                if text:
                    parts.append(str(text))
            elif item:
                parts.append(str(item))
        return " ".join(parts).strip()
    return str(content or "").strip()


class MineruProcessor(FileProcessor):
    """Parse a PDF with SafeTrace MinerU and chunk by page/block structure."""

    def process_file(
        self,
        file_data: bytes,
        chunking_strategy: str,
        filename: Optional[str],
        path_or_url: Optional[str] = None,
        **params: Any,
    ) -> List[Dict]:
        if not file_data:
            raise ValueError("Must provide binary file_data")
        resolved_name = filename or "document.pdf"
        if not resolved_name.lower().endswith(".pdf"):
            raise ValueError("MinerU parsing currently supports PDF files only")

        base_url = (
            str(params.get("safetrace_document_api_url") or "").rstrip("/")
            or os.getenv("SAFETRACE_DOCUMENT_API_URL", DEFAULT_API_URL).rstrip("/")
        )
        timeout_seconds = float(
            params.get("mineru_timeout_seconds")
            or os.getenv("MINERU_PARSE_TIMEOUT_SECONDS", "1800")
        )
        with httpx.Client(timeout=60.0, follow_redirects=True) as client:
            upload = client.post(
                f"{base_url}/api/v1/documents/upload",
                files={
                    "file": (
                        resolved_name,
                        file_data,
                        "application/pdf",
                    )
                },
            )
            upload.raise_for_status()
            uploaded = upload.json()
            document_id = str(uploaded.get("document_id") or "")
            if not document_id:
                raise RuntimeError("MinerU registration returned no document_id")

            # Reuse an existing completed/running parse for the same immutable
            # document (document_id is the SHA-256), avoiding a duplicate
            # MinerU job when the same PDF is uploaded again.
            latest = uploaded.get("latest_parse") or {}
            if not latest:
                detail_response = client.get(
                    f"{base_url}/api/v1/documents/{document_id}"
                )
                detail_response.raise_for_status()
                latest = detail_response.json().get("latest_parse") or {}
            latest_status = str(latest.get("status") or "").lower()
            latest_parse_id = str(latest.get("parse_id") or "")
            latest_artifacts = latest.get("artifacts") or {}
            if latest_status in {"completed", "partial"} and latest_artifacts.get(
                "structured_content"
            ):
                parse_id = latest_parse_id
                status = latest_status
            elif latest_status in {"submitted", "running"} and latest_parse_id:
                parse_id = latest_parse_id
                status = latest_status
            else:
                parse = client.post(
                    f"{base_url}/api/v1/documents/{document_id}/parse"
                )
                parse.raise_for_status()
                parse_id = str(parse.json().get("parse_id") or "")
                if not parse_id:
                    raise RuntimeError("MinerU parse returned no parse_id")
                status = "submitted"

            deadline = time.monotonic() + timeout_seconds
            while status not in {"completed", "partial"}:
                if status == "failed":
                    raise RuntimeError("MinerU parsing failed")
                if time.monotonic() >= deadline:
                    raise TimeoutError(
                        f"MinerU parsing exceeded {timeout_seconds:.0f}s"
                    )
                time.sleep(2)
                job_response = client.get(
                    f"{base_url}/api/v1/parses/{parse_id}"
                )
                job_response.raise_for_status()
                job = job_response.json()
                status = str(job.get("status") or "").lower()
                if status == "failed":
                    raise RuntimeError(
                        job.get("error_message")
                        or "MinerU parsing failed"
                    )

            structured_response = client.get(
                f"{base_url}/api/v1/documents/{document_id}/parses/"
                f"{parse_id}/structured"
            )
            structured_response.raise_for_status()
            structured = structured_response.json()

        return self._chunk_structured(
            structured,
            filename=resolved_name,
            document_id=document_id,
            parse_id=parse_id,
            max_characters=int(params.get("max_characters") or 1536),
            target_characters=int(params.get("new_after_n_chars") or 1024),
            chunk_mode=str(params.get("mineru_chunk_mode") or "section").lower(),
        )

    def _chunk_structured(
        self,
        structured: Dict[str, Any],
        *,
        filename: str,
        document_id: str,
        parse_id: str,
        max_characters: int,
        target_characters: int,
        chunk_mode: str = "section",
    ) -> List[Dict]:
        pages = structured.get("pages") if isinstance(structured, dict) else None
        if not isinstance(pages, list):
            return []

        chunks: List[Dict] = []
        current: List[str] = []
        section_path: List[str] = []
        start_page: Optional[int] = None
        start_block: Optional[int] = None
        start_bbox: Any = None

        def flush() -> None:
            nonlocal current, start_page, start_block, start_bbox
            text = "\n\n".join(part for part in current if part).strip()
            if not text:
                current = []
                start_page = None
                start_block = None
                start_bbox = None
                return
            chunks.append(
                {
                    "content": text,
                    "filename": filename,
                    "metadata": {
                        "chunk_index": len(chunks),
                        "page_no": start_page,
                        "block_index": start_block,
                        "bbox": start_bbox,
                        "section_path": " > ".join(section_path),
                        "parser": "mineru",
                        "parse_id": parse_id,
                        "document_id": document_id,
                    },
                }
            )
            current = []
            start_page = None
            start_block = None
            start_bbox = None

        for page_index, page in enumerate(pages):
            if not isinstance(page, dict):
                continue
            page_no = int(page.get("page_idx", page_index)) + 1
            blocks = page.get("blocks") or []
            if not isinstance(blocks, list):
                continue
            for block_index, block in enumerate(blocks):
                if not isinstance(block, dict):
                    continue
                block_type = str(block.get("type") or "")
                if block_type in _SKIP_BLOCK_TYPES or block_type == "image":
                    continue
                text = _block_text(block)
                if not text:
                    continue

                if block_type in {"doc_title", "paragraph_title"}:
                    flush()
                    section_path = [text]
                    continue

                if block_type == "table":
                    flush()
                    current = [text]
                    start_page = page_no
                    start_block = block_index
                    start_bbox = block.get("bbox")
                    flush()
                    continue

                if chunk_mode == "block":
                    flush()
                    current = [text]
                    start_page = page_no
                    start_block = block_index
                    start_bbox = block.get("bbox")
                    flush()
                    continue

                prospective = "\n\n".join([*current, text])
                if len(prospective) > max_characters:
                    flush()
                if not current:
                    start_page = page_no
                    start_block = block_index
                    start_bbox = block.get("bbox")
                current.append(text)
                if len("\n\n".join(current)) >= target_characters:
                    # Keep collecting until the hard maximum; this preserves
                    # paragraphs without producing one chunk per block.
                    continue

        flush()
        return chunks
