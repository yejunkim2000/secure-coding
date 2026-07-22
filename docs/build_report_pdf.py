"""Render docs/REPORT.md to a Korean-capable PDF using ReportLab + Malgun Gothic.

Usage:
    python docs/build_report_pdf.py [output.pdf]
"""
import os
import re
import sys

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Preformatted, Table, TableStyle, HRFlowable,
    Image, KeepTogether
)
from reportlab.lib.utils import ImageReader

HERE = os.path.dirname(os.path.abspath(__file__))
MD_PATH = os.path.join(HERE, "REPORT.md")

FONTS = r"C:\Windows\Fonts"
pdfmetrics.registerFont(TTFont("Malgun", os.path.join(FONTS, "malgun.ttf")))
pdfmetrics.registerFont(TTFont("Malgun-Bold", os.path.join(FONTS, "malgunbd.ttf")))
pdfmetrics.registerFontFamily("Malgun", normal="Malgun", bold="Malgun-Bold",
                              italic="Malgun", boldItalic="Malgun-Bold")

styles = getSampleStyleSheet()
BODY = ParagraphStyle("body", parent=styles["Normal"], fontName="Malgun",
                      fontSize=9.5, leading=14, spaceAfter=5)
H1 = ParagraphStyle("h1", parent=BODY, fontName="Malgun-Bold", fontSize=17,
                    leading=22, spaceBefore=6, spaceAfter=10, textColor=colors.HexColor("#1d4ed8"))
H2 = ParagraphStyle("h2", parent=BODY, fontName="Malgun-Bold", fontSize=13.5,
                    leading=18, spaceBefore=12, spaceAfter=6, textColor=colors.HexColor("#111827"))
H3 = ParagraphStyle("h3", parent=BODY, fontName="Malgun-Bold", fontSize=11,
                    leading=15, spaceBefore=8, spaceAfter=4, textColor=colors.HexColor("#374151"))
BULLET = ParagraphStyle("bullet", parent=BODY, leftIndent=12, bulletIndent=2, spaceAfter=2)
CODE = ParagraphStyle("code", parent=BODY, fontName="Malgun", fontSize=8, leading=11,
                      backColor=colors.HexColor("#f3f4f6"), borderPadding=6,
                      textColor=colors.HexColor("#111827"))
CELL = ParagraphStyle("cell", parent=BODY, fontSize=8.5, leading=12, spaceAfter=0)
CELLH = ParagraphStyle("cellh", parent=CELL, fontName="Malgun-Bold", textColor=colors.white)
CAPTION = ParagraphStyle("caption", parent=BODY, fontSize=8.5, leading=11, alignment=1,
                         textColor=colors.HexColor("#6b7280"), spaceBefore=2, spaceAfter=10)


def inline(text: str) -> str:
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"`([^`]+?)`", r'<font face="Courier">\1</font>', text)
    return text


def build_table(rows):
    header, *body = rows
    data = [[Paragraph(inline(c), CELLH) for c in header]]
    for r in body:
        data.append([Paragraph(inline(c), CELL) for c in r])
    ncol = len(header)
    avail = A4[0] - 40 * mm
    # First column narrower for numbered/index tables.
    if ncol >= 3 and all(len(r[0]) <= 4 for r in rows):
        widths = [avail * 0.08] + [avail * 0.92 / (ncol - 1)] * (ncol - 1)
    else:
        widths = [avail / ncol] * ncol
    t = Table(data, colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2563eb")),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#d1d5db")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f9fafb")]),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    return t


def build_image(path: str, alt: str):
    full = path if os.path.isabs(path) else os.path.join(HERE, path)
    iw, ih = ImageReader(full).getSize()
    avail = A4[0] - 40 * mm
    target_w = min(avail, 140 * mm)
    target_h = target_w * ih / iw
    img = Image(full, width=target_w, height=target_h)
    img.hAlign = "CENTER"
    parts = [img]
    if alt:
        parts.append(Paragraph(inline(alt), CAPTION))
    return KeepTogether(parts)


def parse(md: str):
    story = []
    lines = md.split("\n")
    i = 0
    n = len(lines)
    while i < n:
        line = lines[i]

        # code fence
        if line.strip().startswith("```"):
            i += 1
            buf = []
            while i < n and not lines[i].strip().startswith("```"):
                buf.append(lines[i])
                i += 1
            i += 1
            story.append(Preformatted("\n".join(buf), CODE))
            story.append(Spacer(1, 4))
            continue

        # table
        if line.strip().startswith("|") and i + 1 < n and set(lines[i + 1].strip()) <= set("|-: "):
            rows = []
            while i < n and lines[i].strip().startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                rows.append(cells)
                i += 1
            rows = [r for j, r in enumerate(rows) if not (j == 1 and set("".join(r)) <= set("-: "))]
            story.append(build_table(rows))
            story.append(Spacer(1, 6))
            continue

        stripped = line.strip()
        if not stripped:
            story.append(Spacer(1, 3))
            i += 1
            continue

        img_match = re.match(r"^!\[(.*?)\]\((.*?)\)$", stripped)
        if img_match:
            story.append(build_image(img_match.group(2), img_match.group(1)))
            i += 1
            continue

        if stripped == "---":
            story.append(Spacer(1, 4))
            story.append(HRFlowable(width="100%", thickness=0.6, color=colors.HexColor("#d1d5db")))
            story.append(Spacer(1, 4))
        elif stripped.startswith("### "):
            story.append(Paragraph(inline(stripped[4:]), H3))
        elif stripped.startswith("## "):
            story.append(Paragraph(inline(stripped[3:]), H2))
        elif stripped.startswith("# "):
            story.append(Paragraph(inline(stripped[2:]), H1))
        elif re.match(r"^[-*] ", stripped):
            story.append(Paragraph(inline(stripped[2:]), BULLET, bulletText="•"))
        elif re.match(r"^\d+\. ", stripped):
            num = stripped.split(".", 1)[0]
            rest = stripped.split(". ", 1)[1]
            story.append(Paragraph(inline(rest), BULLET, bulletText=num + "."))
        else:
            story.append(Paragraph(inline(stripped), BODY))
        i += 1
    return story


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "REPORT.pdf")
    with open(MD_PATH, encoding="utf-8") as f:
        md = f.read()
    doc = SimpleDocTemplate(out, pagesize=A4,
                            leftMargin=20 * mm, rightMargin=20 * mm,
                            topMargin=18 * mm, bottomMargin=18 * mm,
                            title="Tiny Second-hand Shopping Platform - Secure Coding Report")
    doc.build(parse(md))
    print("PDF written:", out, os.path.getsize(out), "bytes")


if __name__ == "__main__":
    main()
