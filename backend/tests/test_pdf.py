import io
from types import SimpleNamespace
from unittest.mock import MagicMock

import pymupdf
import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.config import Settings
from app.database import Base, get_db
from app.main import app
from app.routes.chat import get_ai_service
from app.services.gemini_service import GeminiService
from app.services.pdf_service import extract_pdf_content


def build_pdf_with_pymupdf(
    pages_text: list[str],
    bookmarks: list[tuple[str, int]] | None = None,
    image_only_pages: dict[int, str] | None = None,
) -> bytes:
    """Create a real multi-page PDF via PyMuPDF with optional bookmarks and image-only pages."""
    doc = pymupdf.open()
    for idx, text in enumerate(pages_text, start=1):
        page = doc.new_page(width=612, height=792)
        if image_only_pages and idx in image_only_pages:
            # Render an image containing text (no selectable PDF text layer)
            img = Image.new("RGB", (600, 200), color="white")
            draw = ImageDraw.Draw(img)
            draw.text((20, 40), image_only_pages[idx], fill="black")
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            page.insert_image(pymupdf.Rect(50, 50, 550, 250), stream=buf.getvalue())
        elif text:
            page.insert_textbox(pymupdf.Rect(50, 50, 562, 742), text, fontsize=11)

    if bookmarks:
        doc.set_toc([[1, title, page_num] for title, page_num in bookmarks])

    out = doc.tobytes()
    doc.close()
    return out


@pytest.fixture()
def pdf_env(tmp_path):
    db_file = tmp_path / "test_pdf.db"
    upload_dir = tmp_path / "uploads"
    engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False},
        future=True,
    )

    @event.listens_for(engine, "connect")
    def _set_pragma(dbapi_conn, _rec):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)
    Base.metadata.create_all(bind=engine)

    test_settings = Settings(
        GEMINI_API_KEY="test-key",
        GEMINI_MODEL="gemini-3.5-flash-lite",
        MAX_PDF_BYTES=4 * 1024 * 1024,
        UPLOAD_DIR=str(upload_dir),
        ENABLE_PDF_OCR=False,
    )

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    mock_client = MagicMock()
    mock_client.interactions.create.return_value = SimpleNamespace(
        output_text="Grounded PDF summary/answer.\n\n<<<FOLLOW_UPS>>>\n[\"Q1?\", \"Q2?\", \"Q3?\"]\n<<<END_FOLLOW_UPS>>>"
    )
    service = GeminiService(settings=test_settings, client=mock_client)

    from app.config import get_settings
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_settings] = lambda: test_settings
    app.dependency_overrides[get_ai_service] = lambda: service

    yield TestClient(app), mock_client, upload_dir, test_settings

    app.dependency_overrides.clear()
    engine.dispose()


def test_upload_small_pdf_and_all_summaries_and_verification_report(pdf_env):
    client, mock_client, upload_dir, _settings = pdf_env
    pdf_bytes = build_pdf_with_pymupdf(
        [
            "Chapter 1: Computer Networks\nThe OSI model has seven layers starting from Physical to Application. "
            "TCP provides reliable byte-stream delivery across IP networks."
        ]
    )

    up = client.post(
        "/api/documents/upload",
        files={"file": ("../../evil/Computer Networks.pdf", pdf_bytes, "application/pdf")},
    )
    assert up.status_code == 201
    doc = up.json()["document"]
    conv_id = up.json()["conversation"]["id"]
    assert doc["original_filename"] == "Computer Networks.pdf"
    assert doc["page_count"] == 1
    assert doc["status"] == "processed"
    assert doc["extraction_report"]["total_pages"] == 1
    assert doc["extraction_report"]["pages_extracted"] == 1
    assert doc["extraction_report"]["pages_requiring_ocr"] == []
    assert doc["extraction_report"]["pages_failed"] == []
    assert doc["extraction_report"]["total_extracted_chars"] > 80
    assert len(list(upload_dir.glob("*.pdf"))) == 1

    for stype, lang, marker in [
        ("complete_report", "English", "COMPLETE DOCUMENT STUDY REPORT"),
        ("simple", "English", "SIMPLE SUMMARY"),
        ("detailed", "English", "DETAILED SUMMARY"),
        ("key_points", "English", "KEY POINTS"),
        ("chapter_wise", "English", "CHAPTER-WISE"),
        ("important_questions", "English", "IMPORTANT QUESTIONS"),
        ("important_terms", "English", "IMPORTANT TERMS"),
        ("simple", "Kannada", "Kannada"),
    ]:
        res = client.post(
            f"/api/documents/{doc['id']}/summarize",
            json={"summary_type": stype, "language": lang, "conversation_id": conv_id},
        )
        assert res.status_code == 200
        data = res.json()
        assert data["cached"] is False
        assert data["summary_stats"]["chunks_summarized"] == data["summary_stats"]["total_chunks"]
        assert data["summary_stats"]["pages_covered"] == [1]
        sys_instr = mock_client.interactions.create.call_args.kwargs["system_instruction"]
        assert marker in sys_instr

    cached_res = client.post(
        f"/api/documents/{doc['id']}/summarize",
        json={"summary_type": "complete_report", "language": "English", "conversation_id": conv_id},
    )
    assert cached_res.status_code == 200
    assert cached_res.json()["cached"] is True


def test_36_page_pdf_complete_extraction_hierarchical_summary_and_random_page_qa(pdf_env):
    client, mock_client, upload_dir, _settings = pdf_env

    # Build a 36-page multi-chapter PDF (> 30 pages and > SINGLE_PASS_MAX_CHARS)
    pages: list[str] = []
    for p in range(1, 37):
        if p == 1:
            pages.append(
                "Chapter 1: Foundations of Distributed Systems\n"
                "Page 1 introduces Lamport logical clocks and state machine replication. "
                + ("Distributed nodes coordinate via asynchronous message passing. " * 14)
            )
        elif p == 18:
            pages.append(
                "Chapter 3: Consensus Protocols\n"
                "Page 18 uniquely defines Paxos Quorum Intersection: any two majorities share at least one acceptor. "
                + ("Safety holds even under arbitrary network partitions and message delays. " * 14)
            )
        elif p == 27:
            pages.append(
                "Chapter 4: Distributed Storage\n"
                "Page 27 explains Bigtable SSTables, memtables, and LSM-tree compaction strategies. "
                + ("Write-ahead logging guarantees durability across server crashes. " * 14)
            )
        elif p == 36:
            pages.append(
                "Chapter 6: Final Conclusions\n"
                "Page 36 concludes that CAP theorem forces a strict trade-off between consistency and availability during partitions. "
                + ("Modern cloud databases combine Raft consensus with multi-version concurrency control. " * 14)
            )
        else:
            pages.append(
                f"Section {p}: Systems Engineering Topic {p}\n"
                f"Content on page {p} discusses replication factor, leader leases, and heartbeat intervals. "
                + ("Fault tolerance requires careful quorum sizing and failure detection timeouts. " * 14)
            )

    bookmarks = [
        ("Chapter 1: Foundations", 1),
        ("Chapter 2: Networking", 9),
        ("Chapter 3: Consensus Protocols", 18),
        ("Chapter 4: Distributed Storage", 27),
        ("Chapter 6: Final Conclusions", 36),
    ]
    large_pdf = build_pdf_with_pymupdf(pages, bookmarks=bookmarks)

    # Verify direct extraction matches original content on first, middle, and last pages
    direct = extract_pdf_content(large_pdf)
    assert direct.page_count == 36
    assert direct.extraction_report.pages_extracted == 36
    assert "Lamport logical clocks" in direct.pages[0].text
    assert "Paxos Quorum Intersection" in direct.pages[17].text
    assert "CAP theorem forces a strict trade-off" in direct.pages[35].text

    up = client.post(
        "/api/documents/upload",
        files={"file": ("distributed_36p.pdf", large_pdf, "application/pdf")},
    )
    assert up.status_code == 201
    doc = up.json()["document"]
    conv_id = up.json()["conversation"]["id"]
    assert doc["page_count"] == 36
    assert doc["status"] == "processed"
    assert doc["extraction_report"]["total_pages"] == 36
    assert doc["extraction_report"]["pages_extracted"] == 36
    assert doc["chunk_count"] >= 15

    # Hierarchical summarization must process ALL chunks and ALL 36 pages
    sum_res = client.post(
        f"/api/documents/{doc['id']}/summarize",
        json={"summary_type": "complete_report", "language": "English", "conversation_id": conv_id},
    )
    assert sum_res.status_code == 200
    stats = sum_res.json()["summary_stats"]
    assert stats["hierarchical_used"] is True
    assert stats["batches_processed"] >= 2
    assert stats["chunks_summarized"] == stats["total_chunks"]
    assert stats["pages_covered"] == list(range(1, 37))
    assert stats["page_range_text"] == "1-36"

    # Verify map calls included pages from beginning, middle, and end
    all_inputs = [call.kwargs["input"] for call in mock_client.interactions.create.call_args_list]
    combined_prompts = "\n".join(str(x) for x in all_inputs)
    assert "Lamport logical clocks" in combined_prompts
    assert "Paxos Quorum Intersection" in combined_prompts
    assert "Bigtable SSTables" in combined_prompts
    assert "CAP theorem forces a strict trade-off" in combined_prompts

    # Random / first / middle / last page Q&A
    for question, expected_phrase, target_page in [
        ("What is discussed on page 1?", "Lamport logical clocks", 1),
        ("Explain Paxos Quorum Intersection from this PDF.", "Paxos Quorum Intersection", 18),
        ("Summarize Chapter 4.", "Bigtable SSTables", 27),
        ("What is the final conclusion on page 36?", "CAP theorem", 36),
    ]:
        ask_res = client.post(
            f"/api/documents/{doc['id']}/ask",
            json={"question": question, "mode": "simple", "language": "English", "conversation_id": conv_id},
        )
        assert ask_res.status_code == 200
        qa_prompt = mock_client.interactions.create.call_args.kwargs["input"]
        assert expected_phrase in qa_prompt
        assert any(s["page_start"] <= target_page <= s["page_end"] for s in ask_res.json()["sources"])

    # Persistence and deletion
    assert len(client.get(f"/api/conversations/{conv_id}/messages").json()["messages"]) == 8
    assert client.delete(f"/api/conversations/{conv_id}").status_code == 200
    assert len(list(upload_dir.glob("*.pdf"))) == 0


def test_partial_scanned_pdf_reporting_and_ocr_callback(pdf_env):
    client, _mock_client, _upload_dir, test_settings = pdf_env

    # 4-page PDF: pages 1, 2, 4 have text; page 3 is an image-only scanned page
    mixed_pdf = build_pdf_with_pymupdf(
        [
            "Page 1: Introduction to Operating Systems and process scheduling.",
            "Page 2: Virtual memory, paging tables, and TLB lookups.",
            "",
            "Page 4: File systems, inodes, and journaling guarantees.",
        ],
        image_only_pages={3: "Page 3 Scanned: Deadlock prevention requires breaking circular wait."},
    )

    # With OCR disabled -> accurately flags page 3 as requiring OCR without hiding it
    up = client.post(
        "/api/documents/upload",
        files={"file": ("os_mixed.pdf", mixed_pdf, "application/pdf")},
    )
    assert up.status_code == 201
    doc = up.json()["document"]
    assert doc["status"] == "partial"
    report = doc["extraction_report"]
    assert report["total_pages"] == 4
    assert report["pages_extracted"] == 3
    assert report["pages_requiring_ocr"] == [3]
    assert "3" in report["warnings"][0]

    # With AI Vision OCR callback enabled -> OCRs page 3 and reaches 4/4 extracted pages
    ocr_settings = Settings(
        GEMINI_API_KEY="test-key",
        GEMINI_MODEL="gemini-3.5-flash-lite",
        ENABLE_PDF_OCR=True,
        ENABLE_AI_OCR=True,
    )
    ocr_result = extract_pdf_content(
        mixed_pdf,
        settings=ocr_settings,
        ai_ocr_callback=lambda _png, pno: f"OCR Page {pno}: Deadlock prevention breaks circular wait.",
    )
    assert ocr_result.status == "processed"
    assert ocr_result.extraction_report.pages_extracted == 3
    assert ocr_result.extraction_report.pages_ocr_processed == 1
    assert ocr_result.extraction_report.pages_requiring_ocr == []
    assert ocr_result.extraction_report.ocr_engine == "gemini_vision"
    assert "Deadlock prevention" in ocr_result.pages[2].text


def test_invalid_files_and_fully_scanned_pdf(pdf_env):
    client, _mock_client, upload_dir, _settings = pdf_env

    assert client.post("/api/documents/upload", files={"file": ("notes.txt", b"hello", "text/plain")}).status_code == 400
    assert client.post("/api/documents/upload", files={"file": ("fake.pdf", b"not a pdf", "application/pdf")}).status_code == 400
    assert client.post("/api/documents/upload", files={"file": ("empty.pdf", b"", "application/pdf")}).status_code == 400
    assert client.post(
        "/api/documents/upload",
        files={"file": ("corrupt.pdf", b"%PDF-1.4\ngarbage", "application/pdf")},
    ).status_code == 400

    # Fully scanned image-only PDF with OCR disabled
    scanned_pdf = build_pdf_with_pymupdf(
        ["", ""],
        image_only_pages={1: "Scanned 1", 2: "Scanned 2"},
    )
    up = client.post(
        "/api/documents/upload",
        files={"file": ("scanned.pdf", scanned_pdf, "application/pdf")},
    )
    assert up.status_code == 201
    scanned_doc = up.json()["document"]
    assert scanned_doc["is_scanned"] is True
    assert scanned_doc["status"] == "scanned_ocr_required"
    assert scanned_doc["extraction_report"]["pages_requiring_ocr"] == [1, 2]

    s_res = client.post(
        f"/api/documents/{scanned_doc['id']}/summarize",
        json={"summary_type": "simple", "language": "English"},
    )
    assert s_res.status_code == 422
    assert s_res.json()["detail"]["code"] == "scanned_ocr_required"

    assert client.delete(f"/api/documents/{scanned_doc['id']}").status_code == 200
    assert len(list(upload_dir.glob("*.pdf"))) == 0
