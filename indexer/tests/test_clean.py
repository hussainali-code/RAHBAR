from pipeline.clean import clean
from pipeline.models import Document, Page


def test_clean_removes_repeated_page_edge_headers_and_footers() -> None:
    doc = Document(
        source="policy.pdf",
        doc_version="2026",
        superseded=False,
        pages=[
            Page("policy.pdf", 1, "University Policy\n1. Academic rules\nBody one\nFAST University"),
            Page("policy.pdf", 2, "University Policy\n5.4 Academic warning\nBody two\nFAST University"),
            Page("policy.pdf", 3, "University Policy\n1.21 Exact clause\nBody three\nFAST University"),
        ],
    )

    cleaned = clean(doc)

    assert len(cleaned.pages) == 3
    assert all("University Policy" not in page.text for page in cleaned.pages)
    assert all("FAST University" not in page.text for page in cleaned.pages)
    assert "5.4 Academic warning" in cleaned.pages[1].text
    assert "1.21 Exact clause" in cleaned.pages[2].text
