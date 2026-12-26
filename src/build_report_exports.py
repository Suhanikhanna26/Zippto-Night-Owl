"""
Convert outputs/report.md into:
  - outputs/report.html
  - outputs/report.pdf (via headless Chrome)
  - outputs/report.docx (zero-dependency OOXML via stdlib zipfile, Google Docs ready)
"""

from pathlib import Path
import html
import os
import re
import shutil
import subprocess
import zipfile
from xml.sax.saxutils import escape as xml_esc

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "outputs"
MD_PATH = OUT_DIR / "report.md"
HTML_PATH = OUT_DIR / "report.html"
PDF_PATH = OUT_DIR / "report.pdf"
DOCX_PATH = OUT_DIR / "report.docx"


def find_browser() -> str | None:
    """Locate Chrome or Edge cross-platform without hardcoded absolute paths."""
    for name in ("google-chrome", "chrome", "chromium", "msedge"):
        hit = shutil.which(name)
        if hit:
            return hit
    for env_key in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        base = os.environ.get(env_key)
        if not base:
            continue
        for rel in (
            Path("Google/Chrome/Application/chrome.exe"),
            Path("Microsoft/Edge/Application/msedge.exe"),
        ):
            cand = Path(base) / rel
            if cand.exists():
                return str(cand)
    return None


def parse_md_blocks(md_text: str):
    """Simple, reliable block parser for headings, tables, lists, hr, paragraphs."""
    lines = md_text.splitlines()
    blocks = []
    i = 0
    while i < len(lines):
        line = lines[i]
        s = line.strip()
        if not s:
            i += 1
            continue
        if s == "---":
            blocks.append(("hr", ""))
            i += 1
        elif s.startswith("# "):
            blocks.append(("h1", s[2:].strip()))
            i += 1
        elif s.startswith("## "):
            blocks.append(("h2", s[3:].strip()))
            i += 1
        elif s.startswith("### "):
            blocks.append(("h3", s[4:].strip()))
            i += 1
        elif s.startswith("|") and i + 1 < len(lines) and re.match(r"^\|\s*[:\-]", lines[i + 1].strip()):
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                raw = lines[i].strip().strip("|")
                cells = [c.strip() for c in raw.split("|")]
                rows.append(cells)
                i += 1
            # drop separator row (index 1)
            blocks.append(("table", [rows[0]] + rows[2:]))
        elif re.match(r"^[-*]\s+", s):
            items = []
            while i < len(lines) and re.match(r"^[-*]\s+", lines[i].strip()):
                items.append(re.sub(r"^[-*]\s+", "", lines[i].strip()))
                i += 1
            blocks.append(("ul", items))
        elif re.match(r"^\d+\.\s+", s):
            items = []
            while i < len(lines) and re.match(r"^\d+\.\s+", lines[i].strip()):
                items.append(re.sub(r"^\d+\.\s+", "", lines[i].strip()))
                i += 1
            blocks.append(("ol", items))
        else:
            para = [s]
            i += 1
            while i < len(lines):
                ns = lines[i].strip()
                if not ns or ns.startswith(("#", "|", "---")) or re.match(r"^([-*]|\d+\.)\s+", ns):
                    break
                para.append(ns)
                i += 1
            blocks.append(("p", " ".join(para)))
    return blocks


def inline_html(text: str) -> str:
    t = html.escape(text)
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", t)
    return t


def build_html(blocks):
    parts = []
    for btype, content in blocks:
        if btype == "hr":
            parts.append("<hr>")
        elif btype == "h1":
            parts.append(f"<h1>{inline_html(content)}</h1>")
        elif btype == "h2":
            parts.append(f"<h2>{inline_html(content)}</h2>")
        elif btype == "h3":
            parts.append(f"<h3>{inline_html(content)}</h3>")
        elif btype == "p":
            parts.append(f"<p>{inline_html(content)}</p>")
        elif btype == "ul":
            lis = "".join(f"<li>{inline_html(x)}</li>" for x in content)
            parts.append(f"<ul>{lis}</ul>")
        elif btype == "ol":
            lis = "".join(f"<li>{inline_html(x)}</li>" for x in content)
            parts.append(f"<ol>{lis}</ol>")
        elif btype == "table":
            hdr = "".join(f"<th>{inline_html(c)}</th>" for c in content[0])
            body_rows = []
            for r in content[1:]:
                tds = "".join(f"<td>{inline_html(c)}</td>" for c in r)
                body_rows.append(f"<tr>{tds}</tr>")
            parts.append(f"<table><thead><tr>{hdr}</tr></thead><tbody>{''.join(body_rows)}</tbody></table>")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Zippto Night Owl — Full Report</title>
<style>
  @page {{ size: A4 portrait; margin: 14mm 15mm 14mm 15mm; }}
  body {{
    font-family: "Segoe UI", Arial, sans-serif;
    font-size: 9.2pt; line-height: 1.44; color: #1f2937; margin: 0;
  }}
  h1 {{ font-size: 18pt; color: #1e3a8a; border-bottom: 3px solid #1e3a8a; padding-bottom: 6px; margin-top: 0; }}
  h2 {{ font-size: 12.5pt; color: #1e3a8a; border-bottom: 1.2px solid #cbd5e1; padding-bottom: 3px; margin-top: 16px; page-break-after: avoid; }}
  h3 {{ font-size: 10.2pt; color: #334155; margin-top: 11px; margin-bottom: 4px; page-break-after: avoid; }}
  p {{ margin: 4px 0 7px 0; }}
  ul, ol {{ margin: 3px 0 8px 0; padding-left: 19px; }}
  li {{ margin-bottom: 3px; }}
  code {{ background: #f1f5f9; padding: 1px 4px; border-radius: 3px; font-size: 8.4pt; font-family: Consolas, monospace; }}
  hr {{ border: none; border-top: 1px solid #cbd5e1; margin: 10px 0; }}
  table {{ width: 100%; border-collapse: collapse; margin: 7px 0 11px 0; font-size: 7.9pt; page-break-inside: avoid; }}
  th {{ background: #1e3a8a; color: #fff; padding: 4px 5px; text-align: left; font-weight: 600; }}
  td {{ padding: 3.5px 5px; border-bottom: 1px solid #e2e8f0; vertical-align: top; }}
  tr:nth-child(even) td {{ background: #f8fafc; }}
</style>
</head>
<body>
{''.join(parts)}
</body>
</html>"""


def inline_ooxml_runs(text: str, base_sz=20, base_color="1F2937", force_bold=False) -> str:
    """Parse **bold**, *italic*, `code` into Word <w:r> runs."""
    pattern = re.compile(r"(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*)")
    runs = []
    pos = 0
    for m in pattern.finditer(text):
        if m.start() > pos:
            chunk = text[pos:m.start()]
            b_xml = "<w:b/>" if force_bold else ""
            runs.append(
                f'<w:r><w:rPr><w:rFonts w:ascii="Segoe UI" w:hAnsi="Segoe UI"/>{b_xml}'
                f'<w:color w:val="{base_color}"/><w:sz w:val="{base_sz}"/></w:rPr>'
                f'<w:t xml:space="preserve">{xml_esc(chunk)}</w:t></w:r>'
            )
        tok = m.group(0)
        if tok.startswith("**"):
            txt = tok[2:-2]
            runs.append(
                f'<w:r><w:rPr><w:rFonts w:ascii="Segoe UI" w:hAnsi="Segoe UI"/><w:b/>'
                f'<w:color w:val="{base_color}"/><w:sz w:val="{base_sz}"/></w:rPr>'
                f'<w:t xml:space="preserve">{xml_esc(txt)}</w:t></w:r>'
            )
        elif tok.startswith("`"):
            txt = tok[1:-1]
            runs.append(
                f'<w:r><w:rPr><w:rFonts w:ascii="Consolas" w:hAnsi="Consolas"/>'
                f'<w:color w:val="0F172A"/><w:sz w:val="{base_sz - 2}"/>'
                f'<w:shd w:val="clear" w:fill="F1F5F9"/></w:rPr>'
                f'<w:t xml:space="preserve">{xml_esc(txt)}</w:t></w:r>'
            )
        else:
            txt = tok[1:-1]
            b_xml = "<w:b/>" if force_bold else ""
            runs.append(
                f'<w:r><w:rPr><w:rFonts w:ascii="Segoe UI" w:hAnsi="Segoe UI"/>{b_xml}<w:i/>'
                f'<w:color w:val="{base_color}"/><w:sz w:val="{base_sz}"/></w:rPr>'
                f'<w:t xml:space="preserve">{xml_esc(txt)}</w:t></w:r>'
            )
        pos = m.end()
    if pos < len(text):
        chunk = text[pos:]
        b_xml = "<w:b/>" if force_bold else ""
        runs.append(
            f'<w:r><w:rPr><w:rFonts w:ascii="Segoe UI" w:hAnsi="Segoe UI"/>{b_xml}'
            f'<w:color w:val="{base_color}"/><w:sz w:val="{base_sz}"/></w:rPr>'
            f'<w:t xml:space="preserve">{xml_esc(chunk)}</w:t></w:r>'
        )
    return "".join(runs)


def build_docx(blocks, out_path: Path):
    body = []
    for btype, content in blocks:
        if btype == "hr":
            body.append(
                '<w:p><w:pPr><w:pBdr><w:bottom w:val="single" w:sz="6" w:color="CBD5E1"/></w:pBdr>'
                '<w:spacing w:before="80" w:after="80"/></w:pPr></w:p>'
            )
        elif btype == "h1":
            body.append(
                '<w:p><w:pPr><w:pStyle w:val="Heading1"/>'
                '<w:pBdr><w:bottom w:val="single" w:sz="18" w:color="1E3A8A"/></w:pBdr>'
                '<w:spacing w:before="120" w:after="100"/></w:pPr>'
                + inline_ooxml_runs(content, base_sz=32, base_color="1E3A8A", force_bold=True)
                + "</w:p>"
            )
        elif btype == "h2":
            body.append(
                '<w:p><w:pPr><w:pStyle w:val="Heading2"/>'
                '<w:pBdr><w:bottom w:val="single" w:sz="6" w:color="CBD5E1"/></w:pBdr>'
                '<w:spacing w:before="200" w:after="70"/></w:pPr>'
                + inline_ooxml_runs(content, base_sz=25, base_color="1E3A8A", force_bold=True)
                + "</w:p>"
            )
        elif btype == "h3":
            body.append(
                '<w:p><w:pPr><w:pStyle w:val="Heading3"/>'
                '<w:spacing w:before="140" w:after="50"/></w:pPr>'
                + inline_ooxml_runs(content, base_sz=21, base_color="334155", force_bold=True)
                + "</w:p>"
            )
        elif btype == "p":
            body.append(
                '<w:p><w:pPr><w:spacing w:before="30" w:after="80" w:line="265" w:lineRule="auto"/></w:pPr>'
                + inline_ooxml_runs(content, base_sz=19)
                + "</w:p>"
            )
        elif btype in ("ul", "ol"):
            for idx, item in enumerate(content, 1):
                prefix = "•  " if btype == "ul" else f"{idx}.  "
                body.append(
                    '<w:p><w:pPr><w:ind w:left="360" w:hanging="180"/>'
                    '<w:spacing w:before="20" w:after="40" w:line="255" w:lineRule="auto"/></w:pPr>'
                    + inline_ooxml_runs(prefix + item, base_sz=19)
                    + "</w:p>"
                )
        elif btype == "table":
            ncols = len(content[0])
            col_w = int(9360 / max(ncols, 1))
            grid = "".join(f'<w:gridCol w:w="{col_w}"/>' for _ in range(ncols))
            tbl_rows = []
            for r_idx, row in enumerate(content):
                is_hdr = r_idx == 0
                fill = "1E3A8A" if is_hdr else ("F8FAFC" if r_idx % 2 == 0 else "FFFFFF")
                fg = "FFFFFF" if is_hdr else "1F2937"
                tcs = []
                for cell in row:
                    tcs.append(
                        f'<w:tc><w:tcPr><w:tcW w:w="{col_w}" w:type="dxa"/>'
                        f'<w:shd w:val="clear" w:fill="{fill}"/>'
                        '<w:tcMar><w:top w:w="50" w:type="dxa"/><w:bottom w:w="50" w:type="dxa"/>'
                        '<w:left w:w="70" w:type="dxa"/><w:right w:w="70" w:type="dxa"/></w:tcMar></w:tcPr>'
                        '<w:p><w:pPr><w:spacing w:before="0" w:after="0"/></w:pPr>'
                        + inline_ooxml_runs(cell, base_sz=15, base_color=fg, force_bold=is_hdr)
                        + "</w:p></w:tc>"
                    )
                tbl_rows.append("<w:tr>" + "".join(tcs) + "</w:tr>")
            body.append(
                '<w:tbl><w:tblPr><w:tblW w:w="9360" w:type="dxa"/>'
                '<w:tblBorders>'
                '<w:top w:val="single" w:sz="4" w:color="CBD5E1"/>'
                '<w:bottom w:val="single" w:sz="4" w:color="CBD5E1"/>'
                '<w:insideH w:val="single" w:sz="4" w:color="E2E8F0"/>'
                '<w:left w:val="none"/><w:right w:val="none"/><w:insideV w:val="none"/>'
                '</w:tblBorders></w:tblPr>'
                f"<w:tblGrid>{grid}</w:tblGrid>"
                + "".join(tbl_rows)
                + "</w:tbl>"
                '<w:p><w:pPr><w:spacing w:before="0" w:after="80"/></w:pPr></w:p>'
            )

    doc_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        "<w:body>"
        + "".join(body)
        + '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/>'
        '<w:pgMar w:top="850" w:right="850" w:bottom="850" w:left="850"/></w:sectPr>'
        "</w:body></w:document>"
    )
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
        "</Types>"
    )
    rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
        "</Relationships>"
    )
    doc_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
        "</Relationships>"
    )
    styles = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        '<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:pPr><w:outlineLvl w:val="0"/></w:pPr></w:style>'
        '<w:style w:type="paragraph" w:styleId="Heading2"><w:name w:val="heading 2"/><w:pPr><w:outlineLvl w:val="1"/></w:pPr></w:style>'
        '<w:style w:type="paragraph" w:styleId="Heading3"><w:name w:val="heading 3"/><w:pPr><w:outlineLvl w:val="2"/></w:pPr></w:style>'
        "</w:styles>"
    )

    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels)
        zf.writestr("word/document.xml", doc_xml)
        zf.writestr("word/_rels/document.xml.rels", doc_rels)
        zf.writestr("word/styles.xml", styles)


def main():
    md_text = MD_PATH.read_text(encoding="utf-8")
    blocks = parse_md_blocks(md_text)

    HTML_PATH.write_text(build_html(blocks), encoding="utf-8")
    print(f"Wrote {HTML_PATH}")

    build_docx(blocks, DOCX_PATH)
    print(f"Wrote {DOCX_PATH} ({DOCX_PATH.stat().st_size:,} bytes)")

    browser = find_browser()
    if browser:
        url = "file:///" + str(HTML_PATH.resolve()).replace("\\", "/")
        subprocess.run(
            [
                browser,
                "--headless=new",
                "--disable-gpu",
                "--no-pdf-header-footer",
                f"--print-to-pdf={PDF_PATH.resolve()}",
                url,
            ],
            check=True,
        )
        data = PDF_PATH.read_bytes()
        pages = len(re.findall(rb"/Type\s*/Page(?!s)", data))
        print(f"Wrote {PDF_PATH} ({len(data):,} bytes, {pages} pages)")
    else:
        print("Skipping PDF export: Chrome/Edge not found on PATH or standard directories.")


if __name__ == "__main__":
    main()
