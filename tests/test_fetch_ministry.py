"""Ministry download script: year detection and link reading (no network needed)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import fetch_ministry_port_statistics as F  # noqa: E402


def test_years_are_read_from_titles_and_file_names():
    assert F.norm_year("Basic Port Statistics of India 2023-24") == "2023-24"
    assert F.norm_year("Basic Port Statistics 2021-2022") == "2021-22"
    assert F.norm_year("BPS 2021 22 02082023") == "2021-22"
    assert F.norm_year("Annual Report 2023") is None


def test_listing_page_links():
    page = ('<a href="/en/content/basic-port-statistics-india-2023-24">Basic Port Statistics of India 2023-24</a>'
            '<a href="/node/1795">Basic Port Statistics 2021-2022</a><a href="/x">Statistics of Ship-Building 2023-24</a>')
    got = F.parse_listing(page)
    assert got == {"2023-24": F.SITE + "/en/content/basic-port-statistics-india-2023-24", "2021-22": F.SITE + "/node/1795"}


def test_pdf_link_on_an_edition_page():
    assert F.parse_pdf_link('<a href="/sites/default/files/BPS%202021%2022.pdf">pdf</a>') == F.SITE + "/sites/default/files/BPS%202021%2022.pdf"
    assert F.parse_pdf_link("<p>no file</p>") is None


def test_only_public_ministry_links_are_known():
    assert all(u.startswith(F.SITE + "/sites/default/files/") for u in list(F.KNOWN.values()) + list(F.EXTRAS.values()))
