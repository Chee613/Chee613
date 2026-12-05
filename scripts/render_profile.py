#!/usr/bin/env python3
"""
scripts/render_profile.py — Canonical generator for Tan Chee Keat's profile.
Reads content/profile.json and renders:
  1. output/resume/Tan_Chee_Keat_Resume.{md,pdf} (Full 2-page ATS resume)
  2. output/resume/Tan_Chee_Keat_Resume_SWE.{md,pdf} (Software/AI 2-page ATS resume)
  3. output/resume/Tan_Chee_Keat_Code_Resume.pdf & tan_chee_keat.py (Creative code resume)
  4. output/resume/previews/*.png (Rendered page previews)
  5. Updates delimited sections in README.md (COMPETITIONS)
"""

import json
from pathlib import Path
import re
import sys
from urllib.parse import quote
from xml.sax.saxutils import escape, quoteattr

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import HRFlowable, PageBreak, Paragraph, SimpleDocTemplate, Table, TableStyle

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.render_code_resume import PDF_PATH as CODE_RESUME_PDF, build_code_resume

DATA_FILE = ROOT / "content" / "profile.json"
RESUME_DIR = ROOT / "output" / "resume"
PREVIEWS_DIR = RESUME_DIR / "previews"
RESUME_MD = RESUME_DIR / "Tan_Chee_Keat_Resume.md"
RESUME_PDF = RESUME_DIR / "Tan_Chee_Keat_Resume.pdf"
RESUME_SWE_MD = RESUME_DIR / "Tan_Chee_Keat_Resume_SWE.md"
RESUME_SWE_PDF = RESUME_DIR / "Tan_Chee_Keat_Resume_SWE.pdf"
README_FILE = ROOT / "README.md"

EXCLUDED_PROJECT_IDS_SWE = {"rewatt", "phonix"}


def load_data():
    if not DATA_FILE.exists():
        raise FileNotFoundError(f"Missing canonical data file: {DATA_FILE}")
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)
    assert "profile" in data, "Missing 'profile' section in profile.json"
    assert "education" in data, "Missing 'education' section in profile.json"
    assert "experience" in data, "Missing 'experience' section in profile.json"
    assert "leadership" in data, "Missing 'leadership' section in profile.json"
    assert "skills" in data, "Missing 'skills' section in profile.json"
    assert "competitions" in data, "Missing 'competitions' section in profile.json"
    assert "projects" in data, "Missing 'projects' section in profile.json"
    return data


def get_swe_profile_data(data: dict) -> dict:
    swe_data = dict(data)
    swe_data["projects"] = [
        p for p in data["projects"]
        if p.get("id") not in EXCLUDED_PROJECT_IDS_SWE
    ]
    return swe_data


def format_markup(text: str) -> str:
    text = escape(text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"\*(.+?)\*", r"<i>\1</i>", text)
    return text


def format_phone_link(phone: str) -> tuple[str, str]:
    """Return (display_phone, tel_uri) for a phone string."""
    tel_digits = re.sub(r"[^\d+]", "", phone)
    return phone, f"tel:{tel_digits}"


def render_resume_markdown(data: dict) -> str:
    p = data["profile"]
    contact_parts = [p["location"], p["email"]]
    if p.get("phone"):
        phone_display, phone_uri = format_phone_link(p["phone"])
        contact_parts.append(f"[{phone_display}]({phone_uri})")
    contact_parts.extend([
        f"[{p['linkedin'].replace('https://www.', '')}]({p['linkedin']})",
        f"[{p['github'].replace('https://', '')}]({p['github']})",
        f"[{p['portfolio'].replace('https://', '')}]({p['portfolio']})",
    ])
    lines = [
        f"# {p['name'].upper()}",
        f"### {p['role'].upper()}",
        "",
        "---",
        " | ".join(contact_parts),
        "---",
        "",
        "## OBJECTIVE",
        "---",
        p["objective"],
        "",
        "## EDUCATION",
        "---",
    ]
    for edu in data["education"][:2]:
        gpa_str = f" ({edu['gpa']})" if "gpa" in edu and edu["gpa"] else ""
        lines.append(f"**{edu['institution']}** | {edu['degree']} | {edu['period']}{gpa_str}")
        if "coursework" in edu and edu["coursework"]:
            lines.append(f"*Relevant Coursework:* {edu['coursework']}")
        lines.append("")

    lines.extend([
        "## INTERNSHIP",
        "---",
    ])
    for exp in data["experience"]:
        lines.append(f"**{exp['company']}** | {exp['role']} | {exp['location']} | {exp['period']}")
        for bullet in exp.get("bullets", []):
            lines.append(f"- {bullet}")
        lines.append("")

    lines.extend([
        "## LEADERSHIP EXPERIENCE",
        "---",
    ])
    for lead in data.get("leadership", []):
        org_str = f" | {lead['organization']}" if "organization" in lead else ""
        period_str = f" | {lead['period']}" if "period" in lead and lead['period'] else ""
        lines.append(f"**{lead['role']}**{org_str}{period_str}")
        for bullet in lead.get("bullets", []):
            lines.append(f"- {bullet}")
        lines.append("")

    s = data["skills"]
    lines.extend([
        "## SKILLS",
        "---",
        f"**Programming/Tools:** {', '.join(s['programming'])}",
        f"**AI & Machine Learning:** {', '.join(s['ai_ml'])}",
        f"**Frameworks & Platforms:** {', '.join(s['software_tools'])}",
        f"**Soft Skills & Languages:** {', '.join(s['soft_skills'])} | {', '.join(s['languages'])}",
        "",
        "<!-- pagebreak -->",
        "",
        "## AWARDS & COMPETITIONS",
        "---",
        "",
        "| Achievement | Year | Result |",
        "| :--- | :---: | :--- |",
    ])
    for comp in data["competitions"]:
        lines.append(f"| **{comp['achievement']}** | {comp['year']} | {comp['result']} |")
    lines.extend([
        "",
        "## KEY PROJECTS",
        "---",
    ])
    for proj in data["projects"]:
        tools_str = ", ".join(proj.get("tools", []))
        subtitle_str = f" ({proj['subtitle']})" if "subtitle" in proj and proj['subtitle'] else ""
        lines.append(f"**{proj['title']}**{subtitle_str} | {tools_str}")
        for bullet in proj.get("bullets", []):
            lines.append(f"- {bullet}")
        lines.append("")

    return "\n".join(lines).strip() + "\n"


def render_resume_pdf(data: dict, output_path: Path = RESUME_PDF):
    # Standard PDF Helvetica fonts ensure complete cross-platform execution on all OS / CI runners
    styles = {
        "name": ParagraphStyle(
            "ResumeName",
            fontName="Helvetica-Bold",
            fontSize=18,
            leading=21,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#0F172A"),
            spaceAfter=1,
        ),
        "target_role": ParagraphStyle(
            "ResumeTargetRole",
            fontName="Helvetica-Bold",
            fontSize=9.5,
            leading=12,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#334155"),
            spaceAfter=3,
        ),
        "contact": ParagraphStyle(
            "ResumeContact",
            fontName="Helvetica",
            fontSize=8.5,
            leading=11,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#1E293B"),
        ),
        "section_heading": ParagraphStyle(
            "ResumeSectionHeading",
            fontName="Helvetica-Bold",
            fontSize=10,
            leading=13,
            alignment=TA_LEFT,
            textColor=colors.HexColor("#0F172A"),
            spaceBefore=6,
            spaceAfter=1,
            keepWithNext=True,
        ),
        "item_title": ParagraphStyle(
            "ResumeItemTitle",
            fontName="Helvetica-Bold",
            fontSize=8.8,
            leading=11.5,
            textColor=colors.HexColor("#0F172A"),
            spaceBefore=3,
            spaceAfter=1,
            keepWithNext=True,
        ),
        "body": ParagraphStyle(
            "ResumeBody",
            fontName="Helvetica",
            fontSize=8.5,
            leading=11,
            textColor=colors.HexColor("#1E293B"),
            spaceAfter=1.5,
        ),
        "bullet": ParagraphStyle(
            "ResumeBullet",
            fontName="Helvetica",
            fontSize=8.4,
            leading=11,
            leftIndent=11,
            firstLineIndent=-7,
            textColor=colors.HexColor("#1E293B"),
            spaceAfter=1.5,
        ),
        "th": ParagraphStyle(
            "ResumeTH",
            fontName="Helvetica-Bold",
            fontSize=8.5,
            leading=11,
            textColor=colors.HexColor("#0F172A"),
        ),
        "td": ParagraphStyle(
            "ResumeTD",
            fontName="Helvetica",
            fontSize=8.2,
            leading=10.5,
            textColor=colors.HexColor("#1E293B"),
        ),
        "td_center": ParagraphStyle(
            "ResumeTDCenter",
            fontName="Helvetica",
            fontSize=8.2,
            leading=10.5,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#1E293B"),
        ),
        "td_bold": ParagraphStyle(
            "ResumeTDBold",
            fontName="Helvetica-Bold",
            fontSize=8.2,
            leading=10.5,
            textColor=colors.HexColor("#0F172A"),
        ),
    }

    rule = lambda: HRFlowable(
        width="100%",
        thickness=0.6,
        color=colors.HexColor("#0F172A"),
        spaceBefore=1,
        spaceAfter=3,
    )

    story = []
    p = data["profile"]

    # Header
    story.append(Paragraph(format_markup(p["name"].upper()), styles["name"]))
    story.append(Paragraph(format_markup(p["role"].upper()), styles["target_role"]))
    story.append(HRFlowable(width="100%", thickness=0.6, color=colors.HexColor("#0F172A"), spaceBefore=1, spaceAfter=2))

    contact_parts = [escape(p["location"]), escape(p["email"])]
    if p.get("phone"):
        phone_display, phone_uri = format_phone_link(p["phone"])
        contact_parts.append(
            f'<link href={quoteattr(phone_uri)}>{escape(phone_display)}</link>'
        )
    contact_parts.extend([
        escape(p["linkedin"].replace("https://www.", "")),
        escape(p["github"].replace("https://", "")),
        escape(p["portfolio"].replace("https://", "")),
    ])
    contact_text = " &nbsp;|&nbsp; ".join(contact_parts)
    story.append(Paragraph(contact_text, styles["contact"]))
    story.append(HRFlowable(width="100%", thickness=0.6, color=colors.HexColor("#0F172A"), spaceBefore=2, spaceAfter=3))

    # 1. OBJECTIVE
    story.append(Paragraph("OBJECTIVE", styles["section_heading"]))
    story.append(rule())
    story.append(Paragraph(format_markup(p["objective"]), styles["body"]))

    # 2. EDUCATION
    story.append(Paragraph("EDUCATION", styles["section_heading"]))
    story.append(rule())
    for edu in data["education"][:2]:
        gpa_str = f" ({edu['gpa']})" if "gpa" in edu and edu["gpa"] else ""
        title_line = f"<b>{escape(edu['institution'])}</b> | {escape(edu['degree'])} | {escape(edu['period'])}{escape(gpa_str)}"
        story.append(Paragraph(title_line, styles["item_title"]))
        if "coursework" in edu and edu["coursework"]:
            story.append(Paragraph(f"<i>Relevant Coursework:</i> {escape(edu['coursework'])}", styles["body"]))

    # 3. INTERNSHIP
    story.append(Paragraph("INTERNSHIP", styles["section_heading"]))
    story.append(rule())
    for exp in data["experience"]:
        title_line = f"<b>{escape(exp['company'])}</b> | {escape(exp['role'])} | {escape(exp['location'])} | {escape(exp['period'])}"
        story.append(Paragraph(title_line, styles["item_title"]))
        for b in exp.get("bullets", []):
            story.append(Paragraph(f"&bull; {format_markup(b)}", styles["bullet"]))

    # 4. LEADERSHIP EXPERIENCE
    story.append(Paragraph("LEADERSHIP EXPERIENCE", styles["section_heading"]))
    story.append(rule())
    for lead in data.get("leadership", []):
        org_str = f" | {escape(lead['organization'])}" if "organization" in lead else ""
        period_str = f" | {escape(lead['period'])}" if "period" in lead and lead['period'] else ""
        title_line = f"<b>{escape(lead['role'])}</b>{org_str}{period_str}"
        story.append(Paragraph(title_line, styles["item_title"]))
        for b in lead.get("bullets", []):
            story.append(Paragraph(f"&bull; {format_markup(b)}", styles["bullet"]))

    # 5. SKILLS
    story.append(Paragraph("SKILLS", styles["section_heading"]))
    story.append(rule())
    s = data["skills"]
    story.append(Paragraph(f"<b>Programming/Tools:</b> {escape(', '.join(s['programming']))}", styles["body"]))
    story.append(Paragraph(f"<b>AI &amp; Machine Learning:</b> {escape(', '.join(s['ai_ml']))}", styles["body"]))
    story.append(Paragraph(f"<b>Frameworks &amp; Platforms:</b> {escape(', '.join(s['software_tools']))}", styles["body"]))
    story.append(Paragraph(f"<b>Soft Skills &amp; Languages:</b> {escape(', '.join(s['soft_skills']))} | {escape(', '.join(s['languages']))}", styles["body"]))

    # PAGE BREAK TO PAGE 2
    story.append(PageBreak())

    # 6. AWARDS & COMPETITIONS (Clean GitHub-style table)
    story.append(Paragraph("AWARDS &amp; COMPETITIONS", styles["section_heading"]))
    story.append(rule())

    table_data = [
        [
            Paragraph("Achievement", styles["th"]),
            Paragraph("Year", styles["th"]),
            Paragraph("Result", styles["th"]),
        ]
    ]
    for c in data["competitions"]:
        table_data.append([
            Paragraph(f"<b>{escape(c['achievement'])}</b>", styles["td_bold"]),
            Paragraph(str(c["year"]), styles["td_center"]),
            Paragraph(escape(c["result"]), styles["td"]),
        ])

    t = Table(table_data, colWidths=[270, 70, 190])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#F8FAFC")),
        ("LINEBELOW", (0, 0), (-1, 0), 1, colors.HexColor("#0F172A")),
        ("LINEBELOW", (0, 1), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(t)

    # 7. KEY PROJECTS
    story.append(Paragraph("KEY PROJECTS", styles["section_heading"]))
    story.append(rule())
    for proj in data["projects"]:
        tools_str = escape(", ".join(proj.get("tools", [])))
        subtitle_str = f" ({escape(proj['subtitle'])})" if "subtitle" in proj and proj['subtitle'] else ""
        story.append(Paragraph(f"<b>{escape(proj['title'])}</b>{subtitle_str} | {tools_str}", styles["item_title"]))
        for b in proj.get("bullets", []):
            story.append(Paragraph(f"&bull; {format_markup(b)}", styles["bullet"]))

    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=letter,
        leftMargin=28,
        rightMargin=28,
        topMargin=26,
        bottomMargin=26,
        title="Tan Chee Keat Resume",
        author="Tan Chee Keat",
        subject="AI/ML Engineer and Software Developer Resume",
        pageCompression=1,
    )
    doc.build(story)


def update_readme(data: dict):
    if not README_FILE.exists():
        return
    with open(README_FILE, "r", encoding="utf-8") as f:
        readme = f.read()

    comp_tier_colors = {
        "champion": "f59e0b",
        "runner_up_1": "06b6d4",
        "runner_up_2": "a855f7",
        "finalist": "22c55e",
        "placement": "3b82f6",
    }

    comp_rows = []
    for c in data["competitions"]:
        year_badge = f'<img alt="{c["year"]}" src="https://img.shields.io/badge/{c["year"]}-111827?style=for-the-badge" />'
        badge_color = comp_tier_colors.get(c.get("tier"), "111827")
        result_text = c["result"]
        result_badge = (
            f'<img alt={quoteattr(result_text)} '
            f'src="https://img.shields.io/badge/{quote(result_text)}-{badge_color}?style=for-the-badge" />'
        )
        comp_rows.append(f"""    <tr>
      <td><strong>{c["achievement"]}</strong></td>
      <td align="center">{year_badge}</td>
      <td align="center">{result_badge}</td>
    </tr>""")

    comp_table = "## Competition Highlights\n\n<table>\n  <thead>\n    <tr>\n      <th align=\"left\">Achievement</th>\n      <th align=\"center\">Year</th>\n      <th align=\"center\">Result</th>\n    </tr>\n  </thead>\n  <tbody>\n" + "\n".join(comp_rows) + "\n  </tbody>\n</table>"

    comp_pattern = re.compile(r"<!-- BEGIN:COMPETITIONS -->.*?<!-- END:COMPETITIONS -->", re.DOTALL)
    if comp_pattern.search(readme):
        readme = comp_pattern.sub(f"<!-- BEGIN:COMPETITIONS -->\n{comp_table}\n<!-- END:COMPETITIONS -->", readme)

    with open(README_FILE, "w", encoding="utf-8", newline="\n") as f:
        f.write(readme)


def render_pdf_previews(pdf_path: Path, previews_dir: Path = PREVIEWS_DIR):
    try:
        import pypdfium2 as pdfium
        previews_dir.mkdir(parents=True, exist_ok=True)
        pdf = pdfium.PdfDocument(str(pdf_path))
        total = len(pdf)
        for i, page in enumerate(pdf):
            image = page.render(scale=2).to_pil()
            out_name = f"{pdf_path.stem}.png" if total == 1 else f"{pdf_path.stem}_Page_{i+1}.png"
            image.save(previews_dir / out_name)
        print(f"Rendered PNG previews for {pdf_path.name}")
    except ImportError:
        pass
    except Exception as e:
        print(f"Note: Could not render PNG previews for {pdf_path.name}: {e}")


def main():
    print(f"Loading data from {DATA_FILE}...")
    data = load_data()

    # 1. Comprehensive Resume (All projects)
    print(f"Rendering full markdown resume to {RESUME_MD}...")
    md_content = render_resume_markdown(data)
    RESUME_MD.parent.mkdir(parents=True, exist_ok=True)
    with open(RESUME_MD, "w", encoding="utf-8", newline="\n") as f:
        f.write(md_content)

    print(f"Rendering full PDF resume to {RESUME_PDF}...")
    render_resume_pdf(data, RESUME_PDF)
    render_pdf_previews(RESUME_PDF)

    # 2. SWE / Alternate Resume (Without Rewatt & Phonix)
    data_swe = get_swe_profile_data(data)
    print(f"Rendering SWE markdown resume to {RESUME_SWE_MD}...")
    md_swe_content = render_resume_markdown(data_swe)
    with open(RESUME_SWE_MD, "w", encoding="utf-8", newline="\n") as f:
        f.write(md_swe_content)

    print(f"Rendering SWE PDF resume to {RESUME_SWE_PDF}...")
    render_resume_pdf(data_swe, RESUME_SWE_PDF)
    render_pdf_previews(RESUME_SWE_PDF)

    # 3. Creative Code Resume
    print(f"Rendering Creative Code Resume to {CODE_RESUME_PDF}...")
    build_code_resume(data, CODE_RESUME_PDF)
    render_pdf_previews(CODE_RESUME_PDF)

    # 4. Update README
    print("Updating README.md delimited sections...")
    update_readme(data)

    print("All tasks completed successfully!")


if __name__ == "__main__":
    main()
