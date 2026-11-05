from __future__ import annotations

from pipeline.extract import extract


def test_html_table_rows_keep_cell_relationships(tmp_path) -> None:
    path = tmp_path / "fees.html"
    path.write_text(
        "<html><body><table>"
        "<tr><th>Program</th><th>Fee</th></tr>"
        "<tr><td>BBA / BS</td><td>Rs. 12,000</td></tr>"
        "</table></body></html>",
        encoding="utf-8",
    )

    document = extract(str(path), "2026-27", False)

    assert "Program | Fee" in document.pages[0].text
    assert "BBA / BS | Rs. 12,000" in document.pages[0].text
