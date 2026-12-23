import json
from concurrent.futures import ThreadPoolExecutor

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database import get_db
from app.models.chat import Document, DocumentChunk
from app.routes.chat import get_ai_service
from app.schemas import (
    DocumentAskRequest,
    DocumentAskResponse,
    DocumentOut,
    DocumentSourceExcerpt,
    DocumentSummarizeRequest,
    DocumentSummaryResponse,
    DocumentUploadResponse,
    SummaryStats,
)
from app.services import conversation_service, pdf_service
from app.services.gemini_service import GeminiService
from app.services.prompts import (
    AIServiceError,
    build_batch_digest_instructions,
    build_hierarchical_reduce_instructions,
    build_pdf_qa_instructions,
    build_pdf_summary_instructions,
    parse_response_and_follow_ups,
)

router = APIRouter(prefix="/api", tags=["PDF Documents"])


def _get_document_or_404(
    db: Session,
    document_id: int,
    conversation_id: int | None = None,
) -> Document:
    doc = db.get(Document, document_id)
    if not doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "document_not_found", "message": f"Document {document_id} not found."},
        )
    if conversation_id is not None and doc.conversation_id != conversation_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "document_access_denied",
                "message": "This document does not belong to the active conversation.",
            },
        )
    return doc


@router.post("/documents/upload", response_model=DocumentUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_pdf_document(
    file: UploadFile = File(...),
    conversation_id: int | None = Form(default=None),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    ai_service: GeminiService = Depends(get_ai_service),
) -> DocumentUploadResponse:
    raw_bytes = await file.read()

    ai_ocr_fn = None
    if settings.enable_pdf_ocr and settings.enable_ai_ocr and (settings.gemini_api_key or "").strip():
        ai_ocr_fn = ai_service.ocr_image_bytes

    try:
        clean_name = pdf_service.validate_pdf_upload(
            filename=file.filename,
            content_type=file.content_type,
            data=raw_bytes,
            max_bytes=settings.max_pdf_bytes,
        )
        extracted = pdf_service.extract_pdf_content(
            raw_bytes,
            settings=settings,
            ai_ocr_callback=ai_ocr_fn,
        )
    except pdf_service.PdfProcessingError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        ) from exc

    if conversation_id is not None:
        conv = conversation_service.get_conversation_or_none(db, conversation_id)
        if not conv:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"code": "conversation_not_found", "message": f"Conversation {conversation_id} not found."},
            )
    else:
        conv = conversation_service.create_conversation(db, title=f"PDF: {clean_name[:46]}")

    stored_filename, _saved_path = pdf_service.save_uploaded_pdf(settings, raw_bytes)

    try:
        chapters_json = json.dumps([c.model_dump() for c in extracted.chapters], ensure_ascii=False)
        chunks = pdf_service.build_chunks(extracted.pages)
        extracted.extraction_report.total_chunks = len(chunks)
        report_json = json.dumps(extracted.extraction_report.model_dump(), ensure_ascii=False)

        doc = Document(
            conversation_id=conv.id,
            original_filename=clean_name,
            stored_filename=stored_filename,
            file_size=len(raw_bytes),
            page_count=extracted.page_count,
            status=extracted.status,
            is_scanned=extracted.is_scanned,
            error_message=extracted.error_message,
            extracted_text=extracted.full_text,
            chapters_json=chapters_json,
            summaries_json="{}",
            extraction_report_json=report_json,
            summary_stats_json="{}",
        )
        db.add(doc)
        db.flush()

        for chunk in chunks:
            chunk.document_id = doc.id
            db.add(chunk)

        if conv.title == "New Chat":
            conv.title = f"PDF: {clean_name[:46]}"
        conv.updated_at = conversation_service.utc_now()
        db.add(conv)
        db.commit()
        db.refresh(doc)
        db.refresh(conv)
    except Exception:
        db.rollback()
        pdf_service.delete_stored_pdf(settings, stored_filename)
        raise

    return DocumentUploadResponse(
        document=pdf_service.document_to_out(doc, chunk_count=len(chunks)),
        conversation=conversation_service.conversation_to_out(db, conv),
    )


@router.get("/documents/{document_id}", response_model=DocumentOut)
def get_document(
    document_id: int,
    conversation_id: int | None = Query(default=None, ge=1),
    db: Session = Depends(get_db),
) -> DocumentOut:
    doc = _get_document_or_404(db, document_id, conversation_id=conversation_id)
    return pdf_service.document_to_out(doc)


@router.get("/conversations/{conversation_id}/documents", response_model=list[DocumentOut])
def list_conversation_documents(
    conversation_id: int,
    db: Session = Depends(get_db),
) -> list[DocumentOut]:
    conv = conversation_service.get_conversation_or_none(db, conversation_id)
    if not conv:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Conversation {conversation_id} not found.",
        )
    docs = list(
        db.scalars(
            select(Document)
            .where(Document.conversation_id == conversation_id)
            .order_by(Document.created_at.desc(), Document.id.desc())
        ).all()
    )
    return [pdf_service.document_to_out(d) for d in docs]


@router.delete("/documents/{document_id}", status_code=status.HTTP_200_OK)
def delete_document(
    document_id: int,
    conversation_id: int | None = Query(default=None, ge=1),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, object]:
    doc = _get_document_or_404(db, document_id, conversation_id=conversation_id)
    stored_filename = doc.stored_filename
    db.delete(doc)
    db.commit()
    pdf_service.delete_stored_pdf(settings, stored_filename)
    return {"deleted": True, "document_id": document_id}


@router.post("/documents/{document_id}/summarize", response_model=DocumentSummaryResponse)
def summarize_document(
    document_id: int,
    payload: DocumentSummarizeRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    ai_service: GeminiService = Depends(get_ai_service),
) -> DocumentSummaryResponse:
    doc = _get_document_or_404(db, document_id, conversation_id=payload.conversation_id)

    chunks = list(doc.chunks)
    if not chunks or not doc.extracted_text.strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "code": "scanned_ocr_required",
                "message": doc.error_message
                or "No selectable text could be extracted from this PDF. OCR is required.",
            },
        )

    cache_key = f"{payload.summary_type}:{payload.language}"
    cached_map: dict[str, str] = {}
    cached_stats_map: dict[str, dict] = {}
    if doc.summaries_json:
        try:
            loaded = json.loads(doc.summaries_json)
            if isinstance(loaded, dict):
                cached_map = loaded
        except json.JSONDecodeError:
            cached_map = {}
    if doc.summary_stats_json:
        try:
            loaded_stats = json.loads(doc.summary_stats_json)
            if isinstance(loaded_stats, dict):
                cached_stats_map = loaded_stats
        except json.JSONDecodeError:
            cached_stats_map = {}

    if not payload.force_refresh and cache_key in cached_map:
        cached_stats = (
            SummaryStats(**cached_stats_map[cache_key])
            if cache_key in cached_stats_map
            else None
        )
        return DocumentSummaryResponse(
            document_id=doc.id,
            summary_type=payload.summary_type,
            language=payload.language,
            content=cached_map[cache_key],
            cached=True,
            model_used=settings.resolved_model,
            summary_stats=cached_stats,
        )

    chapters_hint = ""
    if doc.chapters_json:
        try:
            ch_list = json.loads(doc.chapters_json)
            if ch_list:
                chapters_hint = "Detected Chapters/Sections:\n" + "\n".join(
                    f"- {c['title']} (starts Page {c['page']})" for c in ch_list
                ) + "\n\n"
        except Exception:
            pass

    all_pages_covered = pdf_service.collect_covered_pages(chunks)
    page_range_text = pdf_service.format_page_ranges(all_pages_covered)

    try:
        if len(doc.extracted_text) <= pdf_service.SINGLE_PASS_MAX_CHARS:
            # Single-pass over 100% of extracted text
            system_instruction = build_pdf_summary_instructions(
                summary_type=payload.summary_type,
                language=payload.language,
            )
            prompt = (
                f"Document Filename: {doc.original_filename}\n"
                f"Total PDF Pages: {doc.page_count} | Pages Extracted: {page_range_text}\n\n"
                f"{chapters_hint}"
                f"Complete Extracted PDF Content:\n{doc.extracted_text}"
            )
            summary_text, model_used = ai_service.generate_from_prompt(
                system_instruction=system_instruction,
                prompt=prompt,
                max_output_tokens=2200,
            )
            stats = SummaryStats(
                total_pages=doc.page_count,
                total_chunks=len(chunks),
                chunks_summarized=len(chunks),
                pages_covered=all_pages_covered,
                page_range_text=page_range_text,
                hierarchical_used=False,
                batches_processed=1,
            )
        else:
            # True Hierarchical Map-Reduce over ALL chunks (zero chunks dropped)
            batches = pdf_service.build_summary_batches(chunks)
            map_instruction = build_batch_digest_instructions()

            def process_batch(batch_idx: int, batch_chunks: list[DocumentChunk]) -> tuple[int, str, list[int]]:
                batch_pages = pdf_service.collect_covered_pages(batch_chunks)
                batch_range = pdf_service.format_page_ranges(batch_pages)
                batch_text = "\n\n".join(ch.content for ch in batch_chunks)
                batch_prompt = (
                    f"Document: {doc.original_filename} (Batch {batch_idx + 1} of {len(batches)}, "
                    f"Pages {batch_range})\n\n"
                    f"PDF Pages Content:\n{batch_text}"
                )
                digest, _m = ai_service.generate_from_prompt(
                    system_instruction=map_instruction,
                    prompt=batch_prompt,
                    max_output_tokens=1200,
                )
                return len(batch_chunks), f"=== Section Batch {batch_idx + 1} (Pages {batch_range}) ===\n{digest}", batch_pages

            batch_digests: list[str] = [""] * len(batches)
            chunks_summarized = 0
            covered_pages_set: set[int] = set()

            with ThreadPoolExecutor(max_workers=min(3, len(batches))) as pool:
                futures = [
                    (idx, pool.submit(process_batch, idx, batch))
                    for idx, batch in enumerate(batches)
                ]
                for idx, fut in futures:
                    cnt, digest_text, b_pages = fut.result()
                    chunks_summarized += cnt
                    covered_pages_set.update(b_pages)
                    batch_digests[idx] = digest_text

            combined_digests = "\n\n".join(batch_digests)
            reduce_instruction = build_hierarchical_reduce_instructions(
                summary_type=payload.summary_type,
                language=payload.language,
            )
            covered_sorted = sorted(covered_pages_set)
            covered_range_str = pdf_service.format_page_ranges(covered_sorted)
            reduce_prompt = (
                f"Document Filename: {doc.original_filename}\n"
                f"Total PDF Pages: {doc.page_count} | Pages Covered Across All Batches: {covered_range_str}\n"
                f"Total Chunks Synthesized: {chunks_summarized}/{len(chunks)}\n\n"
                f"{chapters_hint}"
                f"Complete Section Digests Covering Entire Document:\n{combined_digests}"
            )
            summary_text, model_used = ai_service.generate_from_prompt(
                system_instruction=reduce_instruction,
                prompt=reduce_prompt,
                max_output_tokens=2600,
            )
            stats = SummaryStats(
                total_pages=doc.page_count,
                total_chunks=len(chunks),
                chunks_summarized=chunks_summarized,
                pages_covered=covered_sorted,
                page_range_text=covered_range_str,
                hierarchical_used=True,
                batches_processed=len(batches),
            )
    except AIServiceError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        ) from exc

    cached_map[cache_key] = summary_text
    cached_stats_map[cache_key] = stats.model_dump()
    doc.summaries_json = json.dumps(cached_map, ensure_ascii=False)
    doc.summary_stats_json = json.dumps(cached_stats_map, ensure_ascii=False)
    db.add(doc)
    db.commit()

    return DocumentSummaryResponse(
        document_id=doc.id,
        summary_type=payload.summary_type,
        language=payload.language,
        content=summary_text,
        cached=False,
        model_used=model_used,
        summary_stats=stats,
    )


@router.post("/documents/{document_id}/ask", response_model=DocumentAskResponse)
def ask_document(
    document_id: int,
    payload: DocumentAskRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    ai_service: GeminiService = Depends(get_ai_service),
) -> DocumentAskResponse:
    doc = _get_document_or_404(db, document_id, conversation_id=payload.conversation_id)

    chunks = list(doc.chunks)
    if not chunks or not doc.extracted_text.strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "code": "scanned_ocr_required",
                "message": doc.error_message
                or "This PDF appears to be scanned/image-only and requires OCR before asking questions.",
            },
        )

    conv = conversation_service.get_conversation_or_none(db, doc.conversation_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Associated conversation not found.")

    relevant_chunks = pdf_service.retrieve_relevant_chunks(payload.question, chunks)

    excerpts_block = "\n\n".join(
        f"[Excerpt {i + 1} | Pages {ch.page_start}-{ch.page_end}"
        + (f" | Section: {ch.section_title}" if ch.section_title else "")
        + f"]\n{ch.content}"
        for i, ch in enumerate(relevant_chunks)
    )

    chapters_context = ""
    if doc.chapters_json:
        try:
            ch_list = json.loads(doc.chapters_json)
            if ch_list:
                chapters_context = (
                    "Document Table of Contents / Detected Sections:\n"
                    + "\n".join(f"- {c['title']} (Page {c['page']})" for c in ch_list)
                    + "\n\n"
                )
        except Exception:
            pass

    recent_history = conversation_service.get_bounded_context(
        db, conv.id, max_messages=min(6, settings.max_history_messages)
    )
    history_snippet = ""
    if recent_history:
        history_snippet = (
            "Recent Conversation Context:\n"
            + "\n".join(f"{m['role'].upper()}: {m['content'][:350]}" for m in recent_history[-4:])
            + "\n\n"
        )

    system_instruction = build_pdf_qa_instructions(
        mode=payload.mode,
        language=payload.language,
    )
    prompt = (
        f"Uploaded Document: {doc.original_filename} ({doc.page_count} pages, {len(chunks)} total chunks)\n\n"
        f"{chapters_context}"
        f"{history_snippet}"
        f"Retrieved PDF Excerpts:\n{excerpts_block}\n\n"
        f"User Question: {payload.question}"
    )

    user_msg = conversation_service.add_message(
        db=db,
        conversation=conv,
        role="user",
        content=payload.question,
        mode=payload.mode,
        language=payload.language,
    )

    try:
        raw_reply, model_used = ai_service.generate_from_prompt(
            system_instruction=system_instruction,
            prompt=prompt,
            max_output_tokens=1500,
        )
    except AIServiceError as exc:
        db.delete(user_msg)
        db.commit()
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        ) from exc

    clean_reply, follow_ups = parse_response_and_follow_ups(raw_reply)
    if not clean_reply:
        clean_reply = raw_reply

    assistant_msg = conversation_service.add_message(
        db=db,
        conversation=conv,
        role="assistant",
        content=clean_reply,
        mode=payload.mode,
        language=payload.language,
        follow_ups=follow_ups,
    )

    sources = [
        DocumentSourceExcerpt(
            page_start=ch.page_start,
            page_end=ch.page_end,
            section_title=ch.section_title,
            snippet=ch.content[:180].replace("\n", " ").strip() + ("..." if len(ch.content) > 180 else ""),
        )
        for ch in relevant_chunks
    ]

    return DocumentAskResponse(
        conversation=conversation_service.conversation_to_out(db, conv),
        user_message=conversation_service.message_to_out(db, user_msg),
        assistant_message=conversation_service.message_to_out(db, assistant_msg),
        sources=sources,
        follow_up_questions=follow_ups,
        model_used=model_used,
    )
