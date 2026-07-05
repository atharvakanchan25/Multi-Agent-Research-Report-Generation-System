"""
Unit tests for PDF/DOCX export.
WeasyPrint and python-docx are tested with real output (no mocking)
since they are pure-Python and have no external dependencies.
"""
import io
from datetime import datetime

import pytest

from app.tools.export import (
    ExportPayload,
    _build_html,
    _build_references_html,
    _markdown_to_html,
    export_docx,
    export_pdf,
)

SAMPLE_CITATIONS = [
    {"id": "abc1", "url": "https://example.com/1", "title": "Source One",
     "snippet": "Snippet one.", "source_type": "web", "credibility_score": 0.9},
    {"id": "abc2", "url": "https://kb.internal/2", "title": "KB Article",
     "snippet": "Snippet two.", "source_type": "vector_store", "credibility_score": 0.8},
]

SAMPLE_REPORT = """# Research Report: Quantum Computing

## Executive Summary
Quantum computing poses significant risks to current RSA encryption [1].

## Background
Quantum computers use qubits instead of classical bits [2].

## Findings
- Shor's algorithm can factor large integers in polynomial time
- Current 2048-bit RSA keys could be broken by a sufficiently large quantum computer

## Conclusion
Post-quantum cryptography standards must be adopted proactively.
"""


@pytest.fixture
def payload():
    return ExportPayload(
        run_id="test-run-001",
        topic="Impact of quantum computing on encryption standards",
        report_text=SAMPLE_REPORT,
        citations=SAMPLE_CITATIONS,
        contradictions=["Source A says X, Source B says Y"],
        low_confidence_claims=["Timeline estimates vary widely"],
        overall_confidence=0.82,
        created_at=datetime(2025, 1, 15, 10, 30),
        total_prompt_tokens=5000,
        total_completion_tokens=2000,
        total_cost_usd=0.0,
        model="ollama/llama3.2:3b",
    )


# ── Markdown → HTML ───────────────────────────────────────────────────────────

def test_markdown_headings():
    html = _markdown_to_html("# H1\n## H2\n### H3")
    assert "<h1>" in html
    assert "<h2>" in html
    assert "<h3>" in html


def test_markdown_list():
    html = _markdown_to_html("- item one\n- item two")
    assert "<ul>" in html
    assert "<li>item one</li>" in html


def test_markdown_citation_ref():
    html = _markdown_to_html("See [1] and [2] for details.")
    assert 'href="#ref-1"' in html
    assert 'href="#ref-2"' in html


def test_markdown_bold():
    html = _markdown_to_html("This is **important** text.")
    assert "<strong>important</strong>" in html


# ── HTML builder ──────────────────────────────────────────────────────────────

def test_build_html_contains_topic(payload):
    html = _build_html(payload)
    assert "quantum computing" in html.lower()


def test_build_html_contains_references(payload):
    html = _build_html(payload)
    assert "Source One" in html
    assert "KB Article" in html


def test_build_html_contains_contradiction_callout(payload):
    html = _build_html(payload)
    assert "Contradictions" in html
    assert "Source A says X" in html


def test_build_html_confidence_badge_high(payload):
    html = _build_html(payload)
    assert "confidence-high" in html


def test_build_html_confidence_badge_low():
    from dataclasses import replace
    p = ExportPayload(
        run_id="x", topic="t", report_text="", citations=[],
        contradictions=[], low_confidence_claims=[],
        overall_confidence=0.2, created_at=datetime.utcnow(),
    )
    html = _build_html(p)
    assert "confidence-low" in html


def test_references_html_numbered(payload):
    html = _build_references_html(payload.citations)
    assert "[1]" in html
    assert "[2]" in html
    assert "badge-web" in html
    assert "badge-vector_store" in html


# ── PDF export ────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_export_pdf_returns_bytes(payload):
    try:
        pdf_bytes = await export_pdf(payload)
        assert isinstance(pdf_bytes, bytes)
        assert len(pdf_bytes) > 1000
        # PDF magic bytes
        assert pdf_bytes[:4] == b"%PDF"
    except ImportError:
        pytest.skip("WeasyPrint not installed")


# ── DOCX export ───────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_export_docx_returns_bytes(payload):
    try:
        docx_bytes = await export_docx(payload)
        assert isinstance(docx_bytes, bytes)
        assert len(docx_bytes) > 1000
        # DOCX is a ZIP — check magic bytes
        assert docx_bytes[:2] == b"PK"
    except ImportError:
        pytest.skip("python-docx not installed")


@pytest.mark.asyncio
async def test_export_docx_contains_topic(payload):
    try:
        from docx import Document
        docx_bytes = await export_docx(payload)
        doc = Document(io.BytesIO(docx_bytes))
        full_text = "\n".join(p.text for p in doc.paragraphs)
        assert "quantum" in full_text.lower()
    except ImportError:
        pytest.skip("python-docx not installed")


@pytest.mark.asyncio
async def test_export_docx_has_references_section(payload):
    try:
        from docx import Document
        docx_bytes = await export_docx(payload)
        doc = Document(io.BytesIO(docx_bytes))
        headings = [p.text for p in doc.paragraphs if p.style.name.startswith("Heading")]
        assert any("References" in h for h in headings)
    except ImportError:
        pytest.skip("python-docx not installed")


# ── Export API route ──────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_export_route_rejects_invalid_format():
    from httpx import ASGITransport, AsyncClient
    from unittest.mock import patch, AsyncMock
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
    from app.api.main import create_app
    from app.db.models import Base
    from app.db.session import get_db

    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    factory = async_sessionmaker(engine, expire_on_commit=False)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async def override():
        async with factory() as s:
            yield s

    app = create_app()
    app.dependency_overrides[get_db] = override

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
        headers={"X-API-Key": "dev-secret"},
    ) as client:
        resp = await client.get("/runs/fake-id/export/xlsx")
    assert resp.status_code == 400
    assert "Unsupported format" in resp.json()["detail"]
