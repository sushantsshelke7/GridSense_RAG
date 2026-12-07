from pathlib import Path

from app.ingestion.parse import parse_all

CHUNKS = parse_all(Path("data/documents"))


def test_chunk_count():
    assert len(CHUNKS) == 73


def test_chunk_ids_are_unique():
    ids = [c["chunk_id"] for c in CHUNKS]
    assert len(ids) == len(set(ids))


def test_superseded_document_is_marked():
    old = [c for c in CHUNKS if c["doc_id"] == "SOP-02" and c["version"] == "1.0"]
    assert len(old) == 6
    assert all(c["status"] == "superseded" for c in old)


def test_no_header_or_footer_text_leaks_into_chunks():
    for c in CHUNKS:
        assert "Fictional training document" not in c["text"]
        assert "GridSense Distribution Co." not in c["text"]


def test_table_rows_become_separate_chunks():
    rows = [c for c in CHUNKS if c["doc_id"] == "GUIDE-01" and ".T" in c["clause"]]
    assert len(rows) == 4