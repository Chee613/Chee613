"""Run after scripts/render_profile.py: verify all generated resumes, links, and README sync."""
from pathlib import Path
import re
import sys

from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.render_code_resume import PDF_PATH as CODE_RESUME_PDF, PYTHON_SOURCE
from scripts.render_profile import (
    EXCLUDED_PROJECT_IDS_SWE,
    PREVIEWS_DIR,
    README_FILE,
    RESUME_MD,
    RESUME_PDF,
    RESUME_SWE_MD,
    RESUME_SWE_PDF,
    load_data,
)


def _extract_uris(reader: PdfReader) -> set[str]:
    return {
        str(annot.get_object()["/A"]["/URI"])
        for page in reader.pages
        for annot in page.get("/Annots", [])
        if annot.get_object().get("/A", {}).get("/S") == "/URI"
    }


def verify_formal_pdf(pdf_path: Path, data: dict, expected_projects: list[dict], excluded_titles: list[str] | None = None):
    reader = PdfReader(pdf_path)
    assert len(reader.pages) == 2, f"{pdf_path.name}: expected 2 pages, got {len(reader.pages)}"

    text = re.sub(r"\s+", " ", " ".join(p.extract_text() or "" for p in reader.pages))

    phone = data["profile"].get("phone")
    uris = _extract_uris(reader)
    if phone:
        tel_uri = "tel:" + re.sub(r"[^\d+]", "", phone)
        assert phone in text, f"{pdf_path.name}: missing phone '{phone}'"
        assert tel_uri in uris, f"{pdf_path.name}: missing URI '{tel_uri}', got {uris}"

    for comp in data["competitions"]:
        assert comp["achievement"] in text, f"{pdf_path.name}: missing competition '{comp['achievement']}'"
        assert comp["result"] in text, f"{pdf_path.name}: missing result '{comp['result']}'"

    for lead in data.get("leadership", []):
        assert lead["role"] in text, f"{pdf_path.name}: missing leadership role '{lead['role']}'"

    for proj in expected_projects:
        assert proj["title"] in text, f"{pdf_path.name}: missing project '{proj['title']}'"

    for excluded in excluded_titles or []:
        assert excluded not in text, f"{pdf_path.name}: unexpected excluded project '{excluded}'"


def verify_code_resume(data: dict):
    reader = PdfReader(CODE_RESUME_PDF)
    assert len(reader.pages) == 1, f"{CODE_RESUME_PDF.name}: expected 1 page, got {len(reader.pages)}"

    source_text = PYTHON_SOURCE.read_text(encoding="utf-8")
    compile(source_text, str(PYTHON_SOURCE), "exec")

    uris = _extract_uris(reader)
    phone = data["profile"].get("phone")
    if phone:
        tel_uri = "tel:" + re.sub(r"[^\d+]", "", phone)
        assert tel_uri in uris, f"{CODE_RESUME_PDF.name}: missing URI '{tel_uri}'"
    assert f"mailto:{data['profile']['email']}" in uris

    for comp in data["competitions"]:
        short_name = "UMSprouts 6.0" if comp["achievement"].startswith("UMSprouts 6.0") else comp["achievement"]
        assert short_name in source_text, f"{PYTHON_SOURCE.name}: missing competition '{short_name}'"


def verify_readme(data: dict):
    readme = README_FILE.read_text(encoding="utf-8")
    phone = data["profile"].get("phone")
    if phone:
        assert phone not in readme, "Phone number should not be exposed in README.md"
    for comp in data["competitions"]:
        assert comp["achievement"] in readme, f"README.md missing competition '{comp['achievement']}'"


def main():
    data = load_data()
    all_projects = data["projects"]
    swe_projects = [p for p in all_projects if p.get("id") not in EXCLUDED_PROJECT_IDS_SWE]
    excluded_titles = [p["title"] for p in all_projects if p.get("id") in EXCLUDED_PROJECT_IDS_SWE]

    for md_path in (RESUME_MD, RESUME_SWE_MD):
        assert md_path.exists() and md_path.stat().st_size > 0, f"Missing markdown output: {md_path}"

    verify_formal_pdf(RESUME_PDF, data, all_projects)
    verify_formal_pdf(RESUME_SWE_PDF, data, swe_projects, excluded_titles)
    verify_code_resume(data)
    verify_readme(data)

    expected_previews = [
        PREVIEWS_DIR / "Tan_Chee_Keat_Resume_Page_1.png",
        PREVIEWS_DIR / "Tan_Chee_Keat_Resume_Page_2.png",
        PREVIEWS_DIR / "Tan_Chee_Keat_Resume_SWE_Page_1.png",
        PREVIEWS_DIR / "Tan_Chee_Keat_Resume_SWE_Page_2.png",
        PREVIEWS_DIR / "Tan_Chee_Keat_Code_Resume.png",
    ]
    missing_previews = [p.name for p in expected_previews if not p.exists()]
    assert not missing_previews, f"Missing preview PNGs: {missing_previews}"

    print(
        f"PASS: verified 3 PDFs (Full=2p, SWE=2p, Code=1p), "
        f"{len(data['competitions'])} competitions, tel link, README sync, and {len(expected_previews)} previews."
    )


if __name__ == "__main__":
    main()
