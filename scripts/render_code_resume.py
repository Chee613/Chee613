"""Render the curated creative Python code resume from canonical profile data."""
import io
import json
import keyword
from pathlib import Path
import re
import tokenize

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

ROOT = Path(__file__).resolve().parents[1]
DATA_FILE = ROOT / "content" / "profile.json"
OUT_DIR = ROOT / "output" / "resume"
PDF_PATH = OUT_DIR / "Tan_Chee_Keat_Code_Resume.pdf"
PYTHON_SOURCE = OUT_DIR / "tan_chee_keat.py"
PORTRAIT = ROOT / "assets" / "portrait.jpg"

BG = "#1C2026"
PANEL = "#232830"
INK = "#E8EBEF"
COMMENT = "#9ABD8C"
BLUE = "#83C5FF"
TEAL = "#85D5C2"
STRING = "#E9BDA4"
NUMBER = "#DEC5F2"

FONT_CANDIDATES = [
    ("C:/Windows/Fonts/consola.ttf", "C:/Windows/Fonts/consolab.ttf"),
    ("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"),
    ("/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf", "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf"),
]

PROJECT_LINKS = {
    '"iSuara":': "https://github.com/HongZhangLim/iSuara",
    '"Ezbill":': "https://github.com/Chee613/EzBill",
    '"Rewatt":': "https://github.com/Chee613/reWatt",
    '"Agent Beaver Clever":': "https://github.com/HongZhangLim/AgentBeaverClever",
}


def register_code_fonts() -> tuple[str, str]:
    """Register monospace TTF fonts if present, else fall back to built-in Courier."""
    if "Code" in pdfmetrics.getRegisteredFontNames():
        return "Code", "CodeBold"
    for regular, bold in FONT_CANDIDATES:
        if Path(regular).exists() and Path(bold).exists():
            pdfmetrics.registerFont(TTFont("Code", regular))
            pdfmetrics.registerFont(TTFont("CodeBold", bold))
            return "Code", "CodeBold"
    return "Courier", "Courier-Bold"


def _format_tuple_entries(prefix: str, items: list[str], max_width: int = 66) -> list[str]:
    if len(items) == 1:
        return [f'{prefix}{json.dumps(items[0])},']
    indent = " " * (len(prefix) + 1)
    lines = []
    current = f"{prefix}("
    for idx, item in enumerate(items):
        token = json.dumps(item)
        sep = "," if idx < len(items) - 1 else "),"
        candidate = f"{current} {token}{sep}" if not current.endswith("(") else f"{current}{token}{sep}"
        if len(candidate) <= max_width or current.endswith("("):
            current = candidate
        else:
            lines.append(current)
            current = f"{indent}{token}{sep}"
    lines.append(current)
    return lines


def _build_honours_block(competitions: list[dict]) -> list[str]:
    grouped: dict[str, list[str]] = {}
    label_map = {
        "Champion": "Champion",
        "1st Runner Up": "1st runner-up",
        "2nd Runner Up": "2nd runner-up",
        "Top 4 Finalist": "Top 4 finalist",
    }
    for c in competitions:
        raw_res = c["result"]
        label = label_map.get(raw_res, raw_res.lower())
        name = c["achievement"]
        if name.startswith("UMSprouts 6.0"):
            name = "UMSprouts 6.0"
        grouped.setdefault(label, []).append(name)

    lines = ["# Awards earned with project teams.", "honours = {"]
    for label, names in grouped.items():
        prefix = f'    {json.dumps(label)}: '
        lines.extend(_format_tuple_entries(prefix, names))
    lines.append("}")
    return lines


def _format_leadership_labels(leadership: list[dict]) -> list[str]:
    """Return compact community labels for the Code Resume sidebar."""
    keyword_labels = (
        ("GDGoC", "GDGoC UM AI/ML Lead"),
        ("UMCS", "UMCS 2026 sponsorship"),
        ("UM Game Jam", "UM Game Jam protocol"),
        ("XenKYC", "XenKYC coordination"),
    )
    labels = []
    for lead in leadership:
        role_org = f"{lead.get('role', '')} {lead.get('organization', '')}"
        matched = next((label for key, label in keyword_labels if key in role_org), None)
        labels.append(matched or lead.get("role", "")[:24])
    return labels


def build_sources(data: dict) -> tuple[str, str, dict[str, str]]:
    """Build (sidebar_code, main_code, link_targets) from canonical profile data."""
    p = data["profile"]
    email = p["email"]
    phone = p.get("phone", "")
    github_user = p["github"].rstrip("/").split("/")[-1]
    linkedin_user = p["linkedin"].rstrip("/").split("/")[-1]

    spoken = [lang.split(" (")[0] for lang in data["skills"]["languages"]]
    uni = data["education"][0]
    mat = data["education"][1]
    mat_cgpa = mat["gpa"].split("CGPA:")[-1].split("|")[0].strip()
    uni_cgpa = uni["gpa"].split("CGPA:")[-1].strip()
    exp = data["experience"][0]

    sidebar_lines = [
        "# contact",
        "email = (",
        f'  {json.dumps(email)}',
        ")",
    ]
    if phone:
        sidebar_lines.append(f'phone = {json.dumps(phone)}')
    sidebar_lines.extend([
        f'github = {json.dumps(github_user)}',
        f'linkedin = {json.dumps(linkedin_user)}',
        "",
        "# languages I write",
        "stack = [",
        '  "Python", "Kotlin", "Swift",',
        '  "Java", "JS", "TypeScript",',
        '  "React", "Node.js", "Git",',
        '  "OpenCV", "YOLO", "SAM",',
        '  "MediaPipe", "LiteRT",',
        '  "AWS", "Jetpack Compose",',
        "]",
        "",
        "# languages I speak",
        "spoken = [",
        *[f"  {json.dumps(s)}," for s in spoken],
        "]",
        "",
        "# before university",
        "matriculation = {",
        '  "college": "Kedah",',
        f'  "years": {json.dumps(mat["period"].replace(" - ", "-"))},',
        f'  "cgpa": {mat_cgpa},',
        "}",
        "",
        "# community",
        "leadership = [",
        *[f"  {json.dumps(item)}," for item in _format_leadership_labels(data.get("leadership", []))],
        "]",
    ])

    main_lines = [
        "# I build AI that works in the real world.",
        "profile = {",
        f'    "name": {json.dumps(p["name"])},',
        '    "focus": ("Computer vision", "Mobile ML",',
        '              "Full-stack software"),',
        f'    "university": {json.dumps(uni["institution"])},',
        '    "degree": "Computer Science (AI)",',
        f'    "period": {json.dumps(uni["period"].replace(" - ", "-").lower())},',
        f'    "cgpa": {uni_cgpa},',
        "}",
        "",
        "experience = {",
        f'    {json.dumps(exp["company"])}: {{',
        f'        "role": {json.dumps(exp["role"])},',
        f'        "period": {json.dumps(exp["period"])},',
        "        # XenKYC: document intelligence + eKYC.",
        '        "build": ("OpenCV / YOLO / SAM",',
        '                  "ML Kit / PaddleOCR / Rekognition"),',
        "        # Glare, blur, tamper & semantic checks.",
        "        # Coordinate mobile, backend and AI teams.",
        "    }",
        "}",
        "",
        "projects = {",
        '    "iSuara": {',
        '        "what": "Offline sign recognition",',
        '        "model": "BiLSTM / MediaPipe / LiteRT",',
        '        "accuracy": "94.93%",',
        '        "latency": "28 ms",',
        "    },",
        '    "Ezbill": {',
        '        "what": "Receipt -> MyInvois JSON",',
        '        "stack": "React / JamAI Base / Gemini",',
        "    },",
        '    "Rewatt": "Phone-based AI occupancy sensing",',
        '    "Phonix": "Upcycled CCTV + fire alerts",',
        '    "Agent Beaver Clever": "Workspace AI agent",',
        "}",
        "",
        *_build_honours_block(data["competitions"]),
        "",
        'if __name__ == "__main__":',
        '    print("Let\'s build something useful.")',
    ]

    links = {
        email: f"mailto:{email}",
        f'github = {json.dumps(github_user)}': p["github"],
        f'linkedin = {json.dumps(linkedin_user)}': p["linkedin"],
        **PROJECT_LINKS,
    }
    if phone:
        tel_digits = re.sub(r"[^\d+]", "", phone)
        links[phone] = f"tel:{tel_digits}"

    return "\n".join(sidebar_lines), "\n".join(main_lines), links


def draw_code(canvas, source: str, x: float, top: float, size: float, leading: float, width: float, font_name: str, links: dict[str, str]):
    char_width = pdfmetrics.stringWidth("M", font_name, size)
    lines = source.splitlines()
    assert max(map(len, lines)) * char_width <= width, "Code would overflow its column"
    assert top - (len(lines) - 1) * leading >= 48, "Code would overflow the page"
    canvas.setFont(font_name, size)
    for row, line in enumerate(lines):
        y = top - row * leading
        for label, target in links.items():
            if label in line:
                start = line.index(label)
                canvas.linkURL(
                    target,
                    (x + start * char_width, y - 2, x + (start + len(label)) * char_width, y + size),
                    relative=0,
                    thickness=0,
                )
    for token in tokenize.generate_tokens(io.StringIO(source).readline):
        if token.type in (
            tokenize.ENCODING,
            tokenize.ENDMARKER,
            tokenize.INDENT,
            tokenize.DEDENT,
            tokenize.NEWLINE,
            tokenize.NL,
        ):
            continue
        color = INK
        if token.type == tokenize.COMMENT:
            color = COMMENT
        elif token.type == tokenize.STRING:
            color = STRING
        elif token.type == tokenize.NUMBER:
            color = NUMBER
        elif token.type == tokenize.NAME:
            color = BLUE if keyword.iskeyword(token.string) else TEAL
        canvas.setFillColor(HexColor(color))
        canvas.drawString(x + token.start[1] * char_width, top - (token.start[0] - 1) * leading, token.string)


def build_code_resume(data: dict | None = None, output_pdf: Path = PDF_PATH) -> Path:
    if data is None:
        data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    assert data["profile"]["name"] == "Tan Chee Keat"
    assert {"isuara", "ezbill", "rewatt", "phonix"} <= {p["id"] for p in data["projects"]}

    sidebar_src, main_src, links = build_sources(data)
    full_source = sidebar_src + "\n\n" + main_src + "\n"
    compile(full_source, str(PYTHON_SOURCE), "exec")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    PYTHON_SOURCE.write_text(full_source, encoding="utf-8", newline="\n")

    code_font, code_bold = register_code_fonts()
    width, height = A4
    canvas = Canvas(str(output_pdf), pagesize=A4, invariant=1)
    canvas.setTitle("Tan Chee Keat Creative Code Resume")
    canvas.setAuthor(data["profile"]["name"])
    canvas.setFillColor(HexColor(BG))
    canvas.rect(0, 0, width, height, fill=1, stroke=0)
    canvas.setFillColor(HexColor(PANEL))
    canvas.rect(0, height - 31, width, 31, fill=1, stroke=0)
    canvas.setFillColor(HexColor(TEAL))
    canvas.setFont(code_bold, 10)
    canvas.drawString(25, height - 20, "tan_chee_keat.py")
    canvas.setFillColor(HexColor(COMMENT))
    canvas.setFont(code_font, 8)
    canvas.drawRightString(width - 25, height - 20, "Python 3 / UTF-8")
    canvas.setFillColor(HexColor(INK))
    canvas.setFont(code_bold, 25)
    canvas.drawString(25, height - 65, data["profile"]["name"].upper())
    canvas.setFillColor(HexColor(TEAL))
    canvas.setFont(code_font, 10.5)
    canvas.drawString(25, height - 85, "AI / ML Engineer + Software Engineer")

    canvas.saveState()
    clip = canvas.beginPath()
    clip.rect(25, 598, 159, 128)
    canvas.clipPath(clip, stroke=0, fill=0)
    image = ImageReader(str(PORTRAIT))
    canvas.drawImage(image, -62, 551, width=278, height=208.5, preserveAspectRatio=True)
    canvas.restoreState()

    draw_code(canvas, sidebar_src, 25, 577, 8.6, 12.0, 169, code_font, links)
    main_lines = main_src.splitlines()
    main_leading = 12.0 if 721 - (len(main_lines) - 1) * 12.0 >= 48 else (721 - 48) / max(len(main_lines) - 1, 1)
    draw_code(canvas, main_src, 214, 721, 9.0, main_leading, width - 237, code_font, links)

    canvas.setFillColor(HexColor(COMMENT))
    canvas.setFont(code_font, 8)
    canvas.drawString(25, 27, f'# {data["profile"]["location"]} / Computer Science (AI) / {data["education"][0]["institution"]}')
    canvas.save()
    return output_pdf


if __name__ == "__main__":
    print(f"Rendered {build_code_resume()}")
