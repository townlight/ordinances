from __future__ import annotations

from townlight_code import semantic_search
from types import SimpleNamespace

import pytest

from townlight_code.shared_ingestion import (
    SharedIngestionError,
    _dedupe_overlapping_chunk_text,
    _extract_pdf_block_text,
    _extract_sections,
    _normalize_text,
    _validate_pdf_path,
    _async_db_url,
)


def test_longmont_section_extractor_structures_sections_from_pdf_text() -> None:
    text = """
    CHAPTER4.12. PURCHASING*
    Sec. 4.12.010. Purpose.
    This chapter establishes rules for purchasing goods and services for the city.
    Sec. 4.12.020. Application.
    The purchasing rules apply to departments and officers unless another law controls.
    CHAPTER13.40. ANIMALS
    Sec. 13.40.040. Large livestock.
    Large livestock may be kept only under the limits stated in this chapter.
    """

    sections = _extract_sections(text)

    assert [item["number"] for item in sections] == ["4.12.010", "4.12.020", "13.40.040"]
    assert sections[0]["heading"] == "Purpose"
    assert sections[0]["chapter_name"] == "Purchasing"
    assert "purchasing goods and services" in sections[0]["body"]


def test_db_url_conversion_prefers_asyncpg_for_shared_ingestion() -> None:
    assert (
        _async_db_url("postgresql+psycopg2://user:pass@host/db")
        == "postgresql+asyncpg://user:pass@host/db"
    )
    assert (
        _async_db_url("postgresql://user:pass@host/db")
        == "postgresql+asyncpg://user:pass@host/db"
    )


def test_semantic_search_delegates_embeddings_to_townlight_core(monkeypatch) -> None:
    calls: list[dict[str, object]] = []

    async def fake_embed_batch(texts, *, model, base_url, batch_size=8):
        calls.append(
            {
                "texts": texts,
                "model": model,
                "base_url": base_url,
                "batch_size": batch_size,
            }
        )
        return [[1.0] + [0.0] * 767 for _ in texts]

    monkeypatch.setenv("TOWNLIGHT_CODE_EMBEDDING_MODE", "ollama")
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://ollama:11434")
    monkeypatch.setattr(semantic_search, "embed_batch", fake_embed_batch)

    embeddings = semantic_search.embed_texts(["public procurement"])

    assert len(embeddings) == 1
    assert len(embeddings[0]) == 768
    assert calls == [
        {
            "texts": ["public procurement"],
            "model": "nomic-embed-text",
            "base_url": "http://ollama:11434",
            "batch_size": 8,
        }
    ]


def test_shared_pdf_path_must_stay_inside_allowlisted_corpus(tmp_path, monkeypatch) -> None:
    allowed = tmp_path / "allowed"
    outside = tmp_path / "outside"
    allowed.mkdir()
    outside.mkdir()
    good_pdf = allowed / "code.pdf"
    bad_pdf = outside / "code.pdf"
    good_pdf.write_text("allowed", encoding="utf-8")
    bad_pdf.write_text("outside", encoding="utf-8")
    monkeypatch.setenv("TOWNLIGHT_CODE_SHARED_INGEST_ALLOWED_DIR", str(allowed))

    assert _validate_pdf_path(good_pdf) == good_pdf.resolve()
    with pytest.raises(SharedIngestionError) as exc:
        _validate_pdf_path(bad_pdf)

    assert exc.value.status_code == 403
    assert "outside the allowed TownlightCode corpus" in exc.value.message


def test_chunk_text_reconstruction_removes_overlap_duplication() -> None:
    chunks = [
        SimpleNamespace(page_number=1, chunk_index=0, content_text="Sec. 1.01.010. Purpose. Alpha beta gamma."),
        SimpleNamespace(page_number=1, chunk_index=1, content_text="Alpha beta gamma. Sec. 1.01.020. Scope. Delta."),
    ]

    merged = _dedupe_overlapping_chunk_text(chunks)

    assert merged.count("Alpha beta gamma.") == 1
    assert "Sec. 1.01.020. Scope." in merged


def test_section_extractor_prefers_full_body_over_table_of_contents_duplicate() -> None:
    text = """
    Sec. 4.12.040. Public access to procurement documents.
    Sec. 4.12.050. Confidential information.

    CHAPTER 4.12. PURCHASING
    Sec. 4.12.040. Public access to procurement
    documents.
    Procurement documents are public records to the extent provided in C.R.S. title 24,
    article 72, as amended, and are available to the public as provided in such statute.
    Sec. 4.12.050. Confidential information.
    Confidential bid information is handled according to applicable law.
    """

    sections = _extract_sections(text)
    by_number = {section["number"]: section for section in sections}

    assert "Procurement documents are public records" in by_number["4.12.040"]["body"]
    assert "Confidential bid information" in by_number["4.12.050"]["body"]


def test_section_extractor_handles_multi_part_longmont_section_numbers() -> None:
    sections = _extract_sections(
        """
        Sec. 4.99.5.010. Program fund.
        The city creates a program fund for the named purpose.
        Sec. 4.99.5.020. Uses.
        The fund may be used only for program costs.
        """
    )

    assert [section["number"] for section in sections] == ["4.99.5.010", "4.99.5.020"]


def test_normalize_text_strips_running_headers_and_repairs_source_artifacts() -> None:
    text = _normalize_text(
        """
        Sec. 4.12.040. Public access to procurement
        documents.
        Procurement documents are public records.
        Â§ 4.12.050
        REVENUE AND FINANCE
        electronic
        transmis-
        sions
        [The next page is CD6:11]
        """
    )

    assert "REVENUE AND FINANCE" not in text
    assert "[The next page" not in text
    assert "transmis-" not in text
    assert "transmissions" in text


def _draw_lines(canvas, x: float, lines: list[str], y_start: float = 690, leading: float = 13) -> None:
    y = y_start
    for line in lines:
        canvas.drawString(x, y, line)
        y -= leading


def _build_column_pdf(path) -> None:
    from reportlab.lib.pagesizes import letter
    from reportlab.pdfgen import canvas

    pdf = canvas.Canvas(str(path), pagesize=letter)
    left_sections = [
        (
            60,
            [
                "Sec. 2.04.010. Wards designated.",
                "The city is divided into three wards.",
                "Each ward elects one council member.",
                "(Code 2009, 2.04.010)",
            ],
        ),
        (
            60,
            [
                "Sec. 2.04.030. Annexation.",
                "Annexation follows the state statute.",
                "The council approves each petition.",
                "(Code 2009, 2.04.030)",
            ],
        ),
    ]
    right_sections = [
        (
            292,
            [
                "Sec. 2.04.020. Ward boundaries.",
                "Ward lines follow election precincts.",
                "The council reviews them each decade.",
                "(Code 2009, 2.04.020)",
            ],
        ),
        (
            292,
            [
                "Sec. 2.04.040. Election map.",
                "The election map is part of this chapter.",
                "The clerk keeps the current map.",
                "(Code 2009, 2.04.040)",
            ],
        ),
    ]
    for page_index in range(2):
        _draw_lines(pdf, *left_sections[page_index])
        _draw_lines(pdf, *right_sections[page_index])
        pdf.showPage()
    _draw_lines(
        pdf,
        60,
        [
            "Sec. 2.04.050. Single column rule.",
            "This paragraph is written across the full width of the page so that it",
            "crosses the centre of the sheet and must not be cut into two columns.",
            "A single column page keeps its reading order from top to bottom.",
            "(Code 2009, 2.04.050)",
        ],
    )
    pdf.showPage()
    pdf.save()


def test_pdf_reader_keeps_sections_from_off_centre_two_column_and_single_column_pages(
    tmp_path,
) -> None:
    pdf_path = tmp_path / "ordinance.pdf"
    _build_column_pdf(pdf_path)

    full_text = _extract_pdf_block_text(pdf_path)
    sections = _extract_sections(full_text)
    by_number = {section["number"]: section for section in sections}

    assert sections, "the PDF reader returned no sections at all"
    assert len(sections) > 0
    assert [section["number"] for section in sections] == [
        "2.04.010",
        "2.04.020",
        "2.04.030",
        "2.04.040",
        "2.04.050",
    ]
    assert "three wards" in by_number["2.04.010"]["body"]
    assert "election precincts" in by_number["2.04.020"]["body"]
    assert "state statute" in by_number["2.04.030"]["body"]
    assert "current map" in by_number["2.04.040"]["body"]
    assert "reading order from top to bottom" in by_number["2.04.050"]["body"]


def test_pdf_reader_reports_a_truncated_pdf_clearly(tmp_path) -> None:
    pdf_path = tmp_path / "cut-off.pdf"
    _build_column_pdf(pdf_path)
    data = pdf_path.read_bytes()
    pdf_path.write_bytes(data[: len(data) // 2])

    with pytest.raises(SharedIngestionError) as exc:
        _extract_pdf_block_text(pdf_path)

    assert "truncated or corrupt" in exc.value.message
    assert exc.value.status_code == 422
