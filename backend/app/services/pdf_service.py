import io
import json
import math
import re
import shutil
import uuid
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import pymupdf
from PIL import Image
import pytesseract

from app.config import Settings
from app.models.chat import Document, DocumentChunk
from app.schemas import (
    DocumentChapter,
    DocumentOut,
    ExtractionReport,
    PageExtractionDetail,
    SummaryStats,
)

PDF_MAGIC = b"%PDF-"
MIN_PAGE_ALNUM_CHARS = 20
CHUNK_TARGET_CHARS = 2200
CHUNK_OVERLAP_CHARS = 220
SINGLE_PASS_MAX_CHARS = 22000
MAP_BATCH_MAX_CHARS = 16000
MAX_QA_CONTEXT_CHARS = 22000

CHAPTER_HEADING_RE = re.compile(
    r"^(?:chapter\s+\d+|unit\s+[ivx\d]+|module\s+\d+|section\s+\d+(?:\.\d+)*|\d+(?:\.\d+)?\s+[A-Z]).{2,100}$",
    re.IGNORECASE,
)

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "does", "explain",
    "for", "from", "give", "how", "i", "in", "is", "it", "me", "of", "on", "or",
    "please", "short", "simple", "summarize", "summary", "tell", "that", "the", "this",
    "to", "what", "when", "where", "which", "who", "why", "with", "words", "about",
    "document", "pdf", "file", "page", "pages", "chapter",
}


class PdfProcessingError(Exception):
    """Domain error for invalid, corrupted, oversized, or inaccessible PDFs."""

    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


@dataclass
class ExtractedPage:
    page_number: int
    text: str
    status: str  # "extracted" | "ocr_processed" | "ocr_required" | "empty" | "error"
    char_count: int
    section_title: str | None = None
    error_detail: str | None = None


@dataclass
class ExtractedPdfResult:
    page_count: int
    pages: list[ExtractedPage]
    chapters: list[DocumentChapter]
    full_text: str
    is_scanned: bool
    status: str  # "processed" | "partial" | "scanned_ocr_required" | "failed"
    error_message: str | None
    extraction_report: ExtractionReport


def sanitize_filename(filename: str | None) -> str:
    """Strip directory paths and unsafe characters to prevent path traversal."""
    base = Path(filename or "document.pdf").name
    cleaned = re.sub(r"[^A-Za-z0-9._ -]", "_", base).strip()
    if not cleaned:
        cleaned = "document.pdf"
    if not cleaned.lower().endswith(".pdf"):
        cleaned += ".pdf"
    return cleaned[:200]


def get_safe_upload_path(upload_dir: str | Path, stored_filename: str) -> Path:
    """Resolve upload file path strictly inside upload_dir."""
    root = Path(upload_dir).resolve()
    root.mkdir(parents=True, exist_ok=True)
    safe_name = Path(stored_filename).name
    target = (root / safe_name).resolve()
    if target.parent != root:
        raise PdfProcessingError(400, "invalid_path", "Invalid file path.")
    return target


def validate_pdf_upload(filename: str | None, content_type: str | None, data: bytes, max_bytes: int) -> str:
    """Validate extension, magic header, and size before saving or parsing."""
    raw_name = Path(filename or "").name
    if not raw_name.lower().endswith(".pdf"):
        raise PdfProcessingError(
            400,
            "invalid_file_type",
            "Only PDF files (.pdf) are supported.",
        )

    if content_type and content_type.lower() not in (
        "application/pdf",
        "application/x-pdf",
        "application/octet-stream",
        "binary/octet-stream",
    ):
        raise PdfProcessingError(
            400,
            "invalid_content_type",
            f"Unsupported content type '{content_type}'. Please upload a valid PDF file.",
        )

    if not data or len(data) == 0:
        raise PdfProcessingError(400, "empty_file", "The uploaded PDF file is empty.")

    if len(data) > max_bytes:
        max_mb = max_bytes / (1024 * 1024)
        raise PdfProcessingError(
            413,
            "file_too_large",
            f"PDF exceeds the maximum allowed size of {max_mb:.0f} MB.",
        )

    if PDF_MAGIC not in data[:1024]:
        raise PdfProcessingError(
            400,
            "invalid_pdf_signature",
            "The uploaded file does not appear to be a valid PDF document.",
        )

    return sanitize_filename(raw_name)


def _find_tesseract_binary(settings: Settings | None) -> str | None:
    if settings and settings.tesseract_cmd and Path(settings.tesseract_cmd).exists():
        return settings.tesseract_cmd
    found = shutil.which("tesseract")
    if found:
        return found
    for candidate in (
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
    ):
        if Path(candidate).exists():
            return candidate
    return None


def _run_tesseract_ocr(png_bytes: bytes, tesseract_exe: str) -> str:
    pytesseract.pytesseract.tesseract_cmd = tesseract_exe
    img = Image.open(io.BytesIO(png_bytes))
    text = pytesseract.image_to_string(img)
    return (text or "").strip()


def _detect_heading_in_page(text: str) -> str | None:
    for raw_line in text.splitlines()[:15]:
        line = re.sub(r"\s+", " ", raw_line).strip()
        if not line or len(line) < 4 or len(line) > 105:
            continue
        if CHAPTER_HEADING_RE.match(line):
            return line
    return None


def _extract_page_text_with_layout(page: pymupdf.Page) -> str:
    """Extract text preserving reading order, paragraphs, lists, and detected tables."""
    # Sort blocks by vertical then horizontal reading position
    blocks = page.get_text("blocks", sort=True)
    text_blocks: list[str] = []
    for blk in blocks:
        # blk = (x0, y0, x1, y1, text, block_no, block_type); block_type 0 == text
        if len(blk) >= 7 and blk[6] == 0:
            raw = str(blk[4] or "").strip()
            if raw:
                cleaned_blk = re.sub(r"[ \t]+", " ", raw)
                cleaned_blk = re.sub(r"\n{2,}", "\n", cleaned_blk).strip()
                if cleaned_blk:
                    text_blocks.append(cleaned_blk)

    body = "\n\n".join(text_blocks)

    # Fallback to plain text if blocks yielded nothing
    if not body:
        plain = page.get_text("text", sort=True) or ""
        body = re.sub(r"[ \t]+", " ", plain)
        body = re.sub(r"\n{3,}", "\n\n", body).strip()

    # Append markdown-formatted tables if tables are detected cleanly
    try:
        finder = page.find_tables()
        if finder and getattr(finder, "tables", None):
            table_md_parts: list[str] = []
            for tbl in finder.tables:
                rows = tbl.extract()
                if not rows or len(rows) < 2:
                    continue
                clean_rows = [
                    [re.sub(r"\s+", " ", str(cell or "")).strip() for cell in row]
                    for row in rows
                ]
                header = "| " + " | ".join(clean_rows[0]) + " |"
                sep = "| " + " | ".join("---" for _ in clean_rows[0]) + " |"
                data_lines = ["| " + " | ".join(r) + " |" for r in clean_rows[1:]]
                table_md_parts.append("\n".join([header, sep, *data_lines]))
            if table_md_parts:
                body = (body + "\n\n[Extracted Tables]\n" + "\n\n".join(table_md_parts)).strip()
    except Exception:
        pass

    return body.strip()


def extract_pdf_content(
    data: bytes,
    settings: Settings | None = None,
    ai_ocr_callback: Callable[[bytes, int], str] | None = None,
) -> ExtractedPdfResult:
    """Extract text from EVERY page using PyMuPDF, run configurable OCR on image pages, and build a full report."""
    try:
        pdf_doc = pymupdf.open(stream=data, filetype="pdf")
    except Exception as exc:
        raise PdfProcessingError(
            400,
            "corrupted_pdf",
            "The uploaded PDF appears to be corrupted or unreadable.",
        ) from exc

    try:
        if pdf_doc.is_encrypted:
            if not pdf_doc.authenticate(""):
                raise PdfProcessingError(
                    400,
                    "encrypted_pdf",
                    "This PDF is password-protected. Please upload an unencrypted PDF.",
                )

        page_count = pdf_doc.page_count
        if page_count == 0:
            raise PdfProcessingError(400, "empty_pdf", "This PDF contains zero pages.")

        # Extract TOC / Bookmarks
        toc_chapters: list[DocumentChapter] = []
        page_to_chapter: dict[int, str] = {}
        try:
            for _lvl, title, pno in pdf_doc.get_toc(simple=True):
                clean_title = re.sub(r"\s+", " ", str(title or "")).strip()
                if clean_title and isinstance(pno, int) and 1 <= pno <= page_count:
                    toc_chapters.append(DocumentChapter(title=clean_title[:140], page=pno))
                    page_to_chapter.setdefault(pno, clean_title[:140])
        except Exception:
            pass

        tesseract_exe = _find_tesseract_binary(settings)
        enable_ocr = settings.enable_pdf_ocr if settings else True
        enable_ai_ocr = settings.enable_ai_ocr if settings else True
        max_ocr_pages = settings.max_ocr_pages if settings else 15

        pages: list[ExtractedPage] = []
        page_details: list[PageExtractionDetail] = []
        detected_chapters: list[DocumentChapter] = list(toc_chapters)
        current_section: str | None = None

        pages_extracted = 0
        pages_ocr_processed = 0
        pages_requiring_ocr: list[int] = []
        pages_failed: list[int] = []
        pages_empty: list[int] = []
        total_extracted_chars = 0
        ocr_engine_used: str | None = None
        ocr_attempts = 0

        for idx in range(page_count):
            page_num = idx + 1
            if page_num in page_to_chapter:
                current_section = page_to_chapter[page_num]

            try:
                page = pdf_doc.load_page(idx)
                extracted_text = _extract_page_text_with_layout(page)
                alnum_count = len(re.findall(r"[A-Za-z0-9\u0900-\u0D7F]", extracted_text))

                if alnum_count >= MIN_PAGE_ALNUM_CHARS:
                    if page_num not in page_to_chapter:
                        heading = _detect_heading_in_page(extracted_text)
                        if heading:
                            current_section = heading
                            if not any(c.page == page_num and c.title == heading for c in detected_chapters):
                                detected_chapters.append(DocumentChapter(title=heading, page=page_num))

                    char_count = len(extracted_text)
                    total_extracted_chars += char_count
                    pages_extracted += 1
                    pages.append(
                        ExtractedPage(
                            page_number=page_num,
                            text=extracted_text,
                            status="extracted",
                            char_count=char_count,
                            section_title=current_section,
                        )
                    )
                    page_details.append(
                        PageExtractionDetail(
                            page_number=page_num,
                            status="extracted",
                            char_count=char_count,
                            section_title=current_section,
                        )
                    )
                    continue

                # Low/no selectable text: check for images or drawings (scanned page)
                has_visuals = bool(page.get_images(full=False)) or bool(page.get_drawings())
                ocr_text = ""

                if has_visuals and enable_ocr and ocr_attempts < max_ocr_pages:
                    pix = page.get_pixmap(dpi=180)
                    png_bytes = pix.tobytes("png")

                    if tesseract_exe:
                        try:
                            ocr_attempts += 1
                            ocr_text = _run_tesseract_ocr(png_bytes, tesseract_exe)
                            if ocr_text:
                                ocr_engine_used = "tesseract"
                        except Exception:
                            ocr_text = ""

                    if not ocr_text and enable_ai_ocr and ai_ocr_callback is not None:
                        try:
                            ocr_attempts += 1
                            ocr_text = ai_ocr_callback(png_bytes, page_num)
                            if ocr_text:
                                ocr_engine_used = "gemini_vision"
                        except Exception:
                            ocr_text = ""

                ocr_alnum = len(re.findall(r"[A-Za-z0-9\u0900-\u0D7F]", ocr_text))
                if ocr_alnum >= MIN_PAGE_ALNUM_CHARS:
                    char_count = len(ocr_text)
                    total_extracted_chars += char_count
                    pages_ocr_processed += 1
                    heading = _detect_heading_in_page(ocr_text)
                    if heading and page_num not in page_to_chapter:
                        current_section = heading
                        detected_chapters.append(DocumentChapter(title=heading, page=page_num))
                    pages.append(
                        ExtractedPage(
                            page_number=page_num,
                            text=ocr_text,
                            status="ocr_processed",
                            char_count=char_count,
                            section_title=current_section,
                        )
                    )
                    page_details.append(
                        PageExtractionDetail(
                            page_number=page_num,
                            status="ocr_processed",
                            char_count=char_count,
                            section_title=current_section,
                        )
                    )
                elif has_visuals or not extracted_text:
                    # Treat visual-without-text (or blank page inside scanned doc) accurately
                    if has_visuals:
                        pages_requiring_ocr.append(page_num)
                        pages.append(
                            ExtractedPage(
                                page_number=page_num,
                                text="",
                                status="ocr_required",
                                char_count=0,
                                section_title=current_section,
                            )
                        )
                        page_details.append(
                            PageExtractionDetail(
                                page_number=page_num,
                                status="ocr_required",
                                char_count=0,
                                section_title=current_section,
                                error_detail="Image-only/scanned page requiring OCR.",
                            )
                        )
                    else:
                        pages_empty.append(page_num)
                        pages.append(
                            ExtractedPage(
                                page_number=page_num,
                                text="",
                                status="empty",
                                char_count=0,
                                section_title=current_section,
                            )
                        )
                        page_details.append(
                            PageExtractionDetail(
                                page_number=page_num,
                                status="empty",
                                char_count=0,
                                section_title=current_section,
                                error_detail="No selectable text or images on this page.",
                            )
                        )
                else:
                    # Very short genuine text page (e.g. cover/title snippet < 20 chars)
                    char_count = len(extracted_text)
                    total_extracted_chars += char_count
                    pages_extracted += 1
                    pages.append(
                        ExtractedPage(
                            page_number=page_num,
                            text=extracted_text,
                            status="extracted",
                            char_count=char_count,
                            section_title=current_section,
                        )
                    )
                    page_details.append(
                        PageExtractionDetail(
                            page_number=page_num,
                            status="extracted",
                            char_count=char_count,
                            section_title=current_section,
                        )
                    )

            except Exception as exc:
                pages_failed.append(page_num)
                err_msg = str(exc) or "Unknown page extraction error"
                pages.append(
                    ExtractedPage(
                        page_number=page_num,
                        text="",
                        status="error",
                        char_count=0,
                        section_title=current_section,
                        error_detail=err_msg,
                    )
                )
                page_details.append(
                    PageExtractionDetail(
                        page_number=page_num,
                        status="error",
                        char_count=0,
                        section_title=current_section,
                        error_detail=err_msg,
                    )
                )
    finally:
        pdf_doc.close()

    # If every page was empty (e.g., blank scanned sheets with no image streams detected), flag as needing OCR
    usable_pages = pages_extracted + pages_ocr_processed
    if usable_pages == 0 and not pages_requiring_ocr and pages_empty:
        pages_requiring_ocr = list(pages_empty)
        pages_empty = []
        for detail in page_details:
            detail.status = "ocr_required"
            detail.error_detail = "No selectable text detected; OCR is required."

    warnings: list[str] = []
    if pages_requiring_ocr:
        ocr_ranges = format_page_ranges(pages_requiring_ocr)
        warnings.append(
            f"OCR required on {len(pages_requiring_ocr)} page(s) ({ocr_ranges}). "
            + (
                "Install Tesseract OCR or enable AI Vision OCR to extract those pages."
                if not tesseract_exe
                else "OCR could not recover readable text from those pages."
            )
        )
    if pages_failed:
        warnings.append(
            f"Extraction failed on {len(pages_failed)} page(s): {format_page_ranges(pages_failed)}."
        )
    if pages_empty and usable_pages > 0:
        warnings.append(
            f"{len(pages_empty)} blank/empty page(s) detected: {format_page_ranges(pages_empty)}."
        )

    if usable_pages == 0 and pages_requiring_ocr:
        doc_status = "scanned_ocr_required"
        is_scanned = True
        doc_error = (
            f"This PDF appears to be scanned or image-based across {len(pages_requiring_ocr)} page(s) "
            f"({format_page_ranges(pages_requiring_ocr)}). OCR is required to read it."
        )
    elif usable_pages == 0:
        doc_status = "failed"
        is_scanned = False
        doc_error = "No readable text could be extracted from any page of this PDF."
    elif pages_requiring_ocr or pages_failed:
        doc_status = "partial"
        is_scanned = False
        doc_error = " ".join(warnings)
    else:
        doc_status = "processed"
        is_scanned = False
        doc_error = None

    formatted_pages = []
    for p in pages:
        if p.text:
            tag = " (OCR)" if p.status == "ocr_processed" else ""
            sec = f" | {p.section_title}" if p.section_title else ""
            formatted_pages.append(f"[Page {p.page_number}{tag}{sec}]\n{p.text}")
    full_text = "\n\n".join(formatted_pages)

    detected_chapters.sort(key=lambda c: c.page)
    report = ExtractionReport(
        total_pages=page_count,
        pages_extracted=pages_extracted,
        pages_ocr_processed=pages_ocr_processed,
        pages_requiring_ocr=pages_requiring_ocr,
        pages_failed=pages_failed,
        pages_empty=pages_empty,
        total_extracted_chars=total_extracted_chars,
        total_chunks=0,
        ocr_engine=ocr_engine_used,
        warnings=warnings,
        page_details=page_details,
    )

    return ExtractedPdfResult(
        page_count=page_count,
        pages=pages,
        chapters=detected_chapters,
        full_text=full_text,
        is_scanned=is_scanned,
        status=doc_status,
        error_message=doc_error,
        extraction_report=report,
    )


def format_page_ranges(pages: list[int]) -> str:
    """Format sorted/unsorted page numbers into compact ranges like '1-3, 5, 7-10'."""
    if not pages:
        return ""
    unique = sorted(set(pages))
    ranges: list[str] = []
    start = prev = unique[0]
    for p in unique[1:]:
        if p == prev + 1:
            prev = p
        else:
            ranges.append(f"{start}-{prev}" if start != prev else str(start))
            start = prev = p
    ranges.append(f"{start}-{prev}" if start != prev else str(start))
    return ", ".join(ranges)


def _split_long_page_preserving_paragraphs(tagged_prefix: str, text: str, max_chars: int) -> list[str]:
    """Split a single very large page on paragraph boundaries first, falling back to character slices."""
    paragraphs = [p.strip() for p in re.split(r"\n{2,}", text) if p.strip()]
    pieces: list[str] = []
    cur = tagged_prefix

    for para in paragraphs:
        if len(para) > max_chars - len(tagged_prefix) - 4:
            if cur != tagged_prefix:
                pieces.append(cur)
                cur = tagged_prefix
            start = 0
            step = max(400, max_chars - len(tagged_prefix) - 4)
            while start < len(para):
                end = min(len(para), start + step)
                pieces.append(f"{tagged_prefix}\n{para[start:end]}")
                if end >= len(para):
                    break
                start = max(0, end - CHUNK_OVERLAP_CHARS)
            continue

        candidate = f"{cur}\n\n{para}" if cur != tagged_prefix else f"{cur}\n{para}"
        if len(candidate) <= max_chars:
            cur = candidate
        else:
            pieces.append(cur)
            cur = f"{tagged_prefix}\n{para}"

    if cur != tagged_prefix:
        pieces.append(cur)
    return pieces or [f"{tagged_prefix}\n{text[:max_chars]}"]


def build_chunks(pages: list[ExtractedPage]) -> list[DocumentChunk]:
    """Split ALL extracted pages into paragraph-preserving, page-tagged chunks without dropping any text."""
    chunks: list[DocumentChunk] = []
    buffer = ""
    buf_page_start: int | None = None
    buf_page_end: int | None = None
    buf_section: str | None = None
    chunk_idx = 0

    def flush(text: str, p_start: int, p_end: int, section: str | None) -> None:
        nonlocal chunk_idx
        clean = text.strip()
        if not clean:
            return
        chunks.append(
            DocumentChunk(
                chunk_index=chunk_idx,
                page_start=p_start,
                page_end=p_end,
                section_title=section,
                content=clean,
                token_estimate=max(1, len(clean) // 4),
            )
        )
        chunk_idx += 1

    for page in pages:
        if not page.text:
            continue
        tagged_prefix = f"[Page {page.page_number}]"
        tagged = f"{tagged_prefix}\n{page.text}"

        if len(tagged) > CHUNK_TARGET_CHARS:
            if buffer and buf_page_start is not None and buf_page_end is not None:
                flush(buffer, buf_page_start, buf_page_end, buf_section)
                buffer = ""
                buf_page_start = None
                buf_page_end = None

            for piece in _split_long_page_preserving_paragraphs(tagged_prefix, page.text, CHUNK_TARGET_CHARS):
                flush(piece, page.page_number, page.page_number, page.section_title)
            continue

        if buf_page_start is None:
            buf_page_start = page.page_number
            buf_page_end = page.page_number
            buf_section = page.section_title
            buffer = tagged
        elif len(buffer) + len(tagged) + 2 <= CHUNK_TARGET_CHARS:
            buffer += "\n\n" + tagged
            buf_page_end = page.page_number
            if page.section_title and not buf_section:
                buf_section = page.section_title
        else:
            flush(buffer, buf_page_start, buf_page_end or buf_page_start, buf_section)
            buffer = tagged
            buf_page_start = page.page_number
            buf_page_end = page.page_number
            buf_section = page.section_title

    if buffer and buf_page_start is not None:
        flush(buffer, buf_page_start, buf_page_end or buf_page_start, buf_section)

    return chunks


def build_summary_batches(
    chunks: list[DocumentChunk],
    max_batch_chars: int = MAP_BATCH_MAX_CHARS,
) -> list[list[DocumentChunk]]:
    """Group ALL document chunks into sequential batches so hierarchical summarization covers 100% of pages."""
    if not chunks:
        return []
    batches: list[list[DocumentChunk]] = []
    cur_batch: list[DocumentChunk] = []
    cur_chars = 0

    for ch in chunks:
        ch_len = len(ch.content) + 64
        if cur_batch and cur_chars + ch_len > max_batch_chars:
            batches.append(cur_batch)
            cur_batch = [ch]
            cur_chars = ch_len
        else:
            cur_batch.append(ch)
            cur_chars += ch_len

    if cur_batch:
        batches.append(cur_batch)
    return batches


def collect_covered_pages(chunks: list[DocumentChunk]) -> list[int]:
    covered: set[int] = set()
    for ch in chunks:
        # Check exact [Page N] markers inside content when available
        explicit = [int(p) for p in re.findall(r"\[Page\s+(\d+)\]", ch.content)]
        if explicit:
            covered.update(explicit)
        else:
            covered.update(range(ch.page_start, ch.page_end + 1))
    return sorted(covered)


def retrieve_relevant_chunks(
    question: str,
    chunks: list[DocumentChunk],
    max_chars: int = MAX_QA_CONTEXT_CHARS,
    top_k: int = 10,
) -> list[DocumentChunk]:
    """Search ALL chunks across the entire document using page/chapter matching + IDF-weighted keyword scoring."""
    if not chunks:
        return []

    q_lower = question.lower()
    max_page = max(ch.page_end for ch in chunks)

    # 1. Explicit page queries ("page 10", "pages 15-20", "last page", "final page")
    page_nums = {int(m) for m in re.findall(r"\bpages?\s+(\d+)\b", q_lower)}
    for a, b in re.findall(r"\bpages?\s+(\d+)\s*(?:-|to)\s*(\d+)\b", q_lower):
        lo, hi = min(int(a), int(b)), max(int(a), int(b))
        page_nums.update(range(lo, min(hi + 1, lo + 10)))
    if any(phrase in q_lower for phrase in ("last page", "final page", "end of the document", "conclusion")):
        page_nums.add(max_page)

    # 2. Explicit chapter/section queries
    chapter_matches = re.findall(r"\b(?:chapter|unit|module|section)\s+([a-z0-9.]+)\b", q_lower)

    # 3. IDF-weighted keyword tokens across ALL chunks
    tokens = [
        tok for tok in re.findall(r"[a-z0-9\u0900-\u0D7F]{2,}", q_lower) if tok not in STOPWORDS
    ]
    total_docs = len(chunks)
    doc_freqs: Counter[str] = Counter()
    chunk_texts_lower = [ch.content.lower() for ch in chunks]
    for txt in chunk_texts_lower:
        for tok in set(tokens):
            if tok in txt:
                doc_freqs[tok] += 1

    scored: list[tuple[float, int, DocumentChunk]] = []
    for idx, ch in enumerate(chunks):
        score = 0.0
        text_lower = chunk_texts_lower[idx]
        sec_lower = (ch.section_title or "").lower()

        if page_nums:
            for p in page_nums:
                if ch.page_start <= p <= ch.page_end:
                    score += 80.0

        for cm in chapter_matches:
            if cm in sec_lower or re.search(rf"\b(?:chapter|unit|module|section)\s+{re.escape(cm)}\b", text_lower):
                score += 45.0

        for tok in tokens:
            count = text_lower.count(tok)
            if count > 0:
                idf = math.log((total_docs + 1) / (doc_freqs[tok] + 0.5)) + 1.0
                score += (1.0 + math.log(count)) * idf * 3.0
            if tok in sec_lower:
                score += 8.0

        scored.append((score, -idx, ch))

    scored.sort(reverse=True)
    selected: list[DocumentChunk] = []
    selected_ids: set[int] = set()
    used_chars = 0

    for score, _neg_idx, ch in scored:
        if len(selected) >= top_k:
            break
        if score == 0 and selected:
            break
        if used_chars + len(ch.content) > max_chars and selected:
            continue
        selected.append(ch)
        selected_ids.add(ch.chunk_index)
        used_chars += len(ch.content)

    # For broad/overview queries or when few direct matches exist, sample across ALL sections evenly (begin, middle, end)
    is_overview = any(
        w in q_lower
        for w in ("overview", "important topics", "all chapters", "main points", "questions", "topics", "entire", "complete")
    )
    if not selected or (is_overview and len(selected) < min(top_k, total_docs)):
        step_count = min(top_k, total_docs)
        spread_indices = [
            min(total_docs - 1, math.floor(i * (total_docs - 1) / max(1, step_count - 1)))
            for i in range(step_count)
        ]
        for idx in spread_indices:
            ch = chunks[idx]
            if ch.chunk_index in selected_ids:
                continue
            if used_chars + len(ch.content) > max_chars and selected:
                continue
            selected.append(ch)
            selected_ids.add(ch.chunk_index)
            used_chars += len(ch.content)

    selected.sort(key=lambda c: c.chunk_index)
    return selected


def document_to_out(doc: Document, chunk_count: int | None = None) -> DocumentOut:
    chapters: list[DocumentChapter] = []
    if doc.chapters_json:
        try:
            chapters = [DocumentChapter(**item) for item in json.loads(doc.chapters_json)]
        except Exception:
            chapters = []

    summaries: dict[str, str] = {}
    if doc.summaries_json:
        try:
            parsed = json.loads(doc.summaries_json)
            if isinstance(parsed, dict):
                summaries = {str(k): str(v) for k, v in parsed.items()}
        except Exception:
            summaries = {}

    summary_stats: dict[str, SummaryStats] = {}
    if doc.summary_stats_json:
        try:
            parsed_stats = json.loads(doc.summary_stats_json)
            if isinstance(parsed_stats, dict):
                summary_stats = {str(k): SummaryStats(**v) for k, v in parsed_stats.items()}
        except Exception:
            summary_stats = {}

    extraction_report: ExtractionReport | None = None
    if doc.extraction_report_json:
        try:
            extraction_report = ExtractionReport(**json.loads(doc.extraction_report_json))
        except Exception:
            extraction_report = None

    return DocumentOut(
        id=doc.id,
        conversation_id=doc.conversation_id,
        original_filename=doc.original_filename,
        file_size=doc.file_size,
        page_count=doc.page_count,
        status=doc.status,
        is_scanned=doc.is_scanned,
        error_message=doc.error_message,
        chapters=chapters,
        summaries=summaries,
        summary_stats=summary_stats,
        extraction_report=extraction_report,
        chunk_count=chunk_count if chunk_count is not None else len(doc.chunks),
        created_at=doc.created_at,
    )


def save_uploaded_pdf(settings: Settings, data: bytes) -> tuple[str, Path]:
    stored_filename = f"{uuid.uuid4().hex}.pdf"
    target = get_safe_upload_path(settings.upload_dir, stored_filename)
    target.write_bytes(data)
    return stored_filename, target


def delete_stored_pdf(settings: Settings, stored_filename: str) -> None:
    try:
        target = get_safe_upload_path(settings.upload_dir, stored_filename)
        if target.exists() and target.is_file():
            target.unlink()
    except Exception:
        pass
